"""Check the player objects against the relocated EKD2 x86 instructions."""
import sys
from pathlib import Path

from games.civ2.tests import paths
from games.ekd2.generate import SHA256


def check(exe, game, work):
    return paths.check(exe, game, work, checker="games.ekd2.tests.paths")


if __name__ == "__main__":
    # 001:0FF2 clears a full segment in one REP STOSW (32,768 words).
    paths.compare_all(*map(Path, sys.argv[1:4]), reverse="--reverse" in sys.argv[4:],
                      images={"EKD2.EXE": SHA256}, inputs_file=Path(__file__).with_name("fixtures.tsv"),
                      values={("KERNEL", 113): 0, ("KERNEL", 114): 1, ("KERNEL", 178): 0x0403},
                      limit=40000)
