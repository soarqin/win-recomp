"""Dispatch real PE32 entries in a separate process. Compare up to the first ABI boundary."""
import csv
import hashlib
import math
import re
import struct
import subprocess
import threading
from functools import lru_cache
from pathlib import Path

import capstone as cs
import pefile
import unicorn as uc
from unicorn import x86_const as x

from common.tools import PC, zig
from games.rich4.generate import IMAGE, REPORT, SHA256, checked_file

BASE, LIMIT, LOW = 0x400000, 0x600000, 0x10000
SP, RETURN = 0x280000, 0x300000
NAMES = "eax ecx edx ebx esp ebp esi edi".split()
REGS = [getattr(x, "UC_X86_REG_" + name.upper()) for name in NAMES]
FLAGS = ("CF", "PF", "AF", "ZF", "SF", "OF")
BITS = (1, 4, 16, 64, 128, 2048)
DECODER = cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_32)
DECODER.detail = True


def owners(src):
    entries = {}
    aliases = {}
    for path in src.glob("recomp_0*.c"):
        text = path.read_text(encoding="ascii")
        for name, body in re.findall(r"^void sub_([A-F0-9]+)\(void\) \{\n(.*?)^\}", text, re.M | re.S):
            entries[int(name, 16)] = {int(addr, 16) for addr in re.findall(
                r"(?:/\* 0x|^L_)([A-F0-9]{8}):", body, re.M)}
        for a, b in re.findall(r"g_alias_entry = 0x(\w+)u; sub_(\w+)\(\);", text):
            aliases[int(a, 16)] = int(b, 16)
    entries.update((k, entries[v]) for k, v in aliases.items())
    return entries, aliases


def fixtures(path):
    cases = {}
    with path.open(encoding="ascii", newline="") as stream:
        rows = csv.reader(stream, delimiter="\t")
        if next(rows) != ["entries", *NAMES, "x87", "dwords"]:
            raise ValueError("Wrong fixture header")
        for addresses, *registers, depth, memory in rows:
            regs = [int(num, 16) for num in registers]
            if len(regs) != 8 or regs[4] != SP or not 0 <= int(depth) <= 7:
                raise ValueError(f"Invalid registers on line {rows.line_num}")
            words = {SP: RETURN, SP + 260: RETURN, LOW: 0xffffffff, LOW + 24: LOW}
            if memory != "-":
                for field in memory.split():
                    a, value = (int(n, 16) for n in field.split("="))
                    if not (LOW <= a <= BASE - 4 or 0x463000 <= a <= LIMIT - 4):
                        raise ValueError(f"Fixture outside data or stack at {a:x}")
                    if any(abs(a - k) < 4 and a != k for k in words):
                        raise ValueError(f"Overlapping fixture words at {a:x}")
                    words[a] = value
            for number in addresses.split():
                va = int(number, 16)
                if va in cases:
                    raise ValueError(f"Duplicate fixture {number}")
                cases[va] = regs, 0x202, int(depth), words
    return cases


class Reference:
    def __init__(self, image):
        self.memory = bytearray(LIMIT)
        self.memory[BASE:BASE + len(image)] = image
        m = self.cpu = uc.Uc(uc.UC_ARCH_X86, uc.UC_MODE_32)
        m.mem_map(LOW, LIMIT - LOW)
        m.mem_write(BASE, image)
        helper = LIMIT + 0x1000
        m.mem_map(helper, 0x2000)
        flat = 0xffff | (0x93 << 40) | (0xf << 48) | (0xc << 52)
        teb = 0xfff | (LOW << 16) | (0xf3 << 40) | (4 << 52)
        m.mem_write(helper+8, struct.pack("<QQ", teb, flat))
        m.reg_write(x.UC_X86_REG_GDTR, (0, helper, 24, 0))
        m.reg_write(x.UC_X86_REG_FS, 0xb)
        for seg in (x.UC_X86_REG_SS, x.UC_X86_REG_DS, x.UC_X86_REG_ES):
            m.reg_write(seg, 0x10)
        m.mem_write(helper+80, struct.pack("<H", 0x27f))
        init = b"\xdb\xe3\xd9\x2d" + struct.pack("<I", helper+80)
        m.mem_write(helper+128, init + b"\xd9\xe8"*7)
        self.contexts = []
        for n in range(8):
            m.emu_start(helper+128, helper+128+len(init)+2*n)
            self.contexts.append(m.context_save())
        self.pages = set()
        m.hook_add(uc.UC_HOOK_CODE, self.instruction)
        m.hook_add(uc.UC_HOOK_MEM_WRITE, self.write)

    def write(self, cpu, access, addr, size, value, user):
        self.pages.update((addr & ~4095, (addr+size-1) & ~4095))

    @lru_cache(None)
    def decode(self, addr):
        ins = next(DECODER.disasm(bytes(self.memory[addr:addr+15]), addr, count=1))
        mask, defined = 0, 0
        if not ins.mnemonic.startswith("f"):
            for name, bit in zip(FLAGS, BITS):
                if ins.eflags & getattr(cs.x86, "X86_EFLAGS_UNDEFINED_"+name):
                    mask |= bit
                elif any(ins.eflags & getattr(cs.x86, "X86_EFLAGS_"+kind+name, 0)
                         for kind in ("MODIFY_", "RESET_", "SET_")):
                    defined |= bit
        if ins.mnemonic in ("imul", "mul"):
            mask, defined = 0xd4, 0x801
        return ins.mnemonic, mask, defined

    def instruction(self, cpu, addr, size, user):
        if self.end or addr not in self.body:
            self.end = self.end or "jump"
            cpu.emu_stop()
            return
        self.last = addr
        self.count += 1
        if self.memory[addr:addr+2] == b"\xcd\x06":
            self.end = "interrupt"
            cpu.emu_stop()
            return
        op, mask, defined = self.decode(addr)
        self.flags = self.flags & ~mask | defined
        if op in ("call", "ret"):
            self.end = op
            self.resume = addr + size
            self.slot = cpu.reg_read(x.UC_X86_REG_ESP)

    def execute(self, va, body, state):
        m = self.cpu
        for p in self.pages:
            if LOW <= p < LIMIT:
                m.mem_write(p, bytes(self.memory[p:p+4096]))
        self.pages.clear()
        regs, flags, depth, words = state
        m.context_restore(self.contexts[depth])
        if va == 0x458462:
            # This continuation consumes an incoming equal x87 comparison.
            m.reg_write(x.UC_X86_REG_FPSW, 0x4000)
        for reg, value in zip(REGS, regs):
            m.reg_write(reg, value)
        m.reg_write(x.UC_X86_REG_EFLAGS, flags)
        for a, v in words.items():
            m.mem_write(a, struct.pack("<I", v))
            self.write(m, 0, a, 4, v, None)
        self.end, self.last, self.count, self.body = "", va, 0, body
        self.flags = sum(BITS)
        try:
            limit = 4_000_000 if va in (0x409f6d, 0x4556e8, 0x455711, 0x456180, 0x456ba5) else 10_000
            m.emu_start(va, 0, count=limit)
        except uc.UcError as exc:
            return f"fault {self.last:x} {exc.errno}"
        if not self.end or not self.count or self.count >= limit:
            return f"timeout {self.last:x}"
        self.stop = m.reg_read(x.UC_X86_REG_EIP)
        if self.end == "ret":
            if not LOW <= self.slot <= LIMIT - 4:
                return "bad return slot"
            if self.stop != RETURN or self.stop != int.from_bytes(m.mem_read(self.slot, 4), "little"):
                return "bad return"
        elif not self.stop:
            return "null call"
        self.regs = [m.reg_read(r) for r in REGS]
        self.eflags = m.reg_read(x.UC_X86_REG_EFLAGS)
        top = (m.reg_read(x.UC_X86_REG_FPSW) >> 11) & 7
        self.cw = m.reg_read(x.UC_X86_REG_FPCW)
        self.depth = (-top) & 7
        self.st = []
        for i in range(self.depth):
            frac, exp = m.reg_read(x.UC_X86_REG_FP0 + ((top+i) & 7))
            if exp & 0x7fff == 0x7fff:
                return "invalid x87"
            try:
                self.st.append(math.ldexp(float(-frac if exp & 0x8000 else frac), (exp & 0x7fff) - 16446))
            except OverflowError:
                return "x87 range"
        if any(p < LOW or p >= LIMIT or BASE <= p < 0x463000 for p in self.pages):
            return "invalid write"


class Compiled:
    def __init__(self, exe, memory):
        self.proc = subprocess.Popen([exe, memory], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.timer = threading.Timer(120, self.proc.kill)
        self.timer.start()

    def __enter__(self):
        return self

    def __exit__(self, kind, value, trace):
        self.timer.cancel()
        if kind:
            self.proc.kill()
            self.proc.communicate()
            return
        self.proc.stdin.close()
        self.proc.stdout.close()
        if self.proc.wait(timeout=5):
            raise RuntimeError("Probe failed")

    def compare(self, index, va, owner, state, ref):
        regs, flags, depth, words = state
        request = struct.pack("<12I", index, *regs, flags, depth, len(words))
        request += b"".join(struct.pack("<II", k, v) for k, v in words.items())
        self.proc.stdin.write(request)
        self.proc.stdin.flush()
        read = self.proc.stdout.read
        packet = read(128)
        if len(packet) != 128:
            raise RuntimeError(f"Probe stopped at {va:08X}")
        entry, actual, returned, target, *values, eflags, fp, cw, count = struct.unpack_from("<16I", packet)
        st = struct.unpack_from("<8d", packet, 64)
        pages = {int.from_bytes(read(4), "little"): read(4096) for i in range(count)}
        if len(pages) != count or any(len(data) != 4096 for data in pages.values()):
            raise ValueError(f"Invalid write log at {va:08X}")
        diff = []
        if entry != va or owner != actual:
            diff.append(f"dispatch {entry:x} via {actual:x}")
        if ref.end == "interrupt":
            if returned != 2 or target != ref.last:
                diff.append("missing Watcom interrupt")
        elif returned != (ref.end == "ret") or (not returned and target != ref.stop):
            diff.append(f"target {target:x}/{ref.stop:x}")
        for name, a, b in zip(NAMES, values, ref.regs):
            if a != b:
                diff.append(f"{name} {a:x}/{b:x}")
        if (eflags ^ ref.eflags) & ref.flags:
            diff.append(f"flags {(eflags ^ ref.eflags) & ref.flags:x}")
        if cw != ref.cw:
            diff.append(f"control {cw:x}/{ref.cw:x}")
        if fp != ref.depth or any(not math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-25)
                                  for a, b in zip(st, ref.st)):
            diff.append(f"fp {fp} {st[:fp]}/{ref.st}")
        if ref.end == "call" and (ref.slot - 4 != ref.regs[4] or ref.slot & 3):
            diff.append("invalid call stack")
        result = hashlib.sha256(packet)
        for p in sorted(ref.pages | pages.keys()):
            expected = ref.cpu.mem_read(p, 4096)
            got = pages.get(p, ref.memory[p:p+4096])
            result.update(struct.pack("<I", p))
            result.update(got)
            if ref.end == "call" and p == ref.regs[4] & ~4095:
                offset = ref.regs[4] - p
                if int.from_bytes(expected[offset:offset+4], "little") != ref.resume:
                    diff.append("call frame")
                expected[offset:offset+4] = struct.pack("<I", 0xdead0000)
            if expected != got:
                start = next(i for i in range(4096) if expected[i] != got[i])
                diff.append(f"mem {p+start:x} {got[start:start+4].hex()}/{expected[start:start+4].hex()}")
        if diff:
            raise AssertionError(f"{va:08X} at {ref.last:08X}: {' '.join(diff)}")
        return hashlib.sha256(request).hexdigest(), result.hexdigest()


def verify_image(game, path):
    data = bytearray(checked_file(game, IMAGE, SHA256).read_bytes())
    with pefile.PE(data=bytes(data)) as pe:
        slots = {i.address for dll in pe.DIRECTORY_ENTRY_IMPORT for i in dll.imports}
        expected = bytearray(pe.OPTIONAL_HEADER.SizeOfImage)
        expected[:pe.OPTIONAL_HEADER.SizeOfHeaders] = data[:pe.OPTIONAL_HEADER.SizeOfHeaders]
        for section in pe.sections:
            if section.PointerToRawData:
                start = section.VirtualAddress
                expected[start:start+section.SizeOfRawData] = section.get_data()
    for i, (old, sites) in enumerate(REPORT.items()):
        target = 0x89c00 + i*40
        for count in (1, 2, 3, 4):
            start = old - BASE + max(count, 2)*8
            expected[target+count*8:target+count*8+8] = expected[start:start+8]
        for site in sites:
            struct.pack_into("<I", expected, site-BASE, BASE+target)
    for slot in slots:
        struct.pack_into("<I", expected, slot - BASE, slot)
    image = path.read_bytes()
    if image != expected or len(slots) != 122:
        raise ValueError("Unexpected guest image or IAT")
    return image, slots


def build_probe(src, out):
    exe = out / "probe.exe"
    subprocess.run([zig(), "cc", "-w", "-fno-sanitize=undefined", "-fwrapv", "-fno-strict-aliasing",
                    "-fno-math-errno", "-O0", "-DRECOMP_TRACE", "-DRECOMP_LOCAL_REGS",
                    "-I", src, "-I", PC / "runtime/recomp32", Path(__file__).with_name("probe.c"),
                    *sorted(src.glob("recomp_0*.c")), "-o", exe], cwd=out, check=True, timeout=180)
    return exe


def check(game, generated, out):
    src = generated / "src"
    memory = generated / "mem_image.bin"
    image, slots = verify_image(game, memory)
    slots.update(0x20000+x for x in (8, 0x18, 0x58, 0x108, 0x11c, 0x144, 0x154, 0x164, 0x168, 0x16c, 0x180))
    bodies, aliases = owners(src)
    cases = fixtures(Path(__file__).with_name("fixtures.tsv"))
    keys = (generated / "blocks.txt").read_text(encoding="ascii").splitlines()
    if (not cases or cases.keys() != bodies.keys() or
            keys != [f"{IMAGE} {va:08X}" for va in sorted(bodies)]):
        raise ValueError("Fixture, owner and dispatch inventories differ")
    ref = Reference(image)
    exe = build_probe(src, out)
    report = out / "probes.tsv"
    passed = set()
    with Compiled(exe, memory) as runner, report.open("x", newline="", encoding="ascii") as f:
        writer = csv.writer(f, delimiter="\t")
        writer.writerow(("module", "entry", "owner", "fixture_sha256", "instructions", "last", "exit",
                         "next", "result_sha256"))
        for index, va in enumerate(sorted(bodies)):
            case = cases[va]
            owner = aliases.get(va, va)
            reason = ref.execute(va, bodies[va], case)
            if reason:
                raise AssertionError(f"Reference {va:08X}: {reason}")
            if ref.end not in ("ret", "interrupt") and ref.stop not in bodies and ref.stop not in slots:
                raise AssertionError(f"Unknown target {va:08X} -> {ref.stop:08X}")
            digest, result = runner.compare(index, va, owner, case, ref)
            writer.writerow((IMAGE, f"{va:08X}", f"{owner:08X}", digest, ref.count,
                             f"{ref.last:08X}", ref.end, f"{ref.stop:08X}", result))
            passed.add(keys[index])
    print(f"PE32 comparisons: {len(passed)} passed ({len(cases.keys() & aliases.keys())} aliases) {report}", flush=True)
    return passed
