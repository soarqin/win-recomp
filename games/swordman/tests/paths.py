"""Compare the supported Swordman image against the compiled entries."""
import csv
import struct
from pathlib import Path

import pefile

from common.tests.pe_entries import BASE, LIMIT, LOW, NAMES, RETURN, SP, Reference, compare_entries
from games.swordman.generate import IMAGE, SHA256, checked_file, local_only


def fixtures(path):
    cases = {}
    with path.open(encoding="ascii", newline="") as stream:
        rows = csv.reader(stream, delimiter="\t")
        if next(rows) != ["entries", *NAMES, "dwords"]:
            raise ValueError("Wrong fixture header")
        for addresses, *registers, memory in rows:
            regs = [int(num, 16) for num in registers]
            if len(regs) != 8 or regs[4] != SP:
                raise ValueError(f"Invalid registers on line {rows.line_num}")
            words = {SP: RETURN, SP + 260: RETURN, LOW: 0xffffffff, LOW + 24: LOW}
            if memory != "-":
                for field in memory.split():
                    a, value = (int(n, 16) for n in field.split("="))
                    if not (LOW <= a <= BASE - 4 or 0x45c000 <= a <= LIMIT - 4):
                        raise ValueError(f"Fixture outside data or stack at {a:x}")
                    if any(abs(a - k) < 4 and a != k for k in words):
                        raise ValueError(f"Overlapping fixture words at {a:x}")
                    words[a] = value
            for number in addresses.split():
                va = int(number, 16)
                if va in cases:
                    raise ValueError(f"Duplicate fixture {number}")
                # The CRT float-to-long conversion expects its argument on the x87 stack.
                cases[va] = regs, 0x202, int(va == 0x4512a0), words
    return cases


def verify_image(game, path):
    data = bytearray(checked_file(game, IMAGE, SHA256).read_bytes())
    with pefile.PE(data=bytes(data)) as pe:
        local_only(data, lambda a: pe.get_offset_from_rva(a - BASE))
        slots = {i.address for dll in pe.DIRECTORY_ENTRY_IMPORT for i in dll.imports}
    with pefile.PE(data=bytes(data)) as pe:
        expected = bytearray(pe.get_memory_mapped_image())
    for slot in slots:
        struct.pack_into("<I", expected, slot - BASE, slot)
    image = path.read_bytes()
    if image != expected or len(slots) != 136:
        raise ValueError("Unexpected guest image or IAT")
    return image, slots


def check(game, generated, out):
    image, slots = verify_image(game, generated / "mem_image.bin")
    cases = fixtures(Path(__file__).with_name("fixtures.tsv"))
    ref = Reference(image, 0x45c000, long_loops=(0x40139c, 0x4013c2), stack_jumps=(0x457fa0,))
    return compare_entries(IMAGE, generated, out, cases, ref, slots)
