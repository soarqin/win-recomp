"""Stage only private builds and the files a port explicitly selects."""
import shutil
import tempfile
from pathlib import Path


def stage_binary(exe, dest):
    files = [exe, exe.parent / "NOTICES.txt"]
    image = exe.parent / "mem_image.bin"
    if image.exists():
        files.append(image)
    for src in files:
        dst = dest / src.name
        if dst.is_symlink() or (dst.exists() and dst.read_bytes() != src.read_bytes()):
            raise FileExistsError(f"Refusing to overwrite {dst}. Move it aside first.")
    for src in files:
        dst = dest / src.name
        if not dst.exists():
            shutil.copyfile(src, dst)


def package(port, game, work):
    path = Path(tempfile.mkdtemp(prefix="assets-", dir=work))
    port.package_assets(game, path)
    print(f"Private assets: {path}")


def copy_tree(source, dest, skip=()):
    for path in source.iterdir():
        if path.name.lower() in skip:
            continue
        if path.is_junction() or path.is_symlink():
            raise ValueError(f"Linked game resource: {path}")
        target = dest / path.name
        if path.is_dir():
            target.mkdir()
            copy_tree(path, target)
        elif path.is_file():
            shutil.copyfile(path, target)
