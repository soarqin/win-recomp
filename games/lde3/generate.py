"""Private hard-disk build of the GBK 1.0.5 release."""
import pefile

from common.assets import copy_tree
from common.translate32 import generate_pe
from common.windows import checked_file, image_kind

TARGET = "LDE3Port"
IMAGE = "lde3.exe"
SHA256 = "bb6a9271d13432b5eaafc7492f3e87f7947b68c467b3c46b78fb28ad296a3b7b"
FINALIZERS = (0x4039D0, 0x403BD0, 0x403DD0, 0x403FD0, 0x4041D0, 0x524420)
WEB_COMMAND = 0x507170
# Scope-table resumes become aliases of their parent frames. The following
# array cleanup functions are named by the C++ unwind maps.
HANDLERS = (
    0x583EC8, 0x5855C2, 0x585C8D, 0x5868D0, 0x588D3C, 0x588EA9, 0x5890FB, 0x589162,
    0x589396, 0x5893EC, 0x58CC82, 0x58CD36, 0x58D12D, 0x58D19C, 0x58E75B,
)
CLEANUPS = (
    0x5AFDCE, 0x5AFDE4, 0x5AFDFA, 0x5AFE10, 0x5B1240, 0x5B4170, 0x5B4186, 0x5B419C,
    0x5B7AF0, 0x5B9338, 0x5B9378, 0x5B9620, 0x5B9636, 0x5B9660, 0x5B9676, 0x5B96BB,
    0x5B9940, 0x5B9CEF, 0x5B9D31, 0x5B9DDE, 0x5B9EE0, 0x5C10C8, 0x5C2690, 0x5C26F0,
    0x5C2711, 0x5C2727, 0x5C27AB, 0x5C27C1, 0x5C2B30, 0x5C2BD0,
)
NONCODE = (0x440742, 0x498D00, 0x498D03, 0x498D04, 0x5289D2, 0x58FFFF)
PATCHES = (
    (0x5533DE, "50 51 8b ce", 0x5533F6, "b8 01 00 00 00 74 07"),
    (0x5533FB, "74 07 8a 54 24 07 88 56 18", 0x553404, "5e 83 c4 08 c3"),
    (0x553D63, "8b 4e 20 e8 d5 f8 ff ff 85 c0 eb 78", 0x553DE7, "b8 01 00 00 00 5e c3"),
    (0x506A63, "0f 85 8a 01 00 00", 0x506BF3, "8b 4c 24 10 5f b8 01 00 00 00 5e"),
)


def local_only(data, offset):
    for va, expected, target, end in PATCHES:
        pos = offset(va)
        if not data.startswith(bytes.fromhex(expected), pos) or not data.startswith(
                bytes.fromhex(end), offset(target)):
            raise ValueError(f"Unexpected media control flow at {va:#x}")
        data[pos:pos + 5] = b"\xe9" + (target - va - 5).to_bytes(4, "little")


def generate(game, out):
    original = checked_file(game, IMAGE, SHA256)
    if image_kind(original) != "win32":
        raise ValueError("Expected PE32 LDE3")
    data = bytearray(original.read_bytes())
    with pefile.PE(data=bytes(data)) as pe:
        local_only(data, lambda va: pe.get_offset_from_rva(va - pe.OPTIONAL_HEADER.ImageBase))
    image = out / IMAGE
    image.write_bytes(data)
    seeds = FINALIZERS + (WEB_COMMAND,) + HANDLERS + CLEANUPS
    if not set(seeds) <= set(generate_pe(out, image, seeds=seeds, noncode=NONCODE)):
        raise ValueError("Missing LDE3 callback")
    image.rename(out / "mem_image.bin")


def package_assets(game, out):
    for name in ("res", "scenario", "hlp", "web/Ending/Model"):
        path = game / name
        if name.startswith("web/") and not path.exists():
            continue
        if (not path.is_dir() or not path.resolve().is_relative_to(game.resolve())
                or path.is_symlink() or path.is_junction()):
            raise ValueError(f"Expected local directory {path}")
        (out / name).mkdir(parents=True)
        copy_tree(path, out / name)
    graphics = out / "web/Ending/Model/gr"
    if graphics.is_dir():
        output = out / "web/Ending/Output/gr"
        output.mkdir(parents=True)
        copy_tree(graphics, output)
