import os
import struct
import subprocess
from pathlib import Path

from common import replay
from common.assets import stage_binary
from common.tools import zig
from common.tests.differential import compare_pe
from games.rich4.generate import IMAGE
from games.rich4.tests import paths, survey
from games.rich4.tests.survey import load, loaded
from games.rich4.tests.smoke import Suite, digest, title

ORIGINALS = (
    "d3e5af5aea1f0bfd735fe087963e93ae969e8bb4676b0d88de6559d48c661c73",
    "1bd634156b8f75dbf4181ca8392860cd6b3e94755537eea67ee081db04caf066",
)


def balance(path, day, cash):
    data = path.read_bytes()
    if (len(data) != 95371 or struct.unpack_from("<BBH", data, 4) != (day, 10, 2002)
            or struct.unpack_from("<II", data, 0x94) != (cash, 3006949)):
        raise AssertionError(f"Unexpected day or player balance in {path}")
    print(f"Day {day} cash {cash} {digest(path)}", flush=True)


def automatic(suite, save):
    data = suite.run("auto", [*load(0), (45, "shot zero"), (55, 224, 152), (170, "shot roll"),
                              (500, "shot next"), (595, "end")],
                     {"zero": "9F3E68B4", "roll": "3B9311F7", "next": "3ADC078B"},
                     [*loaded(0), "[file] 566 write SAVE0.DAT ok"], [save])
    tomorrow = data / "SAVE0.DAT"
    balance(tomorrow, 24, 313273)
    bought = suite.run("purchase", [*load(0), (50, "shot tomorrow"), (55, 224, 152),
                                   (400, "shot stop"), (420, 196, 314), (540, "shot bought"), (565, "end")],
                       {"tomorrow": "E5286DAF", "stop": "3F91996C", "bought": "767319B0"},
                       [*loaded(0), "[msg] 422 402 0 1 handler 45367e", "[file] 448 write SAVE0.DAT ok"],
                       [tomorrow])
    balance(bought / "SAVE0.DAT", 25, 258273)
    survey.calendar(suite, tomorrow)
    survey.stops(suite, tomorrow)
    survey.decks(suite, tomorrow)
    survey.panels(suite, save)


def manual(suite, save):
    data = suite.run("manual", [*load(1), (45, "shot one"), (50, 181, 18), (70, 234, 206),
                                (110, "shot saved"), (120, "end")],
                     {"one": "00495B20", "saved": "0AAC9A2B"},
                     [*loaded(1), "[file] 71 write SAVE3.DAT ok"], [save])
    saved = data / "SAVE3.DAT"
    if len(saved.read_bytes()) != 90111 or saved.read_bytes()[:0x6da3] != save.read_bytes()[:0x6da3]:
        raise AssertionError("Player or board state changed on save")
    restored = suite.run("restore", [*load(3), (40, "shot restored"), (50, 181, 18), (70, 234, 276),
                                    (90, "shot again"), (105, "right"), (120, 222, 149), (260, "shot roll"),
                                    (400, "shot turn"), (460, "end")],
                         {"restored": "5C14976D", "again": "3BC757FC", "roll": "D8432027", "turn": "9A5B4ADE"},
                         [*loaded(3), "[file] 71 write SAVE4.DAT ok", "handler 45367e"], [saved])
    if saved.read_bytes() != (restored / "SAVE4.DAT").read_bytes():
        raise AssertionError("Slot 3 -> slot 4 round trip differed")
    print(f"Manual round trip {digest(saved)}", flush=True)
    suite.shutdown("board-close", [*load(3), (60, "close")],
                   [*loaded(3), "[msg] 60 10 ", "[msg] 60 2 ", "[quit] 0 tick 60"], [saved])
    survey.cash_threshold(suite, saved)
    survey.inventory(suite, saved)


def desktop(suite):
    run = suite.copy("window", [])
    stage_binary(suite.exe, run)
    helper = run / "native.exe"
    print(f"Separate desktop: {run}", flush=True)
    subprocess.run([zig(), "cc", Path(__file__).with_name("window.c"), "-o", helper, "-luser32"],
                   cwd=run, timeout=120, check=True)
    subprocess.run([helper], cwd=run, env=dict(os.environ, WINPORT_NO_AUDIO="1"), timeout=30, check=True)


def check(exe, game, work):
    suite = Suite(exe, game, work)
    title(suite)
    desktop(suite)
    suite.run("options", [(5, 470, 370), (16, "shot opts"), (20, "right"), (30, 70, 385),
                          (50, "shot stage"), (75, "end")], {"opts": "0F0117B8", "stage": "31AEC084"},
              ["handler 4103a3", "handler 404e44"])
    suite.run("taiwan", [(5, 188, 378), (14, 325, 115), (23, 493, 190), (55, "down 27"), (56, "up 27"),
                         (140, "down 27"), (141, "up 27"), (290, "down 27"), (291, "up 27"),
                         (430, "shot go"), (450, "end")], {"go": "BD9ED80C"},
              ["read JUMP.MKF ok", "read MAP.MKF ok", "FLYTW.AVI", "handler 417e26"])
    suite.shutdown("exit", [(5, 332, 448)], ["[msg] 6 201 ", "[quit] 0 tick 6", "[exit] 0 tick 6"])
    suite.shutdown("missing", [(10, "close")], ["read OVER.AVI missing", "[abort] dialog"], missing=True)
    suite.run("config", [(5, 470, 370), (16, 415, 190), (40, "shot help"), (55, "right"),
                         (75, 427, 140), (90, "shot keys"), (105, "right"), (130, 420, 87),
                         (150, "shot date"), (160, "right"), (180, 443, 383), (215, "end")],
              {"help": "6E1FDDD6", "keys": "5A330F4C", "date": "477873EE"},
              ["read help.mkf ok", "write RICH4.CFG ok"])
    for slot, run in enumerate((automatic, manual)):
        path = game / f"SAVE{slot}.DAT"
        if path.is_file() and not path.is_symlink() and digest(path) == ORIGINALS[slot]:
            run(suite, path)
        else:
            print(f"SKIP unmatched {path.name} survey", flush=True)
    survey.maps(suite)
    survey.goals(suite)
    compare_pe(game / IMAGE, work / "generated/src", (0x4420d5,), work)
    return paths.check(game, work / "generated", replay.coverage_dir or replay.directory(work, "comparisons-"))
