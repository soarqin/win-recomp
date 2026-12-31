import hashlib
import os
import re
import shutil
import subprocess

from common import replay
from common.assets import stage_binary
from games.rich4.generate import IMAGE, package_assets


def link_or_copy(src, dst):
    try:
        os.link(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def script(actions):
    lines = []
    for tick, action, *y in actions:
        if y:
            lines.extend((f"{tick} move {action} {y[0]}", f"{tick+1} press", f"{tick+2} release"))
        else:
            lines.append(f"{tick} {action}")
    return "\n".join(lines)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Suite:
    def __init__(self, exe, game, work):
        self.exe, self.work = exe, work
        self.snapshot = replay.directory(work, "snapshot-")
        package_assets(game, self.snapshot)

    def copy(self, name, saves):
        run = replay.directory(self.work, "run-" + name + "-")
        data = run / "game"
        shutil.copytree(self.snapshot, data, copy_function=link_or_copy)
        for save in saves:
            if save.is_symlink() or save.is_junction() or not save.is_file():
                raise ValueError(f"Invalid save {save}")
            shutil.copyfile(save, data / save.name)
        return run

    def run(self, name, actions, frames, expected=(), saves=(), *, prepared=False):
        run = self.copy(name, saves)
        text = replay.replay(self.exe, run, script(actions), prepared=prepared, no_audio=True)
        actual = dict(re.findall(r"^\[frame\] (\w+) ([0-9A-F]{8})", text, re.M))
        print(f"{name} {actual}", flush=True)
        if not frames or actual != frames:
            raise AssertionError(f"Unexpected frames in {run}, expected {frames}")
        for key in frames:
            bmp = (run / f"{key}.bmp").read_bytes()
            if len(bmp) != 614454 or len(set(bmp[54:])) < 32:
                raise AssertionError(f"Invalid frame {key} in {run}")
        if replay.coverage_dir:
            for va in ("0045709C", "00401B9C", "004019DD", "00401F98", "0040257A"):
                if f"[hit] {IMAGE} {va}" not in text:
                    raise AssertionError(f"Missing {va} in {run}")
        for line in ("read data.mkf ok", "read panel.mkf ok", "[quit] 0 tick ", *expected):
            if line not in text:
                raise AssertionError(f"Missing {line!r} in {run}")
        return run / "game"

    def shutdown(self, name, actions, evidence, saves=(), missing=False):
        run = self.copy(name, saves)
        stage_binary(self.exe, run)
        if missing:
            (run / "game/Over.avi").unlink()
        (run / "input.txt").write_text(script(actions) + "\n", encoding="ascii")
        with (run / "replay.log").open("wb") as log:
            result = subprocess.run([run / self.exe.name, "--replay", "input.txt"], cwd=run,
                                    stdout=log, stderr=subprocess.STDOUT, timeout=30,
                                    env=dict(os.environ, RECOMP_DISPATCH_STRICT="1", WINPORT_NO_AUDIO="1"))
        text = (run / "replay.log").read_bytes().decode("ascii", "replace")
        print(f"Separate process: {run}", flush=True)
        if (result.returncode != (42 if missing else 0) or any(s not in text for s in evidence) or
                (not missing and re.search(r"^\[(abort|CRASH|MessageBox|UNLIFTED|dispatch)\]", text, re.M))):
            raise AssertionError(f"Unexpected exit {result.returncode} in {run}")


def title(suite):
    return suite.run("title", [(10, "shot title"), (14, "down 16"), (16, "down 65"), (17, "up 65"),
                               (20, "blur"), (23, "focus"), (28, 188, 378), (45, "shot select"), (51, "end")],
                     {"title": "EB9490C4", "select": "4508C01B"},
                     ["[msg] 14 100 10 ", "[msg] 16 100 41 ", "[msg] 17 101 41 ", "[msg] 20 101 10 ",
                      "[msg] 20 1c 0 ", "[msg] 23 1c 1 ", "[msg] 29 201 ", "[msg] 30 202 ", "read JUMP.MKF ok"])


def check(exe, game, work):
    title(Suite(exe, game, work))
