"""Compare two complete private Civ2 verification logs from the same revision."""
import argparse
import hashlib
import re
from pathlib import Path


def runs(path):
    data = path.read_bytes()
    text = data.decode("utf-16" if data.startswith(b"\xff\xfe") else "utf-8-sig")
    paths = [Path(line[8:].strip()) for line in text.splitlines() if line.startswith("Replay: ")]
    if not paths or "Original AVI" not in text and "Opening AVI skipped" not in text:
        raise ValueError(f"Incomplete verification log {path}")
    for folder in paths:
        trace = (folder / "replay.log").read_bytes()
        if not re.search(rb"^\[event\] \d+ end ", trace, re.M):
            raise ValueError(f"Missing end in {folder}")
    return paths


def artifacts(folder):
    paths = [folder / "input.txt", *folder.glob("*.bmp"), *folder.glob("event-input.txt")]
    paths += [p for p in (folder / "game").iterdir()
              if (p.suffix.lower() == ".sav" and p.name.lower() != "tutorial.sav")
              or p.name.lower() == "hallfame.dat"]
    subdir = folder / "game/SCENARIO"
    if subdir.is_dir():
        paths.extend(p for p in subdir.rglob("*") if p.suffix.lower() == ".sav")
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).digest() for p in paths}


def compare(left, right):
    frames = state = identical = 0
    failures = []
    for a, b in zip(runs(left), runs(right), strict=True):
        x, y = artifacts(a), artifacts(b)
        for key in sorted(x.keys() | y.keys()):
            if key.endswith(".bmp"):
                frames += 1
            elif key.startswith("game/"):
                state += 1
            if x.get(key) != y.get(key):
                failures.append(f"{a.name} vs {b.name} {key}")
            elif key.endswith(".bmp"):
                identical += 1
    print(f"Identical frames {identical}/{frames}. Checked {state} save/score files and all input scripts.")
    if failures:
        raise SystemExit("Different or missing files\n" + "\n".join(failures))
    if not frames or not state:
        raise SystemExit("No frame or save evidence")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instrumented", type=Path)
    parser.add_argument("regular", type=Path)
    args = parser.parse_args()
    compare(args.instrumented, args.regular)
