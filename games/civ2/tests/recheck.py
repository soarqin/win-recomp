"""Replay one retained campaign case in isolation against a verification build."""
import argparse
import re
import struct
from pathlib import Path

import build
from common import replay
from common.windows import checked_file
from games.civ2.generate import MODULES, TARGET
from .compare_runs import artifacts
from .smoke import run_case


def recheck(game, measurement, name):
    work = build.WORK / "civ2"
    if not re.fullmatch("coverage-[a-z0-9_]+", measurement) or not re.fullmatch("run-[a-z0-9_]+", name):
        raise ValueError("Use the coverage and run IDs from the retained report")
    inventory = work / measurement
    source = work / name
    for path in (inventory, source):
        if path.resolve().parent != work.resolve() or path.is_junction() or path.is_symlink():
            raise ValueError(f"Unexpected local directory {path}")
    for file, digest in MODULES.items():
        checked_file(game, file, digest)
    masks = [inventory / f"{prefix}{name}.bin" for prefix in ("", "prepared-", "special-")]
    mask, = [p for p in masks if p.is_file()]
    events = (inventory/(name + ".events")).read_bytes()
    if events != (source/"input.txt").read_bytes() or b" open round.sav" not in events:
        raise ValueError("Select a retained case that loads round.sav through the menu")
    special = mask.name.startswith("special-")
    if special != (b" ship-preview" in events):
        raise ValueError("Direct entry does not match its recorded category")
    exe = build.build_directory("civ2", build.native_target(), False)/"bin"/(TARGET + ".exe")
    if b"[special] enter CIV2 " not in exe.read_bytes():
        raise ValueError("Run a Windows --verify build before testing an individual case")
    # This is an independent cross-check. Its hits must never be merged back
    # into the old survey or treated as a complete new measurement.
    screens = {}
    for picture in source.glob("*.bmp"):
        w, h = struct.unpack_from("<ii", picture.read_bytes(), 18)
        screens[picture.stem] = (w, -h)
    if not screens:
        raise ValueError("Missing original replay screenshots")
    if replay.coverage_dir is not None:
        raise ValueError("Cannot run a single case during a survey")
    folder, log = run_case(exe, game, work, events.decode("ascii").replace("\r\n", "\n"), screens,
                           saved=source/"game/round.sav", special=special, timeout=180)
    if ("[dialog] open round.sav" not in log or
            (special and "[special] return CIV2 057:005A ax=0001" not in log)):
        raise AssertionError(f"Incomplete case in {folder}")
    expected, actual = artifacts(source), artifacts(folder)
    differing = [k for k in expected.keys() | actual.keys() if expected.get(k) != actual.get(k)]
    if differing:
        raise AssertionError(f"{folder} differs from {source} in {sorted(differing)}")
    print(f"Matched {len(screens)} frames, script and saved state against {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", required=True, type=Path)
    parser.add_argument("measurement")
    parser.add_argument("run")
    opts = parser.parse_args()
    recheck(opts.game, opts.measurement, opts.run)
