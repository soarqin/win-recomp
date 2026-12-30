"""Validate local Windows images before using any revision-specific offsets."""
import hashlib
import struct
from pathlib import Path


def checked_file(game, name, digest):
    """Resolve Windows names on case-sensitive hosts, refusing ambiguous matches."""
    root = path = game.resolve()
    for part in Path(name).parts:
        matches = [p for p in path.iterdir() if p.name.casefold() == part.casefold()]
        if len(matches) != 1 or not matches[0].resolve().is_relative_to(root):
            raise ValueError(f"Expected one local file at {game / name}")
        path = matches[0]
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != digest.lower():
        raise ValueError(f"Unsupported revision of {path.name} (SHA-256 {actual})")
    return path


def image_kind(path):
    with path.open("rb") as stream:
        dos = stream.read(64)
        if len(dos) == 64 and dos[:2] == b"MZ":
            stream.seek(struct.unpack_from("<I", dos, 60)[0])
            header = stream.read(64)
            if len(header) == 64 and header[:2] == b"NE" and header[54] == 2:
                return "win16"
            if len(header) == 64 and header[:4] == b"PE\0\0":
                machine, size, magic = struct.unpack_from("<H14xH2xH", header, 4)
                if machine == 0x14C and size >= 96 and magic == 0x10B:
                    return "win32"
    raise ValueError(f"{path.name}: expected Windows NE or i386 PE32 (PE32+ unsupported)")
