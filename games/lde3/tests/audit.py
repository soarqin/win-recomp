"""Check a complete measured run and its matched player run on this host."""
import csv
from collections import Counter
import hashlib
import re
import sys
from pathlib import Path

from games.lde3.generate import FINALIZERS, IMAGE
from games.lde3.tests.survey import BATTLE, ENTER, LOAD, PURCHASE, RESTORE, RETIRE, SHOPS
from games.lde3.tests.verify import PARTY

EXPECTED = ["startup", "campaign", "resume", "party", LOAD.name, SHOPS.name, PURCHASE.name, BATTLE.name,
            ENTER.name, RESTORE.name, RETIRE.name]
REACHED = {"party": (0x51B9B0, 0x51BEF0), LOAD.name: (0x507950, 0x51B9B0, 0x507170, 0x579840),
           PURCHASE.name: (0x507950, 0x51BEF0),
           SHOPS.name: (0x51BEF0,), BATTLE.name: (0x51C9F0,), ENTER.name: (0x51C820,),
           RESTORE.name: (0x507950, 0x51C820), RETIRE.name: (0x5199C0, 0x4ECBE0)}


def lines(path):
    return path.read_text(encoding="ascii").splitlines()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def paths(log):
    text = log.read_bytes().decode("utf-8", "replace")
    runs = [Path(p) for p in re.findall(r"^(?:Replay|Campaign): ([^\r\n]+)", text, re.M)]
    probes = re.findall(r"^PE32 comparisons: (\d+) passed \((\d+) aliases\) ([^\r\n]+)", text, re.M)
    if ([r.name.rsplit("-", 1)[0] for r in runs] != EXPECTED or len(probes) != 1
            or len(re.findall(r"^ok\s+sub_\w+\s+40/40 cases match\s*$", text, re.M)) != 6
            or not all(p.is_dir() for p in runs)):
        raise ValueError(f"Missing replays or comparison evidence in {log}")
    count, aliases, path = probes[0]
    return runs, int(count), int(aliases), Path(path)


def checkpoints(run, inventory, measured):
    text = (run / "replay.log").read_bytes().decode("gbk", "replace").replace("\r", "")
    failures = r"unresolved VA|no lifted function|ITAIL:|^\[(?:MessageBox|CRASH|dispatch|abort|denied|socket|internet|watchdog)\]"
    if "0 unresolved" not in text or re.search(failures, text, re.M):
        raise ValueError(f"Guest failure in {run}")
    events = re.findall(r"^\[event\] (\d+ .+?) active=", text, re.M)
    if events != [row for row in lines(run / "input.txt") if row]:
        raise ValueError(f"Incomplete script in {run}")
    if run.name.startswith("startup-"):
        if not events[-1].endswith(" end"):
            raise ValueError(f"Missing explicit end in {run}")
    elif "[quit] 0\n" not in text or "[exit] 1 live=0\n" not in text or any(e.endswith(" end") for e in events):
        raise ValueError(f"Unverified shutdown in {run}")
    hits = set(re.findall(r"^\[hit\] (.*)$", text, re.M))
    if bool(hits) != measured or hits - inventory or f"{IMAGE} 00553670" in hits:
        raise ValueError(f"Unexpected guest coverage in {run}")
    case = run.name.rsplit("-", 1)[0]
    required = REACHED.get(case, ()) + (FINALIZERS if case != "startup" else ())
    if measured and any(f"{IMAGE} {addr:08X}" not in hits for addr in required):
        raise ValueError(f"Missing command handler in {run}")
    if case in (LOAD.name, RESTORE.name, PURCHASE.name):
        before, marker, after = text.partition("[load-menu] 0")
        read = r"[file] read saves\lde3s.le3 ok"
        if not marker or read in before or read not in after:
            raise ValueError(f"Missing manual load in {run}")
    frames = re.findall(r"^\[frame\] (\S+) (\S+) (\w+)", text, re.M)
    if not frames or any(not (run / name).is_file() for name, _, _ in frames):
        raise ValueError(f"Missing frame in {run}")
    for name, dims, _ in frames:
        width, height = map(int, dims.split("x"))
        data = (run / name).read_bytes()
        if len(data) != width * height * 4 + 54 or data[:2] != b"BM" or data[54:] == bytes(len(data) - 54):
            raise ValueError(f"Invalid frame {name} in {run}")
    return events, hits, frames


def panel(path, x, y, width, height):
    # PrintWindow writes a top-down 32-bit DIB. These rectangles are for
    # the retained desktop layout and exclude the animated scene.
    data = path.read_bytes()
    stride = int.from_bytes(data[18:22], "little") * 4
    if stride < 4 * (x + width) or len(data) < 54 + stride * (y + height):
        raise ValueError(f"Missing status panel in {path}")
    offsets = [54 + i * stride + x * 4 for i in range(y, y + height)]
    return b"".join(data[offset:offset + width * 4] for offset in offsets)


def worlds(runs):
    paths = dict(zip(EXPECTED, runs))
    rosters = {}
    for case, run in paths.items():
        text = (run / "replay.log").read_bytes()
        rosters[case] = set(re.findall(rb"^\[control\] Afx:\S+ 6528[2-9] \S+ \S+ 1 (.+?)\r?$", text, re.M))
        if case in REACHED:
            ext = {BATTLE.name: "le3", ENTER.name: "bk2"}.get(case, "bak")
            if case not in (PURCHASE.name, RESTORE.name) and digest(run / f"saves/lde3s.{ext}") != PARTY:
                raise ValueError(f"Imported party not preserved in {run}")
            if len(rosters[case]) != 4 or rosters[case] != rosters["party"]:
                raise ValueError(f"Unexpected four-person party in {run}")
    for original, loaded in (("campaign", "resume"), (ENTER.name, RESTORE.name), (SHOPS.name, PURCHASE.name)):
        for old, new in (("le3", "bak"), ("bak", "bk2")):
            if digest(paths[original] / f"saves/lde3s.{old}") != digest(paths[loaded] / f"saves/lde3s.{new}"):
                raise ValueError(f"Incorrect backup chain in {paths[loaded]}")
        if not rosters[original] or rosters[original] != rosters[loaded]:
            raise ValueError(f"Changed roster after loading {original}")
    balance = panel(paths[SHOPS.name] / "frame-75.bmp", 50, 85, 160, 27)
    if balance != panel(paths[PURCHASE.name] / "frame-70.bmp", 50, 85, 160, 27):
        raise ValueError("Balance panel changed on reload")
    area = (40, 505, 600, 90)
    saved = panel(paths[ENTER.name] / "frame-164.bmp", *area)
    after = panel(paths[RESTORE.name] / "frame-180.bmp", *area)
    if saved != panel(paths[RESTORE.name] / "frame-49.bmp", *area) or after == saved:
        raise ValueError("Dungeon status did not restore and then advance")
    return rosters["party"], balance, saved, after


def gameplay_gaps(rows, play):
    """Use the same disjoint groups as the save survey in docs/port.md."""
    groups = Counter()
    for row in rows:
        key = row["module"] + " " + row["entry"]
        if key in play:
            continue
        addr = int(row["entry"], 16)
        if addr >= 0x5AF7B0:
            group = "Exception region"
        elif row["entry"] != row["owner"]:
            owner = row["module"] + " " + row["owner"]
            group = "Alias with owner hit" if owner in play else "Alias without owner hit"
        elif addr >= 0x580000:
            group = "Runtime region"
        elif 0x490000 <= addr < 0x4A0000:
            group = "Drawing region"
        else:
            group = "Other application bodies"
        groups[group] += 1
    return groups


def audit(directory, measured_log, ordinary_log):
    cov, count, aliases, report = paths(measured_log)
    reg, n, m, repeat = paths(ordinary_log)
    if (count, aliases) != (23854, 7890) or (count, aliases) != (n, m) or set(cov) & set(reg) or report == repeat:
        raise ValueError("Changed replay or comparison count")
    if worlds(cov) != worlds(reg):
        raise ValueError("Different imported parties or restored panels")
    for name in ("probes.tsv", "inputs.tsv", "reference.bin"):
        if digest(report.with_name(name)) != digest(repeat.with_name(name)):
            raise ValueError(f"Changed {name}")
    ordered = lines(directory / "blocks.txt")
    inventory = set(ordered)
    with report.open(encoding="ascii", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    inputs = [IMAGE + " " + row.split("\t")[0] for row in lines(report.with_name("inputs.tsv"))]
    if ([r["module"] + " " + r["entry"] for r in rows] != ordered or inputs != ordered or len(ordered) != len(inventory)
            or len(inventory) != count or sum(r["entry"] != r["owner"] for r in rows) != aliases
            or any(int(r["instructions"]) < 1 for r in rows)
            or lines(directory / "compared.txt") != sorted(inventory)
            or any(lines(directory / name) for name in ("excluded.txt", "untested.txt", "special-only.txt",
                                                        "prepared-only.txt"))):
        raise ValueError("Incomplete or inconsistent entry evidence")
    play = set()
    with (directory / "runs.csv").open(encoding="ascii", newline="") as f:
        runs = {r["run"]: (r["category"], int(r["hits"])) for r in csv.DictReader(f)}
    if set(runs) != {r.name for r in cov}:
        raise ValueError("Unexpected gameplay runs")
    for a, b in zip(cov, reg):
        events, hits, frames = checkpoints(a, inventory, True)
        other, _, regular_frames = checkpoints(b, inventory, False)
        if (events != other or runs[a.name] != ("ordinary", len(hits))
                or [x[:2] for x in frames] != [x[:2] for x in regular_frames]
                or (directory / (a.name + ".bin")).read_bytes() != bytes(key in hits for key in ordered)
                or digest(a / "input.txt") != digest(directory / (a.name + ".events"))
                or digest(a / "mem_image.bin") != digest(b / "mem_image.bin")):
            raise ValueError(f"Different cases or evidence for {a} and {b}")
        play.update(hits)
        same = [digest(a / item[0]) == digest(b / item[0]) for item in frames]
        print(f"{a.name} {b.name} hits={len(hits)} identical-frames={sum(same)}/{len(same)}")
    with (directory / "summary.csv").open(encoding="ascii", newline="") as f:
        total = list(csv.DictReader(f))[-1]
    if ([int(total[k]) for k in ("gameplay", "special", "compared", "union", "eligible")] !=
            [len(play), 0, count, count, count]):
        raise ValueError("Coverage summary differs from retained evidence")
    with (directory / "contributions.csv").open(encoding="ascii", newline="") as f:
        additions = list(csv.DictReader(f))
    if [int(r["additional"]) for r in additions] != [len(play), 0, 0, count - len(play)]:
        raise ValueError("Coverage contributions differ from retained evidence")
    groups = gameplay_gaps(rows, play)
    if sum(groups.values()) + len(play) != count:
        raise ValueError("Gameplay groups do not partition the inventory")
    for name, size in groups.most_common():
        print(f"{name}: {size}")
    print(f"Verified {len(play)} gameplay entries and {count}/{count} comparisons, {aliases} aliases")


if __name__ == "__main__":
    audit(*(Path(arg) for arg in sys.argv[1:]))
