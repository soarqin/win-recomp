"""Check a pair of completed Swordman verification logs and their private evidence."""
import csv
import hashlib
import re
import struct
import sys
from collections import Counter
from pathlib import Path

from games.swordman.tests.verify import COMPARE, IMAGE


def require(ok, message):
    if not ok:
        raise ValueError(message)


def runs(path):
    text = path.read_text(encoding="utf-8")
    require("SKIP" not in text and "Traceback" not in text, f"Skipped or failed suite: {path}")
    for va in COMPARE:
        require(re.search(rf"^ok\s+sub_{va:08X}\s+40/40 cases match$", text, re.M),
                f"Missing comparison {va:08X}: {path}")
    result = {}
    for line in re.findall(r"^Replay: (.+)$", text, re.M):
        run = Path(line)
        case = run.name.removeprefix("run-").rsplit("-", 1)[0]
        require(case not in result and run.is_dir(), f"Duplicate or missing {run}")
        result[case] = run
    return text, result


def outputs(run):
    files = [run / "input.txt", *run.glob("*.bmp"), run / "game/SWORDMAN.LOG",
             *(run / "game").glob("GD??.GSF"), *(run / "game").glob("GAMEDATA.GCF")]
    return {f.name: hashlib.sha256(f.read_bytes()).digest() for f in files}


def trace(run):
    text = (run / "replay.log").read_text(encoding="ascii")
    keys = re.findall(r"^\[hit\] (.+)$", text, re.M)
    require(len(keys) == len(set(keys)), f"Duplicate hits: {run}")
    require("[exit] 0 tick " in text and re.search(r"^\[event\] \d+ end ", text, re.M),
            f"Missing replay termination: {run}")
    require(not re.search(r"^\[(?:abort|CRASH|MessageBox|dispatch|watchdog|UNLIFTED)\]", text, re.M),
            f"Application error: {run}")
    return set(keys), re.sub(r"^\[hit\] .+\n", "", text, flags=re.M)


def comparison_report(text):
    matches = re.findall(r"^PE32 comparisons: (\d+) passed \((\d+) aliases\) (.+)$", text, re.M)
    require(len(matches) == 1, "Missing or duplicate PE32 report")
    total, aliases, path = matches[0]
    return int(total), int(aliases), Path(path)


def comparisons(folder, measured, regular, inventory):
    from games.swordman.tests.paths import RETURN, fixtures

    total, aliases, first = comparison_report(measured)
    other, count, second = comparison_report(regular)
    require(first == folder / "probes.tsv" and first.parent != second.parent,
            "Expected independent instrumented and regular comparison reports")
    require((total, aliases) == (other, count) == (len(inventory), 1926),
            "Comparison counts differ")
    require(first.read_bytes() == second.read_bytes(), "Comparison inputs or outcomes differ")
    cases = fixtures(Path(__file__).with_name("fixtures.tsv"))
    require(inventory == [f"{IMAGE} {va:08X}" for va in sorted(cases)], "Unexpected fixture inventory")
    with first.open(encoding="ascii", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    require([f"{r['module']} {r['entry']}" for r in rows] == inventory, "Missing or reordered comparisons")
    owners = {row["entry"] for row in rows if row["entry"] == row["owner"]}
    require(len(owners) == total - aliases, "Wrong number of alias dispatches")
    for index, row in enumerate(rows):
        va = int(row["entry"], 16)
        regs, flags, depth, words = cases[va]
        packed = struct.pack("<12I", index, *regs, flags, depth, len(words))
        packed += b"".join(struct.pack("<II", k, v) for k, v in words.items())
        require(row["owner"] in owners and int(row["instructions"]) > 0 and
                row["exit"] in ("call", "jump", "ret") and
                (int(row["next"], 16) == RETURN) == (row["exit"] == "ret") and
                hashlib.sha256(packed).hexdigest() == row["fixture_sha256"] and
                re.fullmatch("[a-f0-9]{64}", row["result_sha256"]), f"Invalid comparison at {va:08X}")
    for name in ("excluded", "untested"):
        require(not (folder / f"{name}.txt").read_bytes(), f"Unexpected {name} entries")
    require((folder / "compared.txt").read_text(encoding="ascii").splitlines() == inventory,
            "Comparison keys and inventory differ")
    print(f"{total} matching PE32 comparisons, {aliases} aliases, no exclusions or untested entries")
    return {f"{r['module']} {r['entry']}" for r in rows}


def audit(measured, regular):
    text, left = runs(measured)
    plain, right = runs(regular)
    require(left.keys() == right.keys() and left and "Gameplay gaps:" not in plain,
            "Expected the same cases with and without counters")
    folder = Path(re.search(r"^Gameplay gaps: (.+)$", text, re.M)[1]).parent
    inventory = (folder / "blocks.txt").read_text(encoding="ascii").splitlines()
    require(inventory and len(set(inventory)) == len(inventory), "Invalid inventory")
    with (folder / "runs.csv").open(newline="") as f:
        records = {row["run"]: row for row in csv.DictReader(f)}
    require(set(records) == {p.stem for p in folder.glob("*.bin")}, "Run and bitmap lists differ")
    ordinary = set("abilities battle compare-item effects elements endgame equipment field-loss ice "
                   "inventory mission music new prologue recipe refine reload resumebattle savebattle "
                   "switch-member turn unequip".split())
    ordinary.update(f"{prefix}{i}" for prefix in ("camp", "restore") for i in range(5))
    prepared = set("area bonus-ending change-weapon damage damage-reload deadline32 deadline33 "
                   "deadline34 defeat discard equipment-detail finale34 finale35 finale36 fork24 "
                   "give give-cancel give-range ice-camp ice-ending inspect line market mid15 mid24 "
                   "orders-right reinforcements shop6 shop7 shop8 spell spell-turn strike summon victory".split())
    prepared.update("cancel-move cancel-order cancel-spell cancel-attack partner medicine cancel-item "
                    "item-movie treasure first-visit".split())
    prepared.update(f"chapter{i:02d}" for i in range(1, 30))
    require(left.keys() == ordinary | prepared, f"Unexpected case set: {left.keys() ^ (ordinary | prepared)}")
    hits, stages, counts = set(), set(), Counter()
    for case, run in left.items():
        files = outputs(run)
        require(files == outputs(right[case]), f"Changed input, frame, game log or save: {case}")
        keys, log = trace(run)
        require(trace(right[case]) == (set(), log), f"Different replay: {case}")
        frames = set(re.findall(r"^\[frame\] (\w+) ", log, re.M))
        require(frames and {f"{name}.bmp" for name in frames} == {n for n in files if n.endswith(".bmp")},
                f"Missing frame file: {case}")
        counts["frames"] += len(frames)
        stages.update(re.findall(r" read STAGE\\STAGE(\d\d)\\EVENT_\1\.COD ok", log))
        category = "ordinary" if case in ordinary else "prepared"
        stem = ("" if category == "ordinary" else "prepared-") + run.name
        require(records.pop(stem) == {"run": stem, "category": category, "hits": str(len(keys))},
                f"Wrong classification or count: {case}")
        mask = (folder / (stem + ".bin")).read_bytes()
        require(len(mask) == len(inventory) and max(mask) == 1 and
                {k for k, hit in zip(inventory, mask) if hit} == keys, f"Bitmap mismatch: {case}")
        require((folder / (run.name + ".events")).read_bytes() == (run / "input.txt").read_bytes(),
                f"Different replay script: {case}")
        counts[category] += 1
        hits.update(keys)
    require(not records, f"Extra bitmap records: {records}")
    require(stages == {f"{i:02d}" for i in range(36)}, f"Missing stage reads: {stages}")
    references = comparisons(folder, text, plain, inventory)
    require(hits | references == set(inventory), "All tests must reach every eligible entry")
    with (folder / "summary.csv").open(newline="") as f:
        rows = list(csv.reader(f))[1:]
    totals = list(map(str, (len(hits), 0, len(references), len(hits | references), len(inventory))))
    require(rows == [[IMAGE, *totals], ["Total", *totals]], f"Wrong totals: {rows}")
    print(f"{len(left)} matched runs, {counts['ordinary']} ordinary, {counts['prepared']} prepared, "
          f"{counts['frames']} identical frames, {len(stages)} stage programs")
    print(f"Gameplay {len(hits)}/{len(inventory)}, union {len(hits | references)}/{len(inventory)}")


if __name__ == "__main__":
    audit(*(Path(arg) for arg in sys.argv[1:]))
