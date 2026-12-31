"""Compare private coverage and regular logs with their retained run directories."""
import csv
import hashlib
import re
import sys
from pathlib import Path


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def evidence(log):
    rows = log.read_text(encoding="utf-8", errors="replace").splitlines()
    runs, separate, probes = [], [], []
    for line in rows:
        for prefix, dest in (("Replay: ", runs), ("Separate process: ", separate)):
            if line.startswith(prefix):
                dest.append(Path(line[len(prefix):]))
        if line.startswith("PE32 comparisons: "):
            probes.append(Path(line.split(" aliases) ", 1)[1]))
    require(len(runs) == len(set(runs)) == 190 and len(separate) == 3 and len(probes) == 1, log)
    require("Native window check 0" in rows and not any("SKIP unmatched" in x for x in rows), log)
    return runs, separate, probes[0]


def retained(run):
    files = [run / "input.txt", *run.glob("*.bmp"), *run.glob("game/*.DAT"), *run.glob("game/*.CFG")]
    result = {p.relative_to(run).as_posix().lower(): hashlib.sha256(p.read_bytes()).digest() for p in files}
    log = (run / "replay.log").read_bytes().splitlines()
    result["replay.log"] = [line for line in log if not line.startswith(b"[hit] ")]
    return result


def audit(measured, regular):
    runs, exits, probes = evidence(measured)
    repeats, other_exits, other_probes = evidence(regular)
    root = probes.parent
    inventory = (root / "blocks.txt").read_text(encoding="ascii").splitlines()
    keys = set(inventory)
    require(len(keys) == len(inventory) == 3178, "inventory")
    require(not (root / "untested.txt").read_bytes() and not (root / "excluded.txt").read_bytes(), root)
    require(probes.read_bytes() == other_probes.read_bytes(), "probe results")
    with probes.open(encoding="ascii") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    require([f"{row['module']} {row['entry']}" for row in rows] == inventory and
            all(int(row["instructions"]) > 0 and row["fixture_sha256"] and row["result_sha256"] for row in rows),
            "incomplete probe records")
    require((root / "compared.txt").read_text().splitlines() == sorted(keys), "comparison set")
    masks = {p.stem: p for p in root.glob("*.bin")}
    require(len(masks) == len(runs), "unexpected bitmap count")
    gameplay = set()
    frames = saves = prepared = 0
    for run, other in zip(runs+exits, repeats+other_exits, strict=True):
        require(run.name.rsplit("-", 1)[0] == other.name.rsplit("-", 1)[0], (run, other))
        actual = retained(run)
        require(actual == retained(other), f"replay parity {run} {other}")
        if run in exits:
            continue
        frames += sum(key.endswith(".bmp") for key in actual)
        saves += sum(key.endswith(".dat") for key in actual)
        raw = (run / "replay.log").read_bytes()
        require(b"[hit] " not in (other / "replay.log").read_bytes(), other)
        hits = {s[6:].decode("ascii") for s in raw.splitlines() if s.startswith(b"[hit] ")}
        bitmap = masks.get(run.name) or masks["prepared-"+run.name]
        data = bitmap.read_bytes()
        require(len(data) == len(inventory) and max(data) == 1 and
                {key for key, hit in zip(inventory, data) if hit} == hits, bitmap)
        require((root / (run.name + ".events")).read_bytes() == (run / "input.txt").read_bytes(), bitmap)
        if bitmap.stem.startswith("prepared-"):
            require(re.search(rb"\[file\] 15 read SAVE\d\.DAT ok", raw), run)
            prepared += 1
        gameplay.update(hits)
    with (root / "summary.csv").open(encoding="ascii") as stream:
        summary = list(csv.DictReader(stream))
    for row in summary:
        require([int(row[k]) for k in ("gameplay", "special", "compared", "union", "eligible")] ==
                [len(gameplay), 0, len(keys), len(keys), len(keys)], row)
    require(len(summary) == 2 and prepared == 145, "survey classification")
    print(f"{len(runs)} replays ({prepared} prepared), {len(exits)} exit/error checks, "
          f"{frames} frames, {saves} save files, {len(gameplay)}/{len(keys)} gameplay, "
          f"{len(rows)} comparisons. Identical outcomes.")


if __name__ == "__main__":
    audit(*(Path(arg) for arg in sys.argv[1:]))
