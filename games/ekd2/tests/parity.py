"""Compare an instrumented verification log with an independent plain one."""
import argparse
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
    # MCI playback follows the audio clock. verify.py checks movement and the return frame.
    return {p.relative_to(folder): p.read_bytes() for p in files if p.name not in ("first.bmp", "second.bmp")}


def check(instrumented, plain):
    left, report = evidence(instrumented)
    right, reference = evidence(plain)
    if report.samefile(reference) or report.read_bytes() != reference.read_bytes() or set(left) & set(right):
        raise AssertionError("Different comparison rows or reused evidence")
    coverage = report.parent
    keys = (coverage / "blocks.txt").read_text("ascii").splitlines()
    rows = [line.split("\t")[0] for line in report.read_text("ascii").splitlines()[1:]]
    if keys != rows or (coverage / "untested.txt").read_bytes():
        raise AssertionError("Entry inventory does not match comparisons")
    frames = saves = 0
    for a, b in zip(left, right, strict=True):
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
