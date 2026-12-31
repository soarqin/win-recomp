"""Compare an instrumented verification log with an independent plain one."""
import argparse
import csv
import re
from pathlib import Path


def evidence(log):
    data = log.read_bytes()
    lines = data.decode("utf-16" if data.startswith(b"\xff\xfe") else "utf-8-sig").splitlines()
    runs = [Path(line[8:]) for line in lines if line.startswith("Replay: ")]
    report, = [line for line in lines if line.startswith("Compiled NE entries: ")]
    match = re.fullmatch(r"Compiled NE entries: (\d+) in (.+)", report)
    if not match or not runs or len(set(runs)) != len(runs):
        raise ValueError(f"Incomplete verification log {log}")
    count, path = int(match[1]), Path(match[2])
    if not count or len(path.read_bytes().splitlines()) != count + 1:
        raise ValueError(f"Incomplete comparisons in {path}")
    return runs, path


def artifacts(folder):
    text = (folder / "replay.log").read_bytes()
    if not re.search(rb"^\[event\] \d+ end ", text, re.M):
        raise ValueError(f"Missing replay end in {folder}")
    files = [folder / "input.txt", *folder.glob("*.bmp"), *(folder / "game").glob("*.E2S")]
    options = folder / "game/MSAVE.E2"
    if options.is_file():
        files.append(options)
    # Only the two movie samples follow the MCI clock. The replay checks motion separately.
    samples = {"first.bmp", "second.bmp"} if b"[video] decoding Cinepak" in text else set()
    result = {p.relative_to(folder): p.read_bytes() for p in files if p.name not in samples}
    result[Path("trace")] = [line for line in text.splitlines()
                             if line.startswith((b"[file]", b"[dialog]", b"[wave]", b"[event]", b"[video]"))]
    return result


def audit(coverage, runs, keys):
    with (coverage / "summary.csv").open(encoding="ascii") as stream:
        module, total = csv.DictReader(stream)
    if (module["module"] != "EKD2" or total["module"] != "Total" or len(set(keys)) != len(keys)
            or any(int(row[col]) != len(keys) for row in (module, total)
                   for col in ("union", "eligible", "compared"))
            or (coverage / "excluded.txt").read_bytes()
            or (coverage / "compared.txt").read_text("ascii").splitlines() != sorted(keys)):
        raise AssertionError("Incomplete EKD2 inventory")
    bitmaps = list(coverage.glob("*.bin"))
    masks = {p.stem.removeprefix("prepared-"): p for p in bitmaps}
    if set(masks) != {run.name for run in runs} or len(bitmaps) != len(runs):
        raise AssertionError("Missing or extra replay bitmaps")
    gameplay = set()
    for run in runs:
        text = (run / "replay.log").read_text("ascii", errors="replace")
        hits = set(re.findall(r"^\[hit\] (.+)$", text, re.M))
        if not hits or hits.difference(keys) or masks[run.name].read_bytes() != bytes(k in hits for k in keys):
            raise AssertionError(f"Different trace and bitmap for {run}")
        if masks[run.name].stem.startswith("prepared-") and (
                "[file] open dialog -> ROUND.E2S" not in text or text.count("[file] open ROUND.E2S ") < 3):
            raise AssertionError(f"Prepared save not selected in {run}")
        gameplay.update(hits)
    if any(int(row["gameplay"]) != len(gameplay) or int(row["special"]) for row in (module, total)):
        raise AssertionError("Gameplay union does not match summary")


def check(instrumented, plain):
    left, report = evidence(instrumented)
    right, reference = evidence(plain)
    if len(left) != len(right):
        raise AssertionError(f"Different replay counts: {len(left)} vs {len(right)}")
    if report.samefile(reference) or report.read_bytes() != reference.read_bytes() or set(left) & set(right):
        raise AssertionError("Different comparison rows or reused evidence")
    coverage = report.parent
    keys = (coverage / "blocks.txt").read_text("ascii").splitlines()
    rows = [line.split("\t")[0] for line in report.read_text("ascii").splitlines()[1:]]
    if keys != rows or (coverage / "untested.txt").read_bytes():
        raise AssertionError("Entry inventory does not match comparisons")
    audit(coverage, left, keys)
    frames = saves = 0
    for a, b in zip(left, right, strict=True):
        if b"[hit] " in (b / "replay.log").read_bytes():
            raise AssertionError(f"Unexpected instrumentation in {b}")
        files = artifacts(a)
        if files != artifacts(b) or (coverage / (a.name + ".events")).read_bytes() != files[Path("input.txt")]:
            raise AssertionError(f"Different artifacts for {a} and {b}")
        frames += sum(p.suffix == ".bmp" for p in files)
        saves += sum(p.suffix == ".E2S" for p in files)
    print(f"Matched {len(left)} replays, {frames} stills, {saves} saves and {len(keys)} probe rows")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instrumented", type=Path)
    parser.add_argument("plain", type=Path)
    check(**vars(parser.parse_args()))
