import shutil

import pefile

from common.assets import copy_tree
from common.pe32 import lift
from common.windows import checked_file, image_kind

TARGET = "Sango2Port"
ENTRY = 0x46F6C2
IMAGE = "Sango2.exe"
SHA256 = "8d55b6ba5596e9dc05ebcf72f6569f5ef1477d6e4dc2c8dc599d648c11a3940e"
PAK = "Sango2.PAK"
PAK_SHA256 = "73e3bcfebb1e955ffc3b84a77095f1f1c2a9cdf639b338de79e492f98055b39a"
MOVIES = {
    "Start": "8d5ea1670f4bfa063ad709b8006f3e7b6e6df1d0c84a90a5e76c42dd303b5c65",
    "END": "e42160317b08b7d895a362c756f9666dfdf84dd8354c3296bd698f1e4eef7553",
    "GAMEOVER": "eaf2db02c3fdc218e427e86a353d673bdcef735b1de0e4ef6ca6005940b43704",
}


def noncode(memory, base):
    if (not memory.startswith(bytes.fromhex("81 7d e8 00 00 01 00"), 0x448CD2 - base)
            or not memory.startswith(bytes.fromhex("8b 45 14 a3 74 27 49 00"), 0x458CD8 - base)):
        raise ValueError("Unexpected compare or MOV boundary")
    return (0x458CD9,)


def generate(game, out):
    checked_file(game, PAK, PAK_SHA256)
    for name, sha in MOVIES.items():
        checked_file(game, f"Movie/{name}", sha)
    image = checked_file(game, IMAGE, SHA256)
    if image_kind(image) != "win32":
        raise ValueError("Expected PE32")
    with pefile.PE(str(image)) as pe:
        memory = pe.get_memory_mapped_image()
        base = pe.OPTIONAL_HEADER.ImageBase
        invalid = noncode(memory, base)
        if not memory.startswith(bytes.fromhex("80 d6 47 00 fa c8 47 00 9a c9 47 00 1a cd 47 00 5a cf 47 00"),
                                 0x47EFB0 - base):
            raise ValueError("Unexpected DirectShow method table")
    lift(image, out, noncode=invalid, breakpoints=(0x46DD98,))


def package_assets(game, out):
    shutil.copyfile(checked_file(game, PAK, PAK_SHA256), out / PAK)
    for name in ("Movie", "Music"):
        path = game / name
        if path.is_symlink() or path.is_junction() or not path.is_dir():
            raise ValueError(f"Expected local directory {path}")
        (out / name).mkdir()
        copy_tree(path, out / name)
