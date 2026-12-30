"""Project-local host tools. No writes to the original installation or PATH."""
import hashlib
import os
import platform
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work"
PC = WORK / "deps/pcrecomp"
HOST = f"{sys.platform}-{platform.machine().lower()}".replace("win32-", "win-")
EXE = ".exe" if os.name == "nt" else ""


def zig():
    import ziglang
    return Path(ziglang.__file__).with_name("zig" + EXE)


def fetch(path, url, digest):
    if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Checksum mismatch for {url}")
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        temp = Path(folder) / path.name
        temp.write_bytes(data)
        temp.replace(path)
    return path


def msexpand():
    name = "libmspack-0.11alpha"
    output = WORK / "tools" / HOST / ("msexpand-" + name + EXE)
    if not output.is_file():
        output.parent.mkdir(parents=True, exist_ok=True)
        tar = fetch(WORK / "deps" / (name + ".tar.gz"),
                    f"https://www.cabextract.org.uk/libmspack/{name}.tar.gz",
                    "70dd1fb2f0aecc36791b71a1e1840e62173079eadaa081192d1c323a0eeea21b")
        with tempfile.TemporaryDirectory(dir=WORK) as folder:
            with tarfile.open(tar) as source:
                source.extractall(folder, filter="data")
            base = Path(folder) / name
            lib = base / "mspack"
            built = Path(folder) / output.name
            subprocess.run([zig(), "cc", "-O1", "-I", lib, "-I", base / "test",
                            base / "examples/msexpand.c",
                            *(lib / (s + ".c") for s in ("system", "kwajd", "szddd", "mszipd", "lzssd")),
                            "-o", built], check=True)
            built.replace(output)
    return output
