"""Run each compiled NE entry against the corresponding original x86 path."""

import argparse
import csv
import ctypes as ct
import hashlib
import math
import re
import struct
import subprocess
import sys
from pathlib import Path

import capstone as cs
from capstone import x86_const as C
from unicorn import (
    UC_ARCH_X86,
    UC_HOOK_CODE,
    UC_HOOK_MEM_WRITE,
    UC_MODE_16,
    UC_PROT_ALL,
    Uc,
    UcError,
)
from unicorn import x86_const as X

from common.tools import PC, zig
from common.windows import checked_file
from games.civ2.generate import MODULES

SIZE = 0x110000
MEM = ct.c_ubyte * SIZE
REGS = ct.c_uint32 * 18
FPU = ct.c_double * 8
NAMES = [
    "EAX",
    "EBX",
    "ECX",
    "EDX",
    "ESI",
    "EDI",
    "EBP",
    "ESP",
    "CS",
    "DS",
    "ES",
    "SS",
    "FS",
    "GS",
    "EFLAGS",
    "IP",
]
REG = [getattr(X, "UC_X86_REG_" + n) for n in NAMES]
FLAGS = {"CF": 1, "PF": 4, "AF": 16, "ZF": 64, "SF": 128, "OF": 2048}
md = cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_16)
md.detail = True


def load(game, generated, modules_to_load=MODULES, values=None):
    sys.path.insert(0, str(PC / "tools/ne"))
    import gen_image
    from ne_parse import parse_ne

    files = [checked_file(game, k, v) for k, v in modules_to_load.items()]
    nes = gen_image.renumber_all([parse_ne(str(p)) for p in files])
    image, bases, _ = gen_image.build(nes)
    if image != (generated / "mem_image.bin").read_bytes():
        raise ValueError("Unexpected relocated NE image")
    api = (generated / "runtime/runtime_api.h").read_text()
    imports = {
        (sym.split("_")[0], int(num)): sym
        for sym, num in re.findall(r"void (\w+)\(CPU \*cpu\);  /\* @(\d+)", api)
    }
    exports = {(ne.module_name, e.ordinal): (e.segment, e.offset) for ne in nes for e in ne.entries}
    modules = {}
    code = {}
    traps = {}
    for ne in nes:
        for s in ne.segments:
            if not s.is_code or not s.data:
                continue
            modules[s.index] = f"{ne.module_name} {s.index - ne.seg_base:03d}"
            data = image[bases[s.index] : bases[s.index] + len(s.data)]
            for r in s.relocations:
                if (r.flags & 3) != 1:
                    continue
                name = ne.module_names[r.module_idx - 1].upper()
                key = name, r.ordinal
                if key in exports:
                    seg, off = exports[key]
                elif key == ("WIN87EM", 1) and r.src_type != 3:
                    seg, off = 0xFFFF, 0xFFFF
                elif values and key in values and r.src_type == 5:
                    seg, off = 0, values[key]
                elif key == ("KERNEL", 113):
                    seg, off = 0, 0
                else:
                    seg, off = 0xC000 + r.module_idx, r.ordinal
                    traps[s.index, seg, off] = imports[key]
                for offset in gen_image.chain_offsets(s, r):
                    if r.src_type == 3:
                        struct.pack_into("<HH", data, offset, off, seg)
                    elif r.src_type in (2, 5):
                        struct.pack_into("<H", data, offset, seg if r.src_type == 2 else off)
                    else:
                        raise ValueError(r)
            code[s.index] = bytes(data)
    return modules, code, traps


def compile_probe(exe, generated, out):
    objects = exe.parent.parent / "games" / generated.parent.name / "CMakeFiles" / (exe.stem + ".dir")
    ext = ".obj" if sys.platform == "win32" else ".o"
    (obj,) = objects.rglob("_dispatch.c" + ext)
    files = [obj.parent / (p.name + ext) for p in sorted((generated / "src").glob("seg*.c"))]
    api = (generated / "runtime/runtime_api.h").read_text()
    names = re.findall(r"^void (\w+)\(CPU \*cpu\);  /\* @", api, re.MULTILINE)
    (out / "imports.inc").write_text("".join(f"IMPORT({sym})\n" for sym in names), encoding="ascii")
    subprocess.run(
        [
            zig(),
            "cc",
            "-shared",
            "-O1",
            "-w",
            "-I",
            out,
            "-I",
            generated / "runtime",
            "-I",
            PC / "runtime/win16",
            Path(__file__).with_name("probe.c"),
            *files,
            obj,
            "-o",
            out / "probe.dll",
        ],
        cwd=out,
        check=True,
        timeout=120,
    )


def entries(generated, modules):
    result = {}
    # An internal goto stays inside the current compiled body. Calls and tail
    # transfers enter another traced function, including at secondary labels.
    for src in sorted((generated / "src").glob("seg*.c")):
        for body in src.read_text().split("void seg")[1:]:
            s, h = body[:8].split("_")
            seg, off = int(s), int(h, 16)
            if f'TRACE_FN("seg{s}_{h}")' not in body:
                raise ValueError(body[:8])
            exits = {int(t, 16) for t in re.findall(r"seg" + s + r"_([0-9A-F]{4})\(cpu\); return;", body)}
            result[f"{modules[seg]}:{h}"] = (seg, off, exits)
    if list(result) != (generated / "blocks.txt").read_text().splitlines():
        raise ValueError("NE probe inventory differs from emitted labels")
    return result


def flag_effect(ins):
    # MUL leaves SF undefined even on Capstone versions that list it as modified.
    if ins.mnemonic in ("imul", "mul"):
        return 0x801, 0xD4
    if ins.mnemonic in ("test", "xor", "or", "and"):
        return 0x8C5, 0x10
    if ins.mnemonic.startswith("f"):
        return 0, 0
    f = ins.eflags
    defined = undefined = 0
    for name, bit in FLAGS.items():
        if f & getattr(C, "X86_EFLAGS_UNDEFINED_" + name):
            undefined |= bit
        elif any(
            f & getattr(C, "X86_EFLAGS_" + action + "_" + name, 0) for action in ("MODIFY", "RESET", "SET")
        ):
            defined |= bit
    return defined, undefined


class Reference:
    instruction_limit = 10000

    def __init__(self, dll, known):
        self.known = known
        self.memcmp = ct.CDLL("msvcrt" if sys.platform == "win32" else None).memcmp
        self.memcmp.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_size_t]
        self.run = ct.CDLL(str(dll)).probe
        self.run.argtypes = (REGS, MEM, FPU)
        self.run.restype = ct.c_char_p
        self.native, self.ref, self.initial = MEM(), MEM(), MEM()
        self.uc = u = Uc(UC_ARCH_X86, UC_MODE_16)
        u.mem_map_ptr(0, SIZE, UC_PROT_ALL, ct.addressof(self.ref))
        u.hook_add(UC_HOOK_CODE, self.instruction)
        u.hook_add(UC_HOOK_MEM_WRITE, self.write)
        self.seg = None
        u.reg_write(X.UC_X86_REG_FPCW, 0x37F)
        for i in (0, 1):
            u.reg_write(X.UC_X86_REG_FP0 + i, (1 << 63, 16383))
        u.reg_write(X.UC_X86_REG_FPTAG, 0xFFF0)
        self.context = u.context_save()

    def write(self, u, access, addr, size, value, _):
        self.writes.update(range(addr, addr + size))

    def instruction(self, u, addr, size, _):
        off = addr - self.base
        if self.end or (self.count and off in self.exits):
            self.end = self.end or "branch"
            self.dest = addr - u.reg_read(REG[8]) * 16
            u.emu_stop()
            return
        if self.count >= self.instruction_limit or not 0 <= off < len(self.code):
            self.end = "limit"
            u.emu_stop()
            return
        if off not in self.decoded:
            ins = next(md.disasm(self.code[off : off + 16], off, 1), None)
            if not ins:
                self.end = "invalid"
                u.emu_stop()
                return
            self.decoded[off] = ins, flag_effect(ins)
        ins, (defined, undefined) = self.decoded[off]
        if size != ins.size or self.code[off : off + size] != bytes(self.ref[addr : addr + size]):
            self.end = "code changed"
            u.emu_stop()
            return
        self.count += 1
        self.last = ins
        op = ins.mnemonic
        if op in ("shr", "shl", "sar", "rcr", "rcl", "ror", "rol", "sal", "shld", "shrd"):
            amount = ins.operands[-1]
            n = (u.reg_read(X.UC_X86_REG_CL) if amount.type == C.X86_OP_REG else amount.imm) & 31
            if not n:
                defined = undefined = 0
            elif n != 1:
                undefined |= 2048
            else:
                defined |= 2048
                undefined &= ~2048
        self.mask = (self.mask | defined) & ~undefined
        if op in ("call", "lcall"):
            self.end = "call"
        elif op in ("ret", "retf"):
            self.end = "return"
            self.retsp = u.reg_read(X.UC_X86_REG_SP)
        elif op in ("jmp", "ljmp") and ins.operands[0].type != C.X86_OP_IMM:
            self.end = "indirect"
        elif op in ("int", "int3"):
            self.end = "interrupt"
            self.dest = 3 if op == "int3" else ins.operands[0].imm
            u.emu_stop()
        elif op.startswith("f"):
            self.fp = True
        elif op in ("iret", "lar", "lsl"):
            self.end = "special-" + op
            u.emu_stop()

    def compare(self, seg, off, exits, code, traps, regs, patches):
        u = self.uc
        if self.seg != seg:
            self.seg = seg
            self.code = code
            self.base = seg * 16
            self.decoded = {}
            u.ctl_flush_tb()
        ct.memset(self.initial, 0, SIZE)
        ct.memmove(ct.addressof(self.initial) + self.base, code, len(code))
        for addr, data in patches:
            if addr < self.base + len(code) and addr + len(data) > self.base:
                u.ctl_flush_tb()
            ct.memmove(ct.addressof(self.initial) + addr, data, len(data))
        ct.memmove(self.ref, self.initial, SIZE)
        ct.memmove(self.native, self.initial, SIZE)
        self.fp = False
        u.context_restore(self.context)
        self.writes = set()
        self.count = 0
        self.exits = exits
        self.end = None
        self.dest = None
        self.last = None
        self.mask = 0xED5
        for r, v in zip(REG, regs):
            u.reg_write(r, v)
        try:
            u.emu_start(self.base + off, SIZE)
        except UcError as err:
            return f"fault {err}"
        if self.end not in ("call", "branch", "return", "indirect", "interrupt") or self.dest is None:
            return str(self.end)
        ref = [u.reg_read(r) for r in REG]
        if self.end == "interrupt":
            wanted = f"int{self.dest:02X}"
        elif self.end == "return":
            wanted = "return"
        else:
            wanted = traps.get((seg, ref[8], self.dest), f"seg{ref[8]:03d}_{self.dest:04X}")
        compiled = REGS(*regs)
        fp = FPU(1, 1)
        target = self.run(compiled, self.native, fp).decode()
        if target != wanted:
            return f"target {target} expected {wanted}"
        for k in range(15):
            expected = ref[k] if k != 8 else seg
            mask = self.mask if k == 14 else 0xFFFFFFFF
            if (compiled[k] ^ expected) & mask:
                return f"{NAMES[k]} {compiled[k]:x} expected {expected:x} mask {mask:x}"
        if self.fp:
            status = u.reg_read(X.UC_X86_REG_FPSW)
            top = (status >> 11) & 7
            if compiled[16] != u.reg_read(X.UC_X86_REG_FPCW) or ((compiled[17] ^ status) & 0x7F00):
                return f"x87 {compiled[16]:x},{compiled[17]:x} expected {u.reg_read(X.UC_X86_REG_FPCW):x},{status:x}"
            for i in range(8):
                j = (top + i) & 7
                if (u.reg_read(X.UC_X86_REG_FPTAG) >> (2 * j)) & 3 == 3:
                    break
                man, exp = u.reg_read(X.UC_X86_REG_FP0 + j)
                if exp & 32767 == 32767:
                    return "x87 nonfinite"
                val = math.inf if exp & 32767 >= 17407 else math.ldexp(man, (exp & 32767) - 16383 - 63)
                if exp & 32768:
                    val = -val
                if fp[i] != val:
                    return f"st{i} {fp[i]} expected {val}"
        if self.memcmp(self.ref, self.native, SIZE):
            i = next(i for i, (a, b) in enumerate(zip(self.ref, self.native)) if a != b)
            return f"memory {i:x} {self.native[i]:x} expected {self.ref[i]:x}"
        # Lifted returns pop the guest frame, then use the native continuation.
        # Recover the guest destination from the checked stack and cleanup size.
        if self.end == "return":
            ins = self.last
            pop = ins.operands[0].imm if ins.operands else 0
            far = ins.mnemonic == "retf"
            ptr = (compiled[7] - pop - (4 if far else 2)) & 65535
            addr = compiled[11] * 16 + ptr
            ip, cs = struct.unpack_from("<HH", self.native, addr)
            if ptr != self.retsp or ip != self.dest or (cs if far else seg) != ref[8]:
                return "return stack"
        if (
            self.end in ("call", "branch", "indirect")
            and wanted.startswith("seg")
            and (ref[8], self.dest) not in self.known
        ):
            return f"unknown {wanted}"
        self.result = (
            ref,
            target,
            list(fp),
            compiled[16],
            compiled[17],
            [(i, self.ref[i]) for i in sorted(self.writes)],
        )
        return None


def fixtures(known, path=Path(__file__).with_name("fixtures.tsv")):
    states = {}
    for line in path.read_text(encoding="ascii").splitlines():
        if line.startswith("#"):
            continue
        names, init = line.split("\t")
        updates = {}
        writes = []
        for item in init.split():
            where, value = item.split("=")
            if where in NAMES:
                if where in ("IP", "CS") or where in updates:
                    raise ValueError(item)
                updates[where] = int(value, 16)
            else:
                start = int(where, 16)
                raw, sep, count = value.partition("*")
                n = int(count) if sep else 1
                data = bytes.fromhex(raw)
                if not data or not 1 <= n <= 1024 or not 0 <= start <= SIZE - len(data) * n:
                    raise ValueError(item)
                writes.append((start, data * n))
        for label in names.split(","):
            address = int(label[:3]), int(label[4:], 16)
            if address not in known or address in states:
                raise ValueError(label)
            states[address] = (updates, writes, init)
    return states


def inputs(seg, off, states):
    updates, patches, init = states.get((seg, off), ({}, [], "-"))
    regs = [1, 0x120, 1, 0, 0x140, 0x180, 0x8000, 0x9000, seg, 0x3000, 0x5000, 0x7000, 0, 0, 0x202, off]
    for register, value in updates.items():
        regs[NAMES.index(register)] = value
    return regs, patches, init


def compare_all(game, generated, out, reverse=False, *, images=MODULES, values=None,
                inputs_file=Path(__file__).with_name("fixtures.tsv"), limit=10000):
    modules, code, traps = load(game, generated, images, values)
    cases = entries(generated, modules)
    known = {(s, o) for s, o, _ in cases.values()}
    states = fixtures(known, inputs_file)
    ref = Reference(out / "probe.dll", known)
    ref.instruction_limit = limit
    report = out / ("reverse.tsv" if reverse else "probes.tsv")
    with report.open("x", encoding="ascii", newline="") as f:
        writer = csv.writer(f, delimiter="\t")
        writer.writerow(
            (
                "entry",
                "global",
                "registers",
                "memory_and_overrides",
                "instructions",
                "last",
                "exit",
                "next",
                "cs_ip",
                "flags_mask",
                "result_sha256",
            )
        )
        for key in reversed(cases) if reverse else cases:
            seg, off, exits = cases[key]
            regs, patches, init = inputs(seg, off, states)
            reason = ref.compare(seg, off, exits, code[seg], traps, regs, patches)
            if reason:
                raise AssertionError(f"{key} ({init}): {reason}")
            digest = hashlib.sha256(repr(ref.result).encode("ascii")).hexdigest()
            writer.writerow(
                (
                    key,
                    f"{seg:03d}_{off:04X}",
                    ",".join(f"{v:x}" for v in regs),
                    init,
                    ref.count,
                    f"{ref.last.address:04X}",
                    ref.end,
                    ref.result[1],
                    f"{ref.result[0][8]:04X}:{ref.dest:04X}",
                    f"{ref.mask:04X}",
                    digest,
                )
            )


def check(exe, game, work, checker="games.civ2.tests.paths"):
    from common import replay

    out = replay.coverage_dir or replay.directory(work, "comparisons-")
    generated = work / "generated"
    compile_probe(exe, generated, out)
    subprocess.run(
        [sys.executable, "-m", checker, game, generated, out],
        cwd=PC.parents[2],
        check=True,
        timeout=180,
    )
    report = out / "probes.tsv"
    with report.open(encoding="ascii") as stream:
        keys = [row["entry"] for row in csv.DictReader(stream, delimiter="\t")]
    if not keys or keys != (generated / "blocks.txt").read_text("ascii").splitlines():
        raise ValueError(f"Incomplete compiled entry report {report}")
    print(f"Compiled NE entries: {len(keys)} in {report}", flush=True)
    return set(keys)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("generated", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--reverse", action="store_true")
    compare_all(**vars(parser.parse_args()))
