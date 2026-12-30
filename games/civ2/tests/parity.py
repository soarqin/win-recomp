"""Verify a toolchain handoff using two complete instrumented Civ2 logs."""
import argparse
from pathlib import Path
import re

from .compare_runs import compare, runs


def reports(log):
    raw = log.read_bytes()
    lines = raw.decode("utf-16" if raw.startswith(b"\xff\xfe") else "utf-8-sig").splitlines()
    reports = [Path(s.removeprefix("Gameplay gaps: ")).parent
               for s in lines if s.startswith("Gameplay gaps: ")]
    vectors = sorted(int(m[1]) for s in lines if (m := re.match(r"(\d+) \(instruction, vector\)", s)))
    checks = sorted(line for line in lines if line.startswith("Differential check "))
    if (len(reports) != 1 or len(vectors) != 6 or not min(vectors)
            or len(set(checks)) != 6 or lines.count("all agree") != 6):
        raise ValueError(f"Incomplete differential or coverage evidence in {log}")
    return reports[0], vectors, checks


def masks(folder, paths):
    keys = (folder / "blocks.txt").read_text("ascii").splitlines()
    if not keys or len(keys) != len(set(keys)):
        raise ValueError(f"Invalid inventory in {folder}")
    files = {}
    for mask in folder.glob("*.bin"):
        name = mask.stem.removeprefix("special-").removeprefix("prepared-")
        if name in files:
            raise ValueError(f"Ambiguous category for {name}")
        files[name] = mask
    results = []
    for run in paths:
        mask = files.pop(run.name, None)
        if mask is None:
            raise ValueError(f"No unique bitmap for {run}")
        data = mask.read_bytes()
        events = (folder / (run.name + ".events")).read_bytes()
        if not events or events != (run / "input.txt").read_bytes():
            raise ValueError(f"Wrong event file for {run}")
        if len(data) != len(keys) or max(data) != 1:
            raise ValueError(f"Invalid or empty coverage bitmap for {run}")
        results.append((mask.stem.removesuffix(run.name), events, data))
    if files or not results:
        raise ValueError(f"Mismatched run set for {folder}")
    return results


def verify(left, right, first, second):
    for name in ("blocks.txt", "summary.csv", "contributions.csv"):
        if (left / name).read_bytes() != (right / name).read_bytes():
            raise ValueError(f"Changed {name}")
    for a, b, x, y in zip(first, second, masks(left, first), masks(right, second), strict=True):
        for label, old, new in zip(("category", "events", "bitmap"), x, y, strict=True):
            if old != new:
                raise ValueError(f"Changed {label} in {a.name} vs {b.name}")


def check(before, after):
    left, vectors, segments = reports(before)
    right, other, checks = reports(after)
    if (vectors, segments) != (other, checks):
        raise ValueError("Differential sample changed")
    first, second = runs(before), runs(after)
    verify(left, right, first, second)
    print(f"Same ordered inventory, {len(first)} case bitmaps, categories, scripts and "
          f"{sum(vectors)} instruction comparisons.")
    compare(before, after)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    check(args.before, args.after)
