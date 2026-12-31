"""Run menu actions in a private game directory on a separate desktop."""
import shutil
import struct

from common import replay
from games.ekd2.generate import package_assets


def case(exe, game, work, script, frames, saved=None, *, movie=False, prepared=False, announce=True):
    run = replay.directory(work)
    data = run / "game"
    data.mkdir()
    package_assets(game, data, movies=movie)
    if saved:
        shutil.copyfile(saved, data / "ROUND.E2S")
    text = replay.replay(exe, run, script, prepared=prepared, announce=announce)
    if saved and ("[file] open dialog -> ROUND.E2S" not in text or
                  text.count("[file] open ROUND.E2S ") < 3):
        raise AssertionError(f"Save was not loaded in {run}")
    if "[win16] unimplemented" in text or "[video] command" in text:
        raise AssertionError(run)
    if movie:
        motion = [(run / name).read_bytes()[54:] for name in ("first.bmp", "second.bmp")]
        if ("[video] decoding Cinepak" not in text or motion[0] == motion[1]
                or any(len(f) != 320 * 240 * 4 or len(set(f)) < 8 for f in motion)):
            raise AssertionError(f"Missing or static AVI frames in {run}")
    for name, checksum in frames.items():
        bmp = (run / (name + ".bmp")).read_bytes()
        if (len(bmp) != 54 + 640 * 440 * 4 or struct.unpack_from("<ii", bmp, 18) != (640, -440)
                or f" {name}.bmp 640x440 {checksum}" not in text or len(set(bmp[54:])) < 8):
            raise AssertionError(f"Unexpected {name} frame in {run}")
    return data / "ROUND.E2S", text


def check(exe, game, work):
    _, log = case(exe, game, work, """
30 move 160 120
55 key 16
80 shot title.bmp
100 click 285 145
240 shot choice.bmp
300 click 275 155
1200 shot cao.bmp
1350 end
""", {"title": "470f3de5", "choice": "9bcffb35", "cao": "be760085"})
    for name in ("MARK.E2", "SNR0D.e2", "SNR0M.e2", "PMAPCHIP.E2"):
        if f"[file] open C:{name} " not in log:
            raise AssertionError(name)
