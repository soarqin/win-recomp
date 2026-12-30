"""Asset-free test of the PE pipeline and the pinned CPU and replay models."""
import subprocess
import sys
import unittest

import build
from common.tests.differential import compare, compare_pe
from common.tests.pe_fixture import fixture
from common.tools import EXE, HOST, PC, ROOT, WORK, zig
from common.translate32 import generate_pe


def check():
    build.prepare()
    tests = ROOT / "common/tests"
    suite = unittest.defaultTestLoader.discover(str(tests))
    # Per-port test_*.py modules must be game-free, including on Unix CI.
    for test in sorted((ROOT / "games").glob("*/tests/test_*.py")):
        module = ".".join(test.relative_to(ROOT).with_suffix("").parts)
        suite.addTests(unittest.defaultTestLoader.loadTestsFromName(module))
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise SystemExit(1)
    dest = WORK / "selftest" / HOST
    dest.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, PC / "tools/ne/test_ne_codemap.py"], check=True)
    if EXE == ".exe":
        host_test = dest / "win16_host_test.exe"
        subprocess.run([zig(), "cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                        PC / "tools/ne/win16_host_test.c", "-luser32", "-o", host_test], check=True)
        subprocess.run([host_test], check=True, timeout=30)
    image = dest / "arithmetic.exe"
    fixture(image)
    entries = generate_pe(dest, image)
    target = build.native_target()
    arch, system = target.split("-", 1)
    out = dest / "build"
    build.configure(tests, out, f"-DPC={PC.as_posix()}", f"-DGENERATED={dest.as_posix()}",
                    f"-DCMAKE_TOOLCHAIN_FILE={ROOT.as_posix()}/cmake/zig.cmake",
                    f"-DCMAKE_SYSTEM_NAME={build.SYSTEMS[system]}",
                    f"-DCMAKE_SYSTEM_PROCESSOR={arch}", f"-DWIN_ZIG={zig().as_posix()}",
                    f"-DWIN_TARGET={target}", "-DWIN_COVERAGE=ON", "-DCMAKE_BUILD_TYPE=Release")
    subprocess.run([build.CMAKE, "--build", out], check=True)
    result = subprocess.run([out / ("pe_test" + EXE)], cwd=dest, check=True, timeout=30,
                            stderr=subprocess.PIPE, text=True)
    if result.stderr.strip() != "[hit] arithmetic.exe 00401000":
        raise AssertionError(f"Missing PE32 entry trace: {result.stderr}")
    compare_pe(image, dest / "src", entries, dest)
    compare("difftest.py", ["--self-check"], dest)
    compare("difftest.py", [], dest)
    print("Toolchain tests passed.")
