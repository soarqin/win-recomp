"""Compare each compiled entry to the corresponding pre-lift i386 code."""
import csv
from pathlib import Path
import struct

import pefile

from common.tests.pe_entries import BASE, LOW, NAMES, RETURN, SP, Reference, compare_entries, owners
from common.windows import checked_file
from games.lde3.generate import IMAGE, SHA256, local_only

TRAPS = {va: va + 3 for va in (
    0x58F9BA, 0x58F9C5, 0x58F9FE, 0x58FA19, 0x58FA8E, 0x58FAAD, 0x58FB32, 0x58FB51,
    0x58FBD6, 0x58FBF5, 0x58FC7A, 0x58FC99, 0x58FD1E, 0x58FD3D, 0x58FDC2, 0x58FDE1,
)}
MMX = {0x490D07, 0x490D69, 0x491717, 0x491752, 0x4922FE, 0x492339, 0x4938D9, 0x493914,
       0x4956E7, 0x495722}
NONFINITE = {0x58AFBB, 0x58AFC0, 0x58B001, 0x58B266, 0x58B268}
STACK_JUMPS = {0x583F70, 0x585CE4}
OBJECT = 0x180000


class LdeReference(Reference):
    def execute(self, va, body, state):
        # The indexed jump right after 5214A9 emits only a C expression,
        # without the VA comment used by the owner scanner.
        if 0x5214A9 in body:
            body = body | {0x5214AF}
        reason = super().execute(va, body, state)
        if reason:
            return reason
        if self.stop == SP - 16 and not (va == 0x5090D0 and self.last == 0x509110
                and self.end == "call" and self.cpu.mem_read(self.stop, 4) == bytes.fromhex("0f a2 c3 00")):
            return "unexpected stack transfer"


class IntegerReference(LdeReference):
    def instruction(self, cpu, addr, size, user):
        if not self.end and addr in self.body:
            op = self.decode(addr)[0]
            if op.startswith("f") or op in ("cpuid", "rdtsc", "int3", "hlt", "emms"):
                self.unsupported = op
                cpu.emu_stop()
                return
        super().instruction(cpu, addr, size, user)


def inputs():
    for value, count, arg in [(OBJECT, OBJECT, 0), (0, OBJECT, 0), (1, OBJECT, 0),
                              (OBJECT, OBJECT, OBJECT), (OBJECT, 1, OBJECT), (0, 1, 1),
                              (OBJECT, 0, 0), (1, 1, OBJECT)]:
        regs = [value, count, value, value, SP, SP + 256, value, value]
        stack = {SP: RETURN, SP + 260: RETURN, LOW: 0xffffffff, LOW + 24: LOW}
        if arg:
            stack.update((SP + i * 4, arg) for i in range(1, 10))
        yield regs, 0x202, 0, stack
    # Interior entries also see a caller's locals and pointers to nested objects.
    for count, frame, result, nested in (
        (2, SP + 256, OBJECT, False), (OBJECT, SP + 256, OBJECT, True),
        (2, 0, OBJECT, True), (OBJECT, 1, 1, True), (OBJECT, SP + 256, 0, True),
        (0, SP + 256, OBJECT, True), (2, 1, 1, True),
    ):
        regs = [result, count, OBJECT, OBJECT, SP, frame, OBJECT, OBJECT]
        stack = {SP: RETURN, LOW: 0xffffffff, LOW + 24: LOW}
        stack.update((SP + i * 4, OBJECT) for i in range(-10, 95) if i)
        if nested:
            stack.update((OBJECT + i * 4, OBJECT + 0x10000) for i in range(-4, 48))
        stack[SP + 260] = RETURN
        yield regs, 0x202, 0, stack
    # Bitmap loops keep the stride or the pixel count in one register and
    # the source and destination in others. Exercise small counts independently.
    p = 0x30000
    for field, arg in ((p, 1), (1, p), (0, 1), (p, p), (p, 0)):
        stack = {SP: RETURN, LOW: 0xffffffff, LOW + 24: LOW, SP + 260: RETURN}
        stack.update((SP + i * 4, arg) for i in range(1, 32))
        if field:
            stack.update((p + i * 4, field) for i in range(16))
        for regs in ([p, p, p, p, SP, SP + 256, p, p], [p, 1, p, p, SP, SP + 256, p, 1],
                     [1, p, 1, p, SP, SP + 256, 1, p], [1, 1, 1, p, SP, SP + 256, p, p],
                     [p, 1, 1, 1, SP, p, 1, p]):
            yield regs, 0x202, 0, stack


def select(ref, va, body, targets, states):
    reason = "unknown"
    for regs, flags, depth, words in states:
        ref.unsupported = None
        state = regs, flags, depth, words
        try:
            reason = ref.execute(va, body, state)
            if reason == "bad return" and SP < ref.slot < SP + 0x8000 and not ref.slot % 4:
                state = regs, flags, depth, {**words, ref.slot: RETURN}
                reason = ref.execute(va, body, state)
        except (StopIteration, OverflowError, ValueError):
            reason = "invalid"
            continue
        if ref.unsupported:
            return None, ref.unsupported
        if not reason:
            if ref.end == "ret" or ref.stop in targets:
                return state, None
            reason = "unknown target"
    return None, reason


def fixtures():
    cases, tops = {}, {}
    with Path(__file__).with_name("fixtures.tsv").open(encoding="ascii", newline="") as stream:
        rows = csv.reader(stream, delimiter="\t")
        if next(rows) != ["entries", *NAMES, "eflags", "depth", "top", "dwords"]:
            raise ValueError("Wrong LDE3 fixture header")
        for addresses, *registers, flags, depth, top, changes in rows:
            regs = [int(x, 16) for x in registers]
            if (len(regs) != 8 or regs[4] != SP or not 0 <= int(depth) <= 8 or not 0 <= int(top) < 8
                    or int(flags, 16) & ~0xad7):
                raise ValueError(f"Invalid entry state at line {rows.line_num}")
            words = {SP: RETURN, SP + 260: RETURN, LOW: 0xffffffff, LOW + 24: LOW}
            if changes != "-":
                for item in changes.split():
                    key, value = (int(x, 16) for x in item.split("="))
                    if not (LOW <= key <= BASE - 4 or 0x602000 <= key <= 0x63bffc):
                        raise ValueError(f"Invalid test word {item}")
                    if any(k != key and abs(k - key) < 4 for k in words):
                        raise ValueError(f"Overlapping word {item}")
                    words[key] = value
            for address in addresses.split():
                va = int(address, 16)
                if va in cases:
                    raise ValueError(f"Duplicate entry {address}")
                cases[va] = regs, int(flags, 16), int(depth), words
                if int(top):
                    tops[va] = int(top)
    return cases, tops


def check(game, generated, out):
    original = checked_file(game, IMAGE, SHA256)
    data = bytearray(original.read_bytes())
    with pefile.PE(data=bytes(data)) as pe:
        local_only(data, lambda va: pe.get_offset_from_rva(va - BASE))
    if data != (generated / "mem_image.bin").read_bytes():
        raise ValueError("Pre-lift image changed")
    with pefile.PE(data=bytes(data)) as pe:
        image = bytearray(pe.get_memory_mapped_image())
        slots = {i.address for dll in pe.DIRECTORY_ENTRY_IMPORT for i in dll.imports}
    for slot in slots:
        struct.pack_into("<I", image, slot - BASE, slot)
    if len(slots) != 465 or image[0x1214af:0x1214b6] != bytes.fromhex("ff 24 8d 64 15 52 00"):
        raise ValueError("Unexpected LDE3 import or switch table")
    for va, trap in TRAPS.items():
        if image[va - BASE:trap - BASE + 2] != bytes.fromhex("83 c4 2c cd 06"):
            raise ValueError(f"Unexpected interrupt site at {va:x}")
    memory = out / "reference.bin"
    memory.write_bytes(image)
    bodies, _ = owners(generated / "src")
    cases, tops = fixtures()
    ref = IntegerReference(bytes(image), 0x602000, stack_jumps=STACK_JUMPS)
    states, targets = list(inputs()), set(bodies) | slots
    for va, body in sorted(bodies.items()):
        if va in cases:
            continue
        state, reason = select(ref, va, body, targets, states)
        if not state:
            raise AssertionError(f"Missing valid LDE3 input for {va:08X}: {reason}")
        cases[va] = state
    with (out / "inputs.tsv").open("x", encoding="ascii") as stream:
        for va, (regs, flags, depth, words) in sorted(cases.items()):
            print(f"{va:08X}", *(f"{n:x}" for n in regs), f"{flags:x}", depth, tops.get(va, 0),
                  " ".join(f"{a:x}={v:x}" for a, v in words.items()), sep="\t", file=stream)
    checked = LdeReference(bytes(image), 0x602000, stack_jumps=STACK_JUMPS, fp_equal=True, fp_top=tops,
                           breakpoints=TRAPS, nonfinite=NONFINITE, mmx_entries=MMX)
    return compare_entries(IMAGE, generated, out, cases, checked, slots | {SP - 16}, memory=memory)
