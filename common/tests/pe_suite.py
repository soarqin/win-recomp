"""Private application replays and frozen inputs for PE32 entry comparisons."""
import csv
import hashlib
import os
import re
import shutil
import struct
import threading
from pathlib import Path

import pefile

from common import replay
from common.tests.pe_entries import BASE, LIMIT, LOW, NAMES, RETURN, SP, Reference, compare_entries
from common.tests import pe_traps
from common.windows import checked_file, image_kind


_output = threading.Lock()


def report(message):
    with _output:
        print(message, flush=True)


def link_or_copy(source, dest):
    try:
        os.link(source, dest)
    except OSError:
        shutil.copyfile(source, dest)


def script(actions):
    lines = []
    for tick, event, *args in actions:
        if isinstance(event, int):
            x, y = event, args[0]
            button = 3 if args[1:] else 1
            lines.extend((f"{tick} mouse 0 {x} {y}", f"{tick+3} mouse {button} {x} {y}",
                          f"{tick+7} mouse {button+1} {x} {y}"))
        else:
            lines.append(f"{tick} {event}")
    return "\n".join(lines)


class Suite:
    def __init__(self, port, exe, game, work):
        self.port, self.exe, self.work = port, exe, work
        self.snapshot = replay.directory(work, "snapshot-")
        port.package_assets(game, self.snapshot)

    def run(self, name, actions, frames, expected=(), save=None, *, no_audio=True, special=False, prepared=False, decoder=None, timeout=75):
        run = replay.directory(self.work, f"run-{name}-")
        data = run / "game"
        shutil.copytree(self.snapshot, data, copy_function=link_or_copy)
        if save:
            (data / "SAVES").mkdir()
            shutil.copyfile(save, data / "SAVES" / save.name)
        report(f"Replay: {run}")
        text = replay.replay(self.exe, run, script(actions), no_audio=no_audio, special=special,
                             prepared=prepared, decoder=decoder, timeout=timeout, announce=False)
        if not re.search(r"^\[exit\] 0 tick \d+", text, re.M) or "unresolved VA" in text:
            raise AssertionError(f"Guest did not exit cleanly in {run}")
        for line in (f"read {self.port.PAK.upper()} ok", "[screen] 640x480x16", *expected):
            if line not in text:
                raise AssertionError(f"Missing {line} in {run}")
        if replay.coverage_dir and f"[hit] {self.port.IMAGE} {self.port.ENTRY:08X}" not in text:
            raise AssertionError(f"Missing CRT entry in {run}")
        actual = dict(re.findall(r"^\[frame\] (\w+) ([A-F0-9]{8})", text, re.M))
        report(f"{name} {actual}")
        if not frames or actual != frames:
            raise AssertionError(f"Expected {frames} in {run}")
        for key in frames:
            bmp = (run / f"{key}.bmp").read_bytes()
            if len(bmp) != 1228854 or len(set(bmp[54:])) < 16:
                raise AssertionError(f"Invalid checkpoint {key} in {run}")
        return data


def check_save(path, size, digest):
    data = path.read_bytes()
    if len(data) != size or not data.startswith(b"SSAV") or hashlib.sha256(data).hexdigest() != digest:
        raise AssertionError(f"Unexpected save {path}: {len(data)} bytes, {hashlib.sha256(data).hexdigest()}")
    report(f"Save {path} {size} {digest}")
    return path


def fixtures(path, data_start):
    cases = {}
    with path.open(encoding="ascii", newline="") as stream:
        rows = csv.reader(stream, delimiter="\t")
        if next(rows) != ["entries", *NAMES, "eflags", "depth", "dwords"]:
            raise ValueError("Wrong fixture header")
        for addresses, *registers, flags, depth, memory in rows:
            regs = [int(num, 16) for num in registers]
            if len(regs) != 8 or regs[4] != SP or not 0 <= int(depth) <= 7:
                raise ValueError(f"Invalid registers on line {rows.line_num}")
            words = {SP: RETURN, SP + 260: RETURN, LOW: 0xffffffff, LOW + 24: LOW}
            for field in memory.split() if memory != "-" else ():
                a, value = (int(n, 16) for n in field.split("="))
                if not (LOW <= a <= BASE - 4 or data_start <= a <= LIMIT - 4):
                    raise ValueError(f"Fixture outside data or stack at {a:x}")
                if any(abs(a - k) < 4 and a != k for k in words):
                    raise ValueError(f"Overlapping fixture words at {a:x}")
                words[a] = value
            for number in addresses.split():
                va = int(number, 16)
                if va in cases:
                    raise ValueError(f"Duplicate fixture {number}")
                cases[va] = regs, int(flags, 16), int(depth), words
    return cases


def compare(port, game, work, *, count, stack_jumps, long_loops, traps, fp_top=None):
    generated = work / "generated"
    path = checked_file(game, port.IMAGE, port.SHA256)
    if image_kind(path) != "win32":
        raise ValueError("Expected PE32")
    with pefile.PE(str(path)) as pe:
        data_start = BASE + next(s.VirtualAddress for s in pe.sections if s.Name.rstrip(b"\0") == b".data")
        slots = {i.address for dll in pe.DIRECTORY_ENTRY_IMPORT for i in dll.imports}
        expected = bytearray(pe.get_memory_mapped_image().ljust(pe.OPTIONAL_HEADER.SizeOfImage, b"\0"))
    for slot in slots:
        struct.pack_into("<I", expected, slot - BASE, slot)
    image = (generated / "mem_image.bin").read_bytes()
    if image != expected:
        raise AssertionError("Guest image or IAT mismatch")
    cases = fixtures(Path(port.__file__).with_name("tests") / "fixtures.tsv", data_start)
    if len(cases) != count:
        raise AssertionError(f"Expected {count} frozen cases, got {len(cases)}")
    breaks = {va: site for va, (site, op) in traps.items() if op == b"\xcc"}
    ref = Reference(image, data_start, long_loops=long_loops, stack_jumps=stack_jumps, fp_equal=True,
                    fp_top=fp_top, breakpoints=breaks)
    out = replay.coverage_dir or replay.directory(work, "comparisons-")
    if traps.keys() & cases.keys() != breaks.keys():
        raise AssertionError("Unexpected interrupt fixture inventory")
    pe_traps.inspect(generated, out, port.IMAGE, traps)
    return compare_entries(port.IMAGE, generated, out, cases, ref, slots, require_all=False)
