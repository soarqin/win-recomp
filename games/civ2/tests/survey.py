"""Account for every local code segment in an audited coverage folder."""
import argparse
from collections import defaultdict
import csv
from pathlib import Path

from common.coverage_delta import inventory

GROUPS = (
    ("SMEDSNET", 1, 2), ("CALLBACK", 1, 2),
    *(("CIV2", a, b) for a, b in (
        (1, 2), (3, 8), (9, 9), (10, 13), (14, 16), (17, 19), (20, 26),
        (27, 32), (33, 38), (39, 43), (44, 52), (53, 61), (62, 68), (69, 73),
        (74, 79), (80, 85))),
)


def statistics(folder):
    keys, played = inventory(folder)
    segments = defaultdict(set)
    for key in keys:
        name, address = key.split()
        segments[name, int(address.split(":")[0])].add(key)
    union = set()
    order = (folder / "blocks.txt").read_text("ascii").splitlines()
    with (folder / "cases.csv").open(encoding="utf8") as f:
        cases = list(csv.DictReader(f))
    seen = set()
    for row in cases:
        prefix = "" if row["category"] == "ordinary" else row["category"] + "-"
        path = folder / (prefix + row["run"] + ".bin")
        bits = path.read_bytes()
        if len(bits) != len(order) or max(bits) != 1 or path in seen:
            raise ValueError(f"Invalid bitmap {path}")
        seen.add(path)
        hits = {k for k, bit in zip(order, bits) if bit}
        if len(hits) != int(row["hits"]):
            raise ValueError(f"Changed bitmap {path}")
        union.update(hits)
    if seen != set(folder.glob("*.bin")) or not played <= union:
        raise ValueError("Run audit incomplete")
    with (folder / "segments.csv").open("w", encoding="utf8", newline="") as f:
        out = csv.writer(f)
        out.writerow(("module", "segment", "eligible", "gameplay", "special_only", "first_gap"))
        for (name, seg), group in sorted(segments.items()):
            out.writerow((name, seg, len(group), len(group & played), len(group & (union-played)),
                          min(group-played, default="")))
    accounted = set()
    print("| Module and local segments | Gameplay | Gaps | First gameplay gap | Special only |")
    print("| --- | ---: | ---: | --- | ---: |")
    for module, start, last in GROUPS:
        group = set()
        for index in range(start, last+1):
            part = segments[module, index]
            if not part or part & accounted:
                raise ValueError(f"Unexpected or overlapping segment {module} {index}")
            group.update(part)
        accounted.update(group)
        label = f"{module} {start}" + (f"–{last}" if start != last else "")
        first = min(group-played, default="none").split()[-1]
        print(f"| {label} | {len(group & played):,} | {len(group-played):,} | "
              f"{first} | {len(group & (union-played))} |")
    if accounted != keys:
        raise ValueError("Unreviewed code segments")
    print("Zero gameplay hits:", sorted(k for k, v in segments.items() if not v & played))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("measurement", type=Path)
    statistics(parser.parse_args().measurement)
