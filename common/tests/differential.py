"""Invoke the pinned pcrecomp checkers with a host compiler supplied by Zig."""
import os
import platform
import re
import subprocess
import sys
from pathlib import Path

from common.tools import PC, zig


def compare(tool, args, work):
    wrapper = Path(__file__).with_name("zig-cc.cmd" if os.name == "nt" else "zig-cc.sh")
    if os.name != "nt":
        local = work / "zig-cc"
        local.write_bytes(wrapper.read_bytes())
        local.chmod(0o700)
        wrapper = local
    env = dict(os.environ, WINPORT_ZIG=str(zig()), RECOMP_CC=str(wrapper))
    env["WINPORT_DT16_ILP32"] = str(int(tool == "difftest16.py" and sys.platform == "linux"
                                      and platform.machine() == "x86_64"))
    result = subprocess.run([sys.executable, PC / "tools/lift" / tool, *args],
                            cwd=work, env=env, capture_output=True, text=True, timeout=300)
    text = result.stdout + result.stderr
    print(text, end="")
    result.check_returncode()
    return text


def compare_ne(path, segment, work):
    text = compare("difftest16.py", ["--ne", path, "--seg", str(segment), "--vectors", "2"], work)
    if not re.search(r"^[1-9]\d* \(instruction, vector\) pairs", text, re.M) or "all agree" not in text:
        raise AssertionError("No verified NE instructions")
    (work / "difftest16.log").write_text(text, encoding="utf-8")


def compare_pe(path, gen, addresses, work):
    if not addresses:
        raise ValueError("Expected PE function addresses")
    text = compare("difftest.py", ["--pe", path, "--gen", gen, "--cases", "40", "--seed", "1",
                                  *(f"{address:08X}" for address in addresses)], work)
    for va in addresses:
        if not re.search(rf"ok\s+sub_{va:08X}\s+([1-9]\d*)/\1 cases match", text):
            raise AssertionError(f"Missing or incomplete PE comparison for {va:08X}")
