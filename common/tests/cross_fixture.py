"""Cross-build the game-free PE32 test with the same host adapters as --self-test."""
import argparse
import os
import subprocess
import sys

import build
from common.tools import HOST, PC, ROOT, WORK, zig


def compile_fixture(target):
    source = WORK / "selftest" / HOST
    if not (source / "src/table.c").is_file() or not PC.is_dir():
        sys.exit("Run the project launcher with --self-test first.")
    arch, system = target.split("-", 1)
    out = source / target
    os.environ["ZIG_GLOBAL_CACHE_DIR"] = str(WORK / "zig-cache" / HOST)
    os.environ["ZIG_LOCAL_CACHE_DIR"] = str(out / "zig-cache")
    build.configure(
        ROOT / "common/tests", out, f"-DPC={PC.as_posix()}", f"-DGENERATED={source.as_posix()}",
        f"-DCMAKE_TOOLCHAIN_FILE={ROOT.as_posix()}/cmake/zig.cmake",
        f"-DCMAKE_SYSTEM_NAME={build.SYSTEMS[system]}", f"-DCMAKE_SYSTEM_PROCESSOR={arch}",
        f"-DWIN_ZIG={zig().as_posix()}", f"-DWIN_TARGET={target}", "-DWIN_COVERAGE=ON",
        "-DCMAKE_BUILD_TYPE=Release",
    )
    subprocess.run([build.CMAKE, "--build", out], check=True)
    binary = out / ("pe_test.exe" if system == "windows-gnu" else "pe_test")
    if not binary.is_file():
        raise FileNotFoundError(binary)
    print(f"Built {binary}")
    if target == build.native_target():
        subprocess.run([binary], check=True, timeout=30)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="+", choices=build.TARGETS)
    for name in parser.parse_args().target:
        compile_fixture(name)
