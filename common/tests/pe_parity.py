"""Audit one measured and one regular PE32 verification on the same host."""
import csv
import hashlib
import re
import sys
from pathlib import Path


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def read_log(path):
    text = path.read_text(encoding="utf-8")
    require("Traceback" not in text and "SKIP" not in text, f"Incomplete verification in {path}")
    names = {}
    for run in re.findall(r"^Replay: (.+)$", text, re.M):
        folder = Path(run)
        name = folder.name.removeprefix("run-")[:-9]
        require(folder.is_dir() and name and name not in names, f"Missing or repeated case {folder}")
        names[name] = folder
    matches = re.findall(r"^PE32 comparisons: (\d+) passed \(\d+ aliases\) (.+)$", text, re.M)
    require(names and len(matches) == 1, f"Missing replays or comparisons in {path}")
    count, probe = matches[0]
    return names, int(count), Path(probe)


def outputs(run):
    files = [run / "input.txt", *run.glob("*.bmp")]
    for f in (run / "game").rglob("*"):
        if f.is_file() and f.suffix.lower() in (".sav", ".dat"):
            files.append(f)
    return {p.relative_to(run): hashlib.sha256(p.read_bytes()).digest() for p in files}


def trace(run):
    lines = (run / "replay.log").read_bytes().splitlines()
    hits = [line[6:].decode("ascii") for line in lines if line.startswith(b"[hit] ")]
    require(len(hits) == len(set(hits)), f"Duplicate hit in {run}")
    require(any(re.fullmatch(rb"\[exit\] 0 tick \d+", x) for x in lines), f"Missing clean exit in {run}")
    return [x for x in lines if not x.startswith(b"[hit] ")], set(hits)


def category(case, log):
    if any(line.startswith(b"[special] enter ") for line in log):
        return "special"
    if case.startswith("prepared-"):
        if not any(re.fullmatch(rb"\[file\] \d+ read SAVES\\SANGO01\.SAV ok", line) for line in log):
            raise AssertionError(f"No successful prepared load for {case}")
        return "prepared"
    return "ordinary"


def audit(measured, regular):
    runs, count, a = read_log(measured)
    other, n, b = read_log(regular)
    root = a.parent
    require(root.name.startswith("coverage-") and a != b and n == count > 0, "Check log order and probe counts")
    require(a.read_bytes() == b.read_bytes(), "Different comparison reports")
    require(runs.keys() == other.keys(), "Different replay sets")
    inventory = (root / "blocks.txt").read_text(encoding="ascii").splitlines()
    with a.open(encoding="ascii", newline="") as f:
        keys = [r["module"] + " " + r["entry"] for r in csv.DictReader(f, delimiter="\t")]
    require(len(keys) == len(set(keys)) == count and keys == sorted(keys), "Invalid comparison inventory")
    require(keys == (root / "compared.txt").read_text(encoding="ascii").splitlines(), "Different comparison set")
    require((root / "traps.tsv").read_bytes() == (b.parent / "traps.tsv").read_bytes(), "Trap path drift")
    groups = {kind: set() for kind in ("ordinary", "prepared", "special")}
    records = []
    frames = saves = 0
    for case, run in runs.items():
        match = other[case]
        log, hits = trace(run)
        second, extra = trace(match)
        require(not extra and log == second and hits, f"Different replay trace for {case}")
        data = outputs(run)
        require(data == outputs(match), f"Different files for {case}")
        frames += sum(p.suffix == ".bmp" for p in data)
        saves += sum(p.suffix.lower() == ".sav" for p in data)
        kind = category(case, log)
        prefix = "" if kind == "ordinary" else kind + "-"
        stem = prefix + run.name
        records.append((stem, kind, str(len(hits))))
        require((root / (stem + ".bin")).read_bytes() == bytes(k in hits for k in inventory),
                f"Wrong hit map for {case}")
        require((root / (run.name + ".events")).read_bytes() == (run / "input.txt").read_bytes(),
                f"Wrong event file for {case}")
        groups[kind].update(hits)
    with (root / "runs.csv").open(encoding="ascii", newline="") as f:
        require(list(csv.reader(f))[1:] == [list(row) for row in sorted(records)], "Wrong run classification")
    play = groups["ordinary"] | groups["prepared"]
    special = groups["special"]
    for name, additional in (("prepared", groups["prepared"] - groups["ordinary"]), ("special", special - play)):
        require((root / (name + "-only.txt")).read_text(encoding="ascii").splitlines() == sorted(additional),
                f"Wrong {name} contribution")
    require(saves and frames >= len(runs), "Expected frames and saves")
    union = play.union(keys, special)
    missing = (root / "untested.txt").read_text(encoding="ascii").splitlines()
    require(len(set(inventory)) == len(inventory) and union <= set(inventory), "Unknown or duplicate keys")
    require(sorted(set(inventory) - union) == missing, "Incorrect coverage complement")
    require(not missing and set(inventory) == union, "Incomplete PE32 coverage")
    with (root / "summary.csv").open(encoding="ascii", newline="") as f:
        total = list(csv.reader(f))[-1]
    require(total == ["Total", str(len(play)), str(len(special)), str(count), str(len(union)), str(len(inventory))],
            "Summary differs from observed union")
    print(f"{len(runs)} cases, {frames} frames, {saves} save files and {count} compiled comparisons match")
    print(f"Gameplay {len(play)}, union {len(union)}/{len(inventory)}, untested {len(missing)}")


if __name__ == "__main__":
    audit(*(Path(p) for p in sys.argv[1:]))
