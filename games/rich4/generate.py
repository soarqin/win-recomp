import shutil
import struct
from pathlib import Path

import pefile

from common.translate32 import generate_pe
from common.windows import checked_file, image_kind

TARGET = "Rich4Port"
IMAGE = "rich4.exe"
SHA256 = "5a90aee28ee5f7a5c3ba5cb935c9e55751a529c25fcd91208748a66293569550"
ARCHIVES = ("data", "effect", "help", "jump", "map", "panel", "speaking")
X87 = {0x459BC7: ("fnsave", "dd30"), 0x459BCF: ("frstor", "dd20")}
REPORT = {
    0x475918: (0x438160, 0x4381B8, 0x439CF9),
    0x475930: (0x437CD9, 0x4384FB, 0x438865, 0x43893C, 0x438CCB, 0x438FD5, 0x43903D),
    0x475948: (0x43843A, 0x43862C, 0x438C06, 0x438DB9),
    0x475960: (0x438456, 0x438646, 0x438C22, 0x438DC1),
}


def report_layout(data, pe):
    base = pe.OPTIONAL_HEADER.ImageBase
    relocs = {entry.rva + base for block in pe.DIRECTORY_ENTRY_BASERELOC
              for entry in block.entries if entry.type == 3}
    rows = {}
    for i, (old, sites) in enumerate(REPORT.items()):
        # The original report tables only have rows for 2, 3 and 4 active players.
        new = 0x489C00 + i * 40
        values = pe.get_data(old+16-base, 24)
        if len(values) != 24:
            raise ValueError("Truncated monthly report layout")
        rows[new-base] = bytes(8) + values[:8] + values
        for va in sites:
            off = pe.get_offset_from_rva(va-base)
            if va not in relocs or struct.unpack_from("<I", data, off)[0] != old:
                raise ValueError(f"Wrong report lookup at {va:#x}")
            struct.pack_into("<I", data, off, new)
    return rows


def watcom_state(src, memory):
    chunks = list(src.glob("recomp_0*.c"))
    for va, (op, opcode) in X87.items():
        marker = f"/* 0x{va:08X}: {op} dword ptr [eax] */"
        old = f"/* {op}: FPU state is not a memory image here */ " + marker
        matches = [path for path in chunks if old.encode("ascii") in path.read_bytes()]
        if len(matches) != 1 or not memory.startswith(bytes.fromhex(opcode), va - 0x400000):
            raise ValueError(f"Check Watcom {op} translation at {va:#x}")
        path, = matches
        text = path.read_text(encoding="ascii")
        if text.count(old) != 1:
            raise ValueError(f"Duplicate {op} translation")
        if '#include "watcom.h"' not in text:
            text = text.replace('#include "recomp_types.h"', '#include "recomp_types.h"\n#include "watcom.h"')
        path.write_text(text.replace(old, f"rich4_{op}(eax); " + marker), encoding="ascii", newline="\n")
    shutil.copyfile(Path(__file__).parent / "src/watcom.h", src / "watcom.h")


def generate(game, out):
    original = checked_file(game, IMAGE, SHA256)
    if image_kind(original) != "win32":
        raise ValueError("Expected i386 PE32 Rich4")
    image = out / IMAGE
    data = bytearray(original.read_bytes())
    with pefile.PE(data=bytes(data)) as pe:
        rows = report_layout(data, pe)
    image.write_bytes(data)
    generate_pe(out, image)
    with pefile.PE(str(image)) as pe:
        memory = bytearray(pe.get_memory_mapped_image())
        memory.extend(bytes(pe.OPTIONAL_HEADER.SizeOfImage - len(memory)))
        for section in pe.sections:
            if not section.PointerToRawData:
                start = section.VirtualAddress
                memory[start:start + section.SizeOfRawData] = bytes(section.SizeOfRawData)
        watcom_state(out / "src", memory)
        for start, values in rows.items():
            if any(memory[start:start+len(values)]):
                raise ValueError("Occupied DGROUP padding")
            memory[start:start+len(values)] = values
        imports = []
        for dll in pe.DIRECTORY_ENTRY_IMPORT:
            for imp in dll.imports:
                name = imp.name.decode("ascii")
                imports.append(f'IMPORT({name}, 0x{imp.address:08x}, "{name}")\n')
                struct.pack_into("<I", memory, imp.address - pe.OPTIONAL_HEADER.ImageBase, imp.address)
        (out / "src/imports.h").write_text("".join(imports), encoding="ascii")
        (out / "mem_image.bin").write_bytes(memory)
    image.unlink()


def package_assets(game, out):
    required = {name + ".mkf" for name in ARCHIVES}
    for path in game.iterdir():
        name = path.name.lower()
        if name in required or name == "midi.txt" or path.suffix.lower() in (".avi", ".mid"):
            if path.is_symlink() or path.is_junction() or not path.is_file():
                raise ValueError(f"Expected local file {path}")
            shutil.copyfile(path, out / path.name)
            required.discard(name)
    if required:
        raise ValueError(f"Missing Rich4 archives: {sorted(required)}")
