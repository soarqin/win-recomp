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
import unicorn as uc
from unicorn import x86_const as x

from common.tools import PC, zig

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


class Reference:
    def __init__(self, image, data_start, *, long_loops=(), stack_jumps=(), fp_equal=False, fp_top=None,
                 breakpoints=None, nonfinite=(), mmx_entries=()):
        self.data_start = data_start
        self.long_loops = long_loops
        self.stack_jumps = stack_jumps
        self.breakpoints = breakpoints or {}
        self.nonfinite = nonfinite
        self.mmx_entries = mmx_entries
        self.limit = max(LIMIT, (BASE + len(image) + 4095) & ~4095)
        self.memory = bytearray(self.limit)
        self.memory[BASE:BASE + len(image)] = image
        m = self.cpu = uc.Uc(uc.UC_ARCH_X86, uc.UC_MODE_32)
        m.mem_map(LOW, self.limit - LOW)
        m.mem_write(BASE, image)
        helper = self.limit + 0x1000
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
        # Match the lift's initial equal comparison with FLDZ, FLDZ, FCOMPP.
        self.initial_top = 0 if fp_equal else 1
        self.fp_top = fp_top or {}
        if fp_equal:
            init += b"\xd9\xee\xd9\xee\xde\xd9"
        self.contexts = {}
        for top in {self.initial_top, *self.fp_top.values()}:
            if not 0 <= top < 8:
                raise ValueError("Invalid initial x87 TOP")
            # FINCSTP rotates the empty physical stack before the input loads.
            setup = init + b"\xd9\xf7" * top
            address = helper + 128 + 64 * top
            m.mem_write(address, setup + b"\xd9\xe8" * 8)
            for n in range(9):
                m.emu_start(address, address + len(setup) + 2*n)
                self.contexts[top, n] = m.context_save()
        self.pages = set()
        m.hook_add(uc.UC_HOOK_CODE, self.instruction)
        m.hook_add(uc.UC_HOOK_MEM_WRITE, self.write)
        if self.breakpoints:
            m.hook_add(uc.UC_HOOK_INTR, self.interrupt)

    def interrupt(self, cpu, vector, user):
        if (vector != 3 or self.last != self.expected_break or self.end
                or cpu.reg_read(x.UC_X86_REG_EIP) != self.last + 1 or self.memory[self.last] != 0xcc):
            raise AssertionError(f"Unexpected interrupt {vector} at {self.last:x}")
        self.end = "int3"
        cpu.emu_stop()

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
        return ins.mnemonic, mask, defined

    def instruction(self, cpu, addr, size, user):
        if self.end or addr not in self.body:
            self.end = self.end or "jump"
            cpu.emu_stop()
            return
        self.last = addr
        self.count += 1
        if addr == self.expected_break and self.memory[addr:addr+2] == b"\xcd\x06":
            # Stop at the explicit software interrupt, before Unicorn tries
            # to deliver it as an invalid opcode.
            self.end = "int6"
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
            if LOW <= p < self.limit:
                m.mem_write(p, bytes(self.memory[p:p+4096]))
        self.pages.clear()
        regs, flags, depth, words = state
        initial_top = self.fp_top.get(va, self.initial_top)
        m.context_restore(self.contexts[initial_top, depth])
        for reg, value in zip(REGS, regs):
            m.reg_write(reg, value)
        m.reg_write(x.UC_X86_REG_EFLAGS, flags)
        for a, v in words.items():
            m.mem_write(a, struct.pack("<I", v))
            self.write(m, 0, a, 4, v, None)
        self.end, self.last, self.count, self.body = "", va, 0, body
        self.expected_break = self.breakpoints.get(va)
        self.flags = sum(BITS)
        try:
            limit = 25_000_000 if va in self.long_loops else 10_000
            m.emu_start(va, 0, count=limit)
        except uc.UcError as exc:
            return f"fault {self.last:x} {exc.errno}"
        if not self.end or not self.count or self.count >= limit:
            return f"timeout {self.last:x}"
        self.stop = m.reg_read(x.UC_X86_REG_EIP)
        if self.expected_break is not None and self.end not in ("int3", "int6"):
            return "missing breakpoint"
        if self.end == "ret":
            if not LOW <= self.slot <= self.limit - 4:
                return "bad return slot"
            if self.stop != RETURN or self.stop != int.from_bytes(m.mem_read(self.slot, 4), "little"):
                return "bad return"
        elif not self.stop:
            return "null call"
        self.regs = [m.reg_read(r) for r in REGS]
        self.eflags = m.reg_read(x.UC_X86_REG_EFLAGS)
        top = (m.reg_read(x.UC_X86_REG_FPSW) >> 11) & 7
        self.cw = m.reg_read(x.UC_X86_REG_FPCW)
        self.depth = (initial_top - top) & 7
        if not self.depth and m.reg_read(x.UC_X86_REG_FPTAG) == 0:
            self.depth = 8
        if va in self.mmx_entries:
            if depth or self.depth or m.reg_read(x.UC_X86_REG_FPTAG) != 0xffff:
                return "expected an empty x87 stack around the MMX block"
            self.mmx = tuple(m.reg_read(x.UC_X86_REG_FP0 + i)[0] for i in range(8))
        self.st = []
        for i in range(self.depth):
            frac, exp = m.reg_read(x.UC_X86_REG_FP0 + ((top+i) & 7))
            if exp & 0x7fff == 0x7fff:
                # Some CRT result paths load an explicit infinity or quiet NaN.
                # Accept only their exact binary64 representation, never an
                # invalid operation or a stack fault.
                if (va not in self.nonfinite or m.reg_read(x.UC_X86_REG_FPSW) & 0x41 or
                        frac not in (0x8000000000000000, 0xc000000000000000)):
                    return "invalid x87"
                bits = ((exp >> 15) << 63) | 0x7ff0000000000000 | ((frac >> 11) & ((1 << 52) - 1))
                self.st.append(struct.unpack("<d", struct.pack("<Q", bits))[0])
                continue
            self.st.append(math.ldexp(float(-frac if exp & 0x8000 else frac), (exp & 0x7fff) - 16446))
        if any(p < LOW or p >= self.limit or BASE <= p < self.data_start for p in self.pages):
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
        mmx = va in ref.mmx_entries
        request = struct.pack("<12I", index, *regs, flags, depth | (0x100 if mmx else 0), len(words))
        request += b"".join(struct.pack("<II", k, v) for k, v in words.items())
        self.proc.stdin.write(request)
        self.proc.stdin.flush()
        read = self.proc.stdout.read
        packet = read(128)
        if len(packet) != 128:
            raise RuntimeError(f"Probe stopped at {va:08X}")
        entry, actual, returned, target, *values, eflags, fp, cw, count = struct.unpack_from("<16I", packet)
        st = struct.unpack_from("<8d", packet, 64)
        lanes = read(64) if mmx else b""
        pages = {int.from_bytes(read(4), "little"): read(4096) for i in range(count)}
        if len(pages) != count or any(len(data) != 4096 for data in pages.values()):
            raise ValueError(f"Invalid write log at {va:08X}")
        diff = []
        if mmx and lanes != struct.pack("<8Q", *ref.mmx):
            diff.append("MMX register mismatch")
        if entry != va or owner != actual:
            diff.append(f"dispatch {entry:x} via {actual:x}")
        # The CRT stack probe uses PUSH/RET as an indirect jump.
        if ref.end == "int3":
            if returned != 0x80000003 or target != ref.stop or target != ref.last + 1:
                diff.append(f"breakpoint {returned:x} resume {target:x}/{ref.stop:x}")
        elif ref.end == "int6":
            if returned != 0xc0000005 or target != ref.stop or target != ref.last:
                diff.append(f"interrupt 6 {returned:x} at {target:x}/{ref.stop:x}")
        elif returned != (ref.end == "ret" and va not in ref.stack_jumps) or (not returned and target != ref.stop):
            diff.append(f"target {target:x}/{ref.stop:x}")
        for name, a, b in zip(NAMES, values, ref.regs):
            if a != b:
                diff.append(f"{name} {a:x}/{b:x}")
        if (eflags ^ ref.eflags) & ref.flags:
            diff.append(f"flags {(eflags ^ ref.eflags) & ref.flags:x}")
        if cw != ref.cw:
            diff.append(f"control {cw:x}/{ref.cw:x}")
        if fp != ref.depth or any(not math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-25)
                                  and struct.pack("<d", a) != struct.pack("<d", b)
                                  for a, b in zip(st, ref.st)):
            diff.append(f"fp {fp} {st[:fp]}/{ref.st}")
        if ref.end == "call" and (ref.slot - 4 != ref.regs[4] or ref.slot & 3):
            diff.append("invalid call stack")
        result = hashlib.sha256(packet + lanes)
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


def build_probe(src, out, size, data_start):
    exe = out / "probe.exe"
    subprocess.run([zig(), "cc", "-w", "-fno-sanitize=undefined", "-fwrapv", "-fno-strict-aliasing",
                    "-fno-math-errno", "-O0", "-DRECOMP_TRACE", "-DRECOMP_LOCAL_REGS",
                    "-I", src, "-I", PC / "runtime/recomp32", f"-DPROBE_BYTES={size}",
                    f"-DPROBE_DATA={data_start}", Path(__file__).with_name("pe_probe.c"),
                    *sorted(src.glob("recomp_0*.c")), "-o", exe], cwd=out, check=True, timeout=180)
    return exe


def compare_entries(module, generated, out, cases, ref, slots, *, require_all=True, memory=None):
    src = generated / "src"
    memory = memory or generated / "mem_image.bin"
    bodies, aliases = owners(src)
    keys = (generated / "blocks.txt").read_text(encoding="ascii").splitlines()
    if (not cases or not cases.keys() <= bodies.keys() or (require_all and cases.keys() != bodies.keys())
            or keys != [f"{module} {va:08X}" for va in sorted(bodies)]):
        raise ValueError("Fixture, owner and dispatch inventories differ")
    exe = build_probe(src, out, memory.stat().st_size, ref.data_start)
    report = out / "probes.tsv"
    passed = set()
    with Compiled(exe, memory) as runner, report.open("x", newline="", encoding="ascii") as f:
        writer = csv.writer(f, delimiter="\t")
        writer.writerow(("module", "entry", "owner", "fixture_sha256", "instructions", "last", "exit",
                         "next", "result_sha256"))
        for index, va in enumerate(sorted(bodies)):
            if va not in cases:
                continue
            case = cases[va]
            owner = aliases.get(va, va)
            reason = ref.execute(va, bodies[va], case)
            if reason:
                raise AssertionError(f"Reference {va:08X}: {reason}")
            if ref.end not in ("ret", "int3", "int6") and ref.stop not in bodies and ref.stop not in slots:
                raise AssertionError(f"Unknown target {va:08X} -> {ref.stop:08X}")
            digest, result = runner.compare(index, va, owner, case, ref)
            writer.writerow((module, f"{va:08X}", f"{owner:08X}", digest, ref.count,
                             f"{ref.last:08X}", ref.end, f"{ref.stop:08X}", result))
            passed.add(keys[index])
    print(f"PE32 comparisons: {len(passed)} passed ({len(cases.keys() & aliases.keys())} aliases) {report}", flush=True)
    return passed
