import shutil
from pathlib import Path

from common.translate import generate_ne
from common.windows import checked_file, image_kind

TARGET = "Ekd2Port"
SHA256 = "df3961483b8f117fa5827c73f8f11c0672012a1d0b1e8a0a98e1a8eb4e4fc1ab"
CALLBACKS = {
    4: {0x934A, 0x944C, 0xBBD0, 0xBC7A, 0xBD30, 0xBDE2, 0xBE70, 0xC1EE},
    7: {0x5284, 0x532C, 0x53BA, 0x5402, 0x54D2, 0x54DE, 0x55EA},
}


def generate(game, out):
    image = checked_file(game, "EKD2.EXE", SHA256)
    if image_kind(image) != "win16":
        raise ValueError("Expected Win16 EKD2")
    from gen_image import chain_offsets
    from ne_parse import parse_ne

    ne = parse_ne(str(image))
    dgroup = ne.seg(39)
    # The startup walker and command tables use offset + relocated selector.
    # 1:0600 pops the return address and jumps back indirectly via DS:1C52.
    # 7:1942 is the WH_GETMESSAGE hook passed at 7:1C66.
    seeds = {"1": ["0x00a7"], "7": ["0x1942"]}
    for reloc in dgroup.relocations:
        if reloc.flags & 3 or reloc.src_type != 2 or not ne.seg(reloc.target_seg).is_code:
            continue
        for p in chain_offsets(dgroup, reloc):
            off = int.from_bytes(dgroup.data[p - 2:p], "little")
            if 0x1CA6 <= p < 0x1CF8 or off in CALLBACKS.get(reloc.target_seg, ()):
                seeds.setdefault(str(reloc.target_seg), []).append(hex(off))
    generate_ne(out, [image], Path(__file__).parent / "src", seeds={"EKD2": seeds},
                driver=Path(__file__).with_name("link.py"))


def package_assets(game, out, *, movies=True):
    image = checked_file(game, "EKD2.EXE", SHA256)
    for path in game.iterdir():
        if path.suffix.lower() == ".avi" and not movies:
            continue
        if path == image or path.suffix.lower() in {".e2", ".16p", ".wav", ".hlp", ".avi"}:
            if not path.is_file() or path.is_symlink():
                raise ValueError(f"Invalid resource: {path}")
            shutil.copyfile(path, out / path.name)
