"""Merge gameplay, special-entry replays and independently compared guest entries."""

import csv
from collections import defaultdict
from itertools import groupby


def percentage(hits: int, eligible: int) -> str:
    text = f"{hits / eligible:.2%}"
    return "<100%" if hits < eligible and text == "100.00%" else text


def report(path, dead=(), compared=()):
    blocks = (path / "blocks.txt").read_text(encoding="ascii").splitlines()
    if not blocks or len(set(blocks)) != len(blocks):
        raise ValueError("Invalid block map")
    files = list(path.glob("*.bin"))
    if not files:
        raise ValueError("No replay coverage")
    masks = [0, 0, 0]
    sources = []
    for file in sorted(files):
        data = file.read_bytes()
        if len(data) != len(blocks) or max(data) > 1:
            raise ValueError(f"Invalid coverage file {file}")
        category = 2 if file.name.startswith("special-") else 1 if file.name.startswith("prepared-") else 0
        masks[category] |= int.from_bytes(data, "little")
        sources.append((file.stem, ("ordinary", "prepared", "special")[category], sum(data)))
    ordinary, prepared, special = [
        {key for key, hit in zip(blocks, mask.to_bytes(len(blocks), "little")) if hit}
        for mask in masks
    ]
    play = ordinary | prepared
    dead, compared = set(dead), set(compared)
    reached = play | special | compared
    if dead.difference(blocks):
        raise ValueError(f"Unknown exclusions: {dead.difference(blocks)}")
    if compared.difference(blocks):
        raise ValueError(f"Unknown comparisons: {compared.difference(blocks)}")
    if dead & reached:
        raise ValueError(f"Reached excluded entries: {dead & reached}")
    eligible = len(blocks) - len(dead)
    if not eligible:
        raise ValueError("No eligible blocks after exclusions")

    modules = defaultdict(set)
    gaps = []
    for key in blocks:
        module, address = key.split()
        if key in dead:
            continue
        modules[module].add(key)
        if key not in play:
            gaps.append((module, address))
    modules["Total"] = set(blocks) - dead
    missing = modules["Total"] - reached
    for name, keys in (("untested", missing), ("compared", compared), ("excluded", dead)):
        (path / f"{name}.txt").write_text("".join(k + "\n" for k in sorted(keys)), encoding="ascii")
    lines = [
        "# Windows replay coverage", "",
        f"{len(files)} replays, {len(dead)} excluded entries.", "",
        "## Gameplay", "",
        "| Module | Reached | Total | Uncovered | Coverage |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    combined = [
        "", "## All tests", "",
        "| Module | Gameplay | Special entries | Reference comparisons | Union | Total | Coverage |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    with (path / "summary.csv").open("w", newline="", encoding="ascii") as f:
        writer = csv.writer(f)
        writer.writerow(("module", "gameplay", "special", "compared", "union", "eligible"))
        for module, keys in modules.items():
            n = len(keys)
            count, extra, reference, total = (len(keys & s) for s in (play, special, compared, reached))
            writer.writerow((module, count, extra, reference, total, n))
            lines.append(f"| {module} | {count} | {n} | {n-count} | {percentage(count, n)} |")
            combined.append(
                f"| {module} | {count} | {extra} | {reference} | {total} | {n} | {percentage(total, n)} |"
            )
    lines.extend(combined)
    lines.extend(["", "## Contribution by input", "",
                  "| Input | Total hits | Additional entries |",
                  "| --- | ---: | ---: |"])
    seen = set()
    with (path / "contributions.csv").open("w", newline="", encoding="ascii") as f:
        writer = csv.writer(f)
        writer.writerow(("category", "hits", "additional", "cumulative"))
        for name, entries in (("Ordinary", ordinary), ("Prepared saves", prepared),
                              ("Special entries", special), ("Comparisons", compared)):
            additions = entries - seen
            extra = len(additions)
            if name in ("Prepared saves", "Special entries"):
                group = name.split()[0].lower()
                (path / f"{group}-only.txt").write_text(
                    "".join(k + "\n" for k in sorted(additions)), encoding="ascii")
            seen.update(entries)
            writer.writerow((name, len(entries), extra, len(seen)))
            lines.append(f"| {name} | {len(entries)} | {extra} |")
    with (path / "runs.csv").open("w", newline="", encoding="ascii") as f:
        writer = csv.writer(f)
        writer.writerow(("run", "category", "hits"))
        writer.writerows(sources)
    print(*lines, sep="\n")
    if dead:
        lines.extend(["", "## Excluded", "", *(f"- `{key}`" for key in sorted(dead))])
    lines.extend(["", "# Gameplay gaps"])
    for module, group in groupby(gaps, key=lambda item: item[0]):
        lines.extend(["", f"## Module {module} uncovered", ""])
        addresses = [f"`{addr}`" for _, addr in group]
        for i in range(0, len(addresses), 8):
            lines.append(" ".join(addresses[i:i + 8]))
    (path / "uncovered.md").write_text("\n".join(lines) + "\n", encoding="ascii")
    # The union can reach 100% on the first run, before any save survey.
    print(f"\nGameplay {len(play):,}/{eligible:,} ({percentage(len(play), eligible)})"
          f" | All tests {percentage(len(reached), eligible)}")
    print(f"Gameplay gaps: {path / 'uncovered.md'}")
    print(f"All tests missing {len(missing):,} eligible entries: {path / 'untested.txt'}")
    print("Require zero untested entries, a save survey, verification without counters and "
          "a pcrecomp review. See docs/adding-a-game.md, steps 4 and 5.")
