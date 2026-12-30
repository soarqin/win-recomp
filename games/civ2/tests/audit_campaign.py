"""Audit the private campaign log and rank cases by additional entry hits."""
import argparse
import csv
from collections import Counter
from pathlib import Path
import re

from common.coverage_delta import inventory


def describe(folder):
    script = (folder/"input.txt").read_text("ascii")
    for marker, title in (
        ("newmap.bmp", "New world"), ("open tutorial.sav", "Tutorial save"),
        ("cityview.bmp", "City production and research"), ("revolution.bmp", "Government"),
        ("retire.bmp", "Voluntary retirement"), ("growth.bmp", "Turn 100"),
        ("refuse.bmp", "Defeat"), ("peace.bmp", "Peace"), ("f12.bmp", "Advisor survey"),
        ("movie.bmp", "Opening AVI"), ("cd.bmp", "Disc data"),
    ):
        if marker in script:
            return title
    scenario = re.search(r"open (\S+\.scn)", script, re.I)
    if scenario:
        return scenario[1]
    if "menu.bmp" in script and "open " not in script:
        return ("No wave device" if b"[audio] no output device" in (folder/"replay.log").read_bytes()
                else "Startup")
    return folder.name


def audit(baseline, current, log):
    old, before = inventory(baseline)
    keys, gameplay = inventory(current)
    if keys != old:
        raise ValueError("Inventory changed. Review common.coverage_delta before comparing cases.")
    data = log.read_bytes()
    lines = data.decode("utf-16" if data.startswith(b"\xff\xfe") else "utf-8-sig").splitlines()
    runs, label = {}, ""
    for line in lines:
        if line.startswith("Campaign case "):
            label = line.removeprefix("Campaign case ")
        if line.startswith("Replay: "):
            folder = Path(line[8:].strip())
            if folder.name in runs or not re.fullmatch(r"run-[a-z0-9_]+", folder.name):
                raise ValueError(f"Invalid replay folder {folder}")
            runs[folder.name] = (label or describe(folder), folder)
            label = ""
    order = (current/"blocks.txt").read_text("ascii").splitlines()
    cases = []
    used = set()
    for mask in sorted(current.glob("*.bin")):
        name = mask.stem.removeprefix("special-").removeprefix("prepared-")
        if name not in runs or name in used:
            raise ValueError(f"Unexpected bitmap or wrong log {mask}")
        used.add(name)
        title, folder = runs[name]
        bits = mask.read_bytes()
        if len(bits) != len(order) or max(bits) > 1:
            raise ValueError(f"Invalid bitmap {mask}")
        entries = {k for k, hit in zip(order, bits) if hit}
        text = (folder/"replay.log").read_bytes().decode("ascii", "replace").replace("\r", "")
        if not entries or set(re.findall(r"^\[hit\] (.+)$", text, re.M)) != entries:
            raise ValueError(f"Bitmap and execution trace disagree in {folder}")
        if (folder/"input.txt").read_bytes() != (current/(name+".events")).read_bytes():
            raise ValueError(f"Replay script changed in {folder}")
        category = "ordinary"
        if mask.stem.startswith("prepared-"):
            category = "prepared"
            if "[dialog] open round.sav" not in text or not (folder/"game/round.sav").is_file():
                raise ValueError(f"Missing menu-loaded save in {folder}")
        if mask.stem.startswith("special-"):
            category = "special"
        injected = "[special] enter " in text or (folder / "event-input.txt").is_file()
        if injected != (category == "special"):
            raise ValueError(f"Direct entry classification error in {folder}")
        if not re.search(r"^\[event\] \d+ end ", text, re.M):
            raise ValueError(f"Missing end in {folder}")
        cases.append((name, title, category, entries))
    if used != runs.keys():
        raise ValueError(f"Missing coverage for {runs.keys() - used}")

    frequency = Counter(k for _, _, _, hits in cases for k in hits)
    rows = [(name, title, kind, len(hits), len(hits-before), sum(frequency[h] == 1 for h in hits))
            for name, title, kind, hits in cases]
    rows.sort(key=lambda row: (-row[-1], row[1]))
    with (current/"cases.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("run", "case", "category", "hits", "outside_baseline", "exclusive"))
        writer.writerows(rows)
    print("Audited", len(rows), "replays", dict(Counter(row[2] for row in rows)))
    print("Added gameplay", len(gameplay-before), "lost", len(before-gameplay))
    print("Additional special entries", len(frequency.keys()-gameplay))
    for name, title, kind, hits, extra, unique in rows[:10]:
        print(f"{name} {title} ({kind}) {unique} exclusive, {extra} outside baseline")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("current", type=Path)
    parser.add_argument("log", type=Path)
    args = parser.parse_args()
    audit(args.baseline, args.current, args.log)
