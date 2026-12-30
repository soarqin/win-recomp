"""Compare two private coverage directories by module and guest address."""
import argparse
from collections import Counter
from pathlib import Path


def inventory(folder):
    keys = (folder / "blocks.txt").read_text(encoding="ascii").splitlines()
    if not keys or len(keys) != len(set(keys)):
        raise ValueError(f"Invalid inventory in {folder}")
    files = [p for p in folder.glob("*.bin") if not p.name.startswith("special-")]
    if not files:
        raise ValueError(f"No gameplay bitmaps in {folder}")
    hits = set()
    for path in files:
        mask = path.read_bytes()
        if len(mask) != len(keys) or max(mask) > 1:
            raise ValueError(f"Invalid coverage bitmap {path}")
        hits.update(key for key, value in zip(keys, mask) if value)
    return set(keys), hits


def compare(before, after):
    old, first = inventory(before)
    new, second = inventory(after)
    shared = old & new
    added = (second - first) & shared
    lost = (first - second) & shared
    print(f"Inventory {len(old)} -> {len(new)}, added {len(new-old)}, removed {len(old-new)}")
    print(f"Shared addresses {len(shared)}, gained {len(added)}, lost {len(lost)}")
    print(f"Hits outside shared addresses, old {len(first-new)}, new {len(second-old)}")
    missing = new - second
    groups = Counter(k.split(":")[0] for k in missing)
    for group, n in groups.most_common(10):
        print(f"{group}   uncovered {n}")
    for name, values in (("added", new-old), ("removed", old-new), ("gained", added), ("lost", lost)):
        (after / f"delta-{name}.txt").write_text("".join(k + "\n" for k in sorted(values)),
                                                encoding="ascii")
    return added, lost


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()
    compare(args.before, args.after)
