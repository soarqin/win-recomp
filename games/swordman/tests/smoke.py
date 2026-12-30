"""Each replay shares only the read-only resources in a private snapshot."""
import os
import re
import shutil

from common import replay
from games.swordman.generate import package_assets

TITLE = ((10, 27, 3), (25, 27, 3), (44, 27, 3))


def link_or_copy(src, dst):
    try:
        os.link(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def events(actions):
    lines = []
    for tick, action, *duration in actions:
        if isinstance(action, int):
            lines.extend((f"{tick} down {action}", f"{tick + (duration or [2])[0]} up {action}"))
        else:
            lines.append(f"{tick} {action}")
    return "\n".join(lines)


class Suite:
    def __init__(self, exe, game, work):
        self.exe, self.work = exe, work
        self.snapshot = replay.directory(work, "snapshot-")
        package_assets(game, self.snapshot)
        self.decoder = shutil.which(os.environ.get("WINPORT_FFMPEG", "ffmpeg.exe"))
        if not self.decoder:
            raise RuntimeError("Set WINPORT_FFMPEG to an installed ffmpeg.exe with Bink support")

    def run(self, name, actions, frames, expected, saves=(), *, prepared=False):
        run = replay.directory(self.work, "run-" + name + "-")
        data = run / "game"
        shutil.copytree(self.snapshot, data, copy_function=link_or_copy)
        for save in saves:
            if save.is_junction() or save.is_symlink() or not save.is_file():
                raise ValueError(f"Expected local save {save}")
            shutil.copyfile(save, data / save.name)
        script = events((*TITLE, *actions))
        text = replay.replay(self.exe, run, script, decoder=self.decoder, prepared=prepared, timeout=150)
        log = (data / "SWORDMAN.LOG").read_bytes()
        if (log.strip() != b"Log file : Swordman V1.0" or "[exit] 0 tick " not in text or
                "unresolved VA" in text or " missing" in text or "[hit] Sm_win2.exe 004129D0" in text):
            raise AssertionError(f"Guest error in {run}: {log[:250]!r}")
        if replay.coverage_dir:
            for address in ("00451F70", "00412B00", "00412860", "0044F6B0", "00450450"):
                if f"[hit] Sm_win2.exe {address}" not in text:
                    raise AssertionError(f"{run}: missing entry {address}")
        for line in expected:
            if line not in text:
                raise AssertionError(f"{run}: missing {line}")
        actual = dict(re.findall(r"^\[frame\] (\w+) ([0-9A-F]{8})", text, re.M))
        print(f"{name} {actual}", flush=True)
        if actual != frames:
            raise AssertionError(f"Frame mismatch in {run}: expected {frames}")
        for key in frames:
            bmp = (run / f"{key}.bmp").read_bytes()
            if len(bmp) != 128054 or len(set(bmp[54:])) < 16:
                raise AssertionError(f"Invalid checkpoint {key} in {run}")
        return run


def new_game(suite):
    return suite.run("new", [(95, "shot title"), (100, 13), (145, 27), (198, 27),
                             (245, "shot dialogue"), (310, 13), (385, "shot scene"), (425, "end")],
                     {"title": "C645D1CD", "dialogue": "D656D299", "scene": "A4392D02"},
                     [r"MOVIE\LOGO.MOV", r"MOVIE\TITLE.MOV", r"MOVIE\MOVIE_00.MOV",
                      r"STAGE\STAGE00\EVENT_00.COD ok", r"FACE\FACE24.SAF ok", r"MUSIC\MUSIC_50.MP3"])


def check(exe, game, work):
    new_game(Suite(exe, game, work))
