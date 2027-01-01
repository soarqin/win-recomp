"""Private-desktop replays of the lifted MFC application."""
import shutil

from common import replay
from games.lde3.generate import package_assets

WORLD = """
2 list
4 key 27
7 menu 57600
18 key 27
25 right
56 key 13
65 wait 1087
68 list
70 shot
"""


def play(exe, game, work, name, events, offline=True):
    run = replay.directory(work, name + "-")
    package_assets(game, run)
    if offline:
        shutil.copyfile(work / "offline.cfg", run / "lde3.cfg")
    (run / "lde3.ini").write_text("[Switch]\nMovie=0\nMusic=0\nSE=0\nCDDA=0\n", encoding="ascii")
    log = replay.replay(exe, run, events, timeout=90)
    for expected in ("[top] Afx:", "[menu] 57600 ", "[menu] 57601 ", "0 unresolved",
                     r"[file] read res\Bg\s_backg0.bmh ok", "[frame]"):
        if expected not in log:
            raise AssertionError(f"Missing {expected} in {run}")
    if (run / "usr").exists() or not (run / "saves").is_dir() or not (run / "lde3.cfg").is_file():
        raise AssertionError(f"Non-local profile in {run}")
    for error in ("[internet]", "[socket]", "[denied]", "[missing]", "unlifted", "no lifted function"):
        if error in log:
            raise AssertionError(f"{error} in {run}")
    return run, log


def check(exe, game, work):
    run, log = play(exe, game, work, "startup", "4 list\n5 shot\n8 end", False)
    if "[control] Edit 1097 " not in log:
        raise AssertionError(f"Expected first-run offline ID dialog in {run}")
