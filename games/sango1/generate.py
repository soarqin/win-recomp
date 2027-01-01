import shutil
import struct

import pefile

from common.assets import copy_tree
from common.pe32 import lift
from common.windows import checked_file, image_kind

TARGET = "Sango1Port"
ENTRY = 0x45EC0A
IMAGE = "Sango.exe"
SHA256 = "93e50ab1481e852ef822538c5df6e4ac1ed0d33fa520431d8e14bab705e824ef"
PAK = "Sango.PAK"
PAK_SHA256 = "bdac50c3a6b3331601d0927e703a618d385572262dfe20edb65b59b140f4b644"


MESSAGES = (0x4460A0, 0x4461D5, 0x446242, 0x44629A, 0x4462EE, 0x44633F,
            0x4466E4, 0x446741, 0x44679E, 0x446809, 0x446879, 0x446AC5,
            0x446B0D, 0x446BAB, 0x446EA0)


def inline_data(memory, base):
    result = set()
    for va in MESSAGES:
        start = va - base
        arg = struct.pack("<BIBi", 0x68, va, 0xe8, 0x438050 - (va - 11))
        cleanup = 8 if va == 0x446879 else 4
        prefix = arg + bytes([0x83, 0xc4, cleanup]) + bytes.fromhex("5f5e5a595b58eb")
        if not memory.startswith(prefix, start - 21) or memory.index(0, start) + 1 != start + memory[start - 1]:
            raise ValueError(f"Unexpected inline diagnostic at {va:#x}")
        result.add(va)
        result.update(a for a in (0x44624D, 0x44680C) if va < a < va + memory[start - 1])
    return result


def extra_noncode(memory, base):
    # A false JBE in a diagnostic targets the last byte of PUSH imm32.
    # A second format string is physically between JMP and its target.
    sites = {
        0x446BB4: "76 61",
        0x446C13: "68 28 6c 44 00 e8 33 14 ff ff",
        0x44841E: "68 35 84 44 00 68 9b 5e 48 00 e8 51 58 01 00 83 c4 0c 5a 59 58 eb 03 25 64 00 68",
    }
    if any(not memory.startswith(bytes.fromhex(pattern), va - base) for va, pattern in sites.items()):
        raise ValueError("Unexpected diagnostic operand or format string")
    return {0x446C17, 0x448435}


def generate(game, out):
    checked_file(game, PAK, PAK_SHA256)
    image = checked_file(game, IMAGE, SHA256)
    if image_kind(image) != "win32":
        raise ValueError("Expected PE32")
    with pefile.PE(str(image)) as pe:
        memory = pe.get_memory_mapped_image()
        base = pe.OPTIONAL_HEADER.ImageBase
        noncode = inline_data(memory, base) | extra_noncode(memory, base)
    lift(image, out, noncode=noncode,
         breakpoints=(0x4460B3, 0x446146, 0x4461F7, 0x446261, 0x4462AD, 0x446301, 0x446352,
                      0x4466F7, 0x446754, 0x4467B1, 0x44681C, 0x44688E, 0x446B2E, 0x446BC1,
                      0x446E1F, 0x446EB9, 0x446F64))


def package_assets(game, out):
    shutil.copyfile(checked_file(game, PAK, PAK_SHA256), out / PAK)
    for name in ("MOVIE", "music"):
        path = game / name
        if path.is_symlink() or path.is_junction() or not path.is_dir():
            raise ValueError(f"Expected local directory {path}")
        (out / name).mkdir()
        copy_tree(path, out / name)
