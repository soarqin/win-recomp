"""Stage an original LDE3 world into a new, private player directory."""
import argparse
import os
from pathlib import Path
import re
import shutil
import tempfile

from common.windows import checked_file, image_kind
from games.lde3.generate import IMAGE, SHA256

WORLD = "lde3s.le3"
SECTION = b"[hkey_local_machine\\software\\artdink\\lde3]"


def profile_for_world(profile, world):
    sections = re.split(rb"(?m)(^\[[^\r\n]+\])", profile)
    keys = [i + 1 for i, section in enumerate(sections) if section.lower() == SECTION]
    if len(keys) != 1:
        raise ValueError("Expected one local LDE3 profile")
    i = keys[0]
    ids = re.findall(rb'(?mi)^"UserID"="([a-z0-9-]{16})"\r?$', sections[i])
    if len(ids) != 1:
        raise ValueError("Enter your offline ID in the game and exit normally first")
    stat = world.stat()
    if not 0 < stat.st_size <= 0x7fffffff:
        raise ValueError("Invalid world size")
    # CFileStatus and the offline ID, as written by the game at 0x5119C0.
    value = 0
    for byte in ids[0]:
        value = (value * 31 + byte) & 0xffffffff
    value += stat.st_size + 2 * (stat.st_mtime_ns // 1_000_000_000)
    body = re.sub(rb'(?mi)^"Ayumi"=[^\n]*\n?', b'', sections[i])
    sections[i] = body.rstrip() + b'\r\n"Ayumi"=dword:%08x\r\n\r\n' % (value & 0xffffffff)
    return b"".join(sections)


def import_save(game, dest):
    if image_kind(checked_file(game, IMAGE, SHA256)) != "win32":
        raise ValueError("Expected the GBK PE32 edition")
    game, dest = game.resolve(), dest.resolve(strict=True)
    if dest.is_relative_to(game) or game.is_relative_to(dest):
        raise ValueError("Choose a separate player directory")
    cfg = dest / "lde3.cfg"
    saves = dest / "saves"
    if cfg.is_symlink() or not cfg.is_file() or saves.is_symlink() or saves.is_junction() or (
            saves.exists() and any(saves.iterdir())):
        raise ValueError("Expected a local profile and no existing saves")
    source = game / "usr"
    if source.is_junction() or source.is_symlink():
        raise ValueError("Linked save directory")
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        staging = Path(tmp) / "saves"
        staging.mkdir()
        for name in (WORLD, "lde3s.bak", "lde3s.bk2"):
            path = source / name
            if path.is_symlink():
                raise ValueError(f"Linked save file {name}")
            if path.is_file():
                shutil.copy2(path, staging / name)
        new = Path(tmp) / "lde3.cfg"
        new.write_bytes(profile_for_world(cfg.read_bytes(), staging / WORLD))
        if saves.exists():
            saves.rmdir()
        staging.rename(saves)
        os.replace(new, cfg)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--dest", type=Path, required=True)
    args = parser.parse_args()
    import_save(args.game, args.dest)
