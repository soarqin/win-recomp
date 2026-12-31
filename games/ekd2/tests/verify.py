"""Gameplay replays and separate entry comparisons on the checked revision."""
import hashlib
import os
import shutil
import subprocess

from common import replay
from common.assets import stage_binary
from common.tests.differential import compare_ne
from common.windows import checked_file
from games.ekd2.generate import SHA256, package_assets
from . import chapters, paths, smoke, survey

HALL = """100 click 285 145
300 click 275 155
600 menu 40012
""" + "".join(f"{800 + i*36} click 270 135\n" for i in range(50))
LOAD = """100 click 285 165
240 shot confirm.bmp
300 click 365 195
"""


def shutdown(exe, game, work):
    run = replay.directory(work, "exit-")
    stage_binary(exe, run)
    data = run / "game"
    data.mkdir()
    package_assets(game, data, movies=False)
    (run / "input.txt").write_text("100 cancel\n300 shot back.bmp\n420 close\n", encoding="ascii")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("RECOMP_", "WINPORT_"))}
    env.update(WINPORT_TEST="1", RECOMP_WATCHDOG_SECS="15")
    with (run / "log").open("wb") as out:
        subprocess.run([run / exe.name, "--replay", "input.txt"], cwd=run, env=env,
                       stdout=out, stderr=subprocess.STDOUT, check=True, timeout=20)
    text = (run / "log").read_text("ascii", errors="replace")
    for event in ("[exit] reply 2", "back.bmp 640x440 470f3de5", "[exit] reply 1",
                  "[window] destroy", "[exit] task terminated after DestroyWindow"):
        if event not in text:
            raise AssertionError(f"{event} missing from {run}")
        text = text.split(event, 1)[1]
    print(f"Shutdown: {run}")


def check(exe, game, work):
    smoke.check(exe, game, work)
    keys = (112, 32, 37, 38, 39, 40, 33, 34, 36, 35)
    script = "".join(f"{200*i} key {key}\n" for i, key in enumerate(keys, 1))
    missing, log = smoke.case(exe, game, work, script + "2250 shot keys.bmp\n2550 click 285 165\n"
                              "2710 shot absent.bmp\n2900 end", {"keys": "470f3de5", "absent": "470f3de5"})
    if missing.exists() or "[file] open dialog -> ROUND.E2S" not in log or log.count("[file] open ROUND.E2S ") != 1:
        raise AssertionError(f"Expected a single failed load at {missing}")
    smoke.case(exe, game, work, "100 click 285 185\n400 shot options.bmp\n500 end", {"options": "bd0918f5"})
    smoke.case(exe, game, work, "100 click 285 145\n300 click 275 135\n1200 shot intro.bmp\n1400 end",
               {"intro": "a55fc385"})
    if (game / "@PEN.AVI").is_file() and shutil.which("ffmpeg"):
        smoke.case(exe, game, work, """100 click 285 205
1000 movie 1
200000 movie 2
225000 click 310 220
230000 shot returned.bmp
235000 end""", {"returned": "470f3de5"}, movie=True)
    else:
        print("Opening AVI skipped (requires @PEN.AVI and FFmpeg)")
    saved, log = smoke.case(exe, game, work, HALL + """2700 shot hall.bmp
2900 menu 40007
3200 end""", {"hall": "220769d5"})
    if ("[file] save dialog -> ROUND.E2S" not in log or "[file] create ROUND.E2S " not in log
            or saved.stat().st_size != 20051):
        raise AssertionError(saved)
    again, log = smoke.case(exe, game, work, LOAD + """1200 shot restored.bmp
1600 menu 40007
1800 click 490 350
2100 shot talk.bmp
2300 end""", {"confirm": "8e9995d5", "restored": "220769d5", "talk": "da980fc5"}, saved)
    if ("[file] open dialog -> ROUND.E2S" not in log or log.count("[file] open ROUND.E2S ") != 3
            or "[file] create ROUND.E2S " not in log or saved.read_bytes() != again.read_bytes()):
        raise AssertionError(again)
    print(f"Round trip: {hashlib.sha256(again.read_bytes()).hexdigest()}")
    if (saved.parents[1] / "hall.bmp").read_bytes() != (again.parents[1] / "restored.bmp").read_bytes():
        raise AssertionError("Different scene after loading")
    city = survey.check(exe, game, work, LOAD, saved)
    chapters.check(exe, game, work, LOAD, city)
    shutdown(exe, game, work)
    image = checked_file(game, "EKD2.EXE", SHA256)
    compare_ne(image, 2, replay.directory(work, "segment-"))
    return paths.check(exe, game, work)
