"""Static lift of the local-data Taiwanese Swordman release."""
import re
import struct

import pefile

from common.assets import copy_tree
from common.translate32 import generate_pe
from common.windows import checked_file, image_kind

TARGET = "SwordmanPort"
IMAGE = "Sm_win2.exe"
SHA256 = "2ad46144eaca95b92a7d28ad946687df09fb0c3155cf3ccafa8381fba53afbb2"
DIRECTORIES = ("Camp", "Face", "Magic", "Misc", "Movie", "Music", "Rpg", "Shop", "Sprite", "Stage")
PATCHES = (
    (0x412B67, "8b ce e8 62 fe ff ff 84 c0 75 03", "eb 0c"),  # directory ready
    (0x412881, "0f 85 0c 01 00 00", "90 e9 0c 01 00 00"),  # keep local path
)


def local_only(data, offset):
    for va, expected, replacement in PATCHES:
        pos = offset(va)
        if not data.startswith(bytes.fromhex(expected), pos):
            raise ValueError(f"Unexpected media branch at {va:#x}")
        patch = bytes.fromhex(replacement)
        data[pos:pos + len(patch)] = patch


def generate(game, out):
    original = checked_file(game, IMAGE, SHA256)
    if image_kind(original) != "win32":
        raise ValueError("Expected PE32 Swordman")
    data = bytearray(original.read_bytes())
    image = out / IMAGE
    with pefile.PE(data=bytes(data)) as pe:
        base = pe.OPTIONAL_HEADER.ImageBase
        local_only(data, lambda va: pe.get_offset_from_rva(va - base))
    image.write_bytes(data)
    generate_pe(out, image)
    image.unlink()
    with pefile.PE(data=bytes(data)) as pe:
        memory = bytearray(pe.get_memory_mapped_image())
        imports = []
        for dll in pe.DIRECTORY_ENTRY_IMPORT:
            for imp in dll.imports:
                name = imp.name.decode("ascii")
                symbol = re.sub(r"@\d+$", "", name).lstrip("_")
                imports.append(f'IMPORT({symbol}, 0x{imp.address:08x}, "{name}")\n')
                struct.pack_into("<I", memory, imp.address - base, imp.address)
        (out / "src/imports.h").write_text("".join(imports), encoding="ascii")
        (out / "mem_image.bin").write_bytes(memory)


def package_assets(game, out):
    for name in DIRECTORIES:
        path = game / name
        if path.is_symlink() or path.is_junction() or not path.is_dir():
            raise ValueError(f"Expected local directory {path}")
        (out / name).mkdir()
        copy_tree(path, out / name)
