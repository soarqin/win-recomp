"""First-run screens in a clean private data directory."""
import shutil
import struct
from common import replay
from . import private
from games.civ2.generate import package_assets

MENU = """400 shot 2 lang.bmp
500 key 0 13
850 shot 7 herald.bmp
1000 key 0 13
2400 shot 14 notice.bmp
3000 key 14 13
5000 shot 20 menu.bmp"""
SCREENS = {"lang": (460, 116), "herald": (460, 200), "notice": (340, 206), "menu": (220, 241)}


def run_case(exe, game, work, events, screens, *, special=False, saved=None, save_path="round.sav", event_script=None, **options):
    run = replay.directory(work)
    assets = run / "game"
    assets.mkdir()
    if private.snapshot is None:
        package_assets(game, assets)
    else:
        private.snapshot.stage(run, events)
        options["staged"] = True
    if event_script is not None:
        if not special:
            raise ValueError("A replacement event script requires special=True")
        # This is an independent copy. Check again before replacing text.
        script = assets / "SCENARIO/ATLANTS/EVENTS.TXT"
        if script.is_symlink() or script.stat().st_nlink != 1 or not script.resolve().is_relative_to(assets):
            raise ValueError(f"Unexpected shared script {script}")
        script.write_bytes(event_script)
        (run/"event-input.txt").write_bytes(event_script)
    # Profiles and score tables are local state, never a test prerequisite.
    for p in assets.iterdir():
        if p.name.lower() == "hallfame.dat" or (
                p.suffix.lower() == ".sav" and p.name.lower() != "tutorial.sav"):
            p.unlink()
    target = assets / save_path
    if not target.resolve().is_relative_to(assets.resolve()):
        raise ValueError(save_path)
    if isinstance(saved, bytes):
        target.write_bytes(saved)
        if not special:
            options["prepared"] = True
    elif saved:
        shutil.copyfile(saved, target)
    log = replay.replay(exe, run, events, special=special, **options)
    for bad in ("[unsupported]", "[win16] unimplemented:", "[blitfail]", "table full", "guest=0 proc=seg0:"):
        if bad in log:
            raise AssertionError(f"{bad} in {run}")
    for marker in ("SMEDSNET init returned (ax=0001)", "CALLBACK init returned", "[ne] loaded CIV2",
                   "WinGCreateBitmap) -> FFF0:", "[file] open UNITS.GIF", "[input] peek 0100"):
        if marker not in log:
            raise AssertionError(f"Missing {marker} in {run}")
    for name, (w, h) in screens.items():
        data = (run / (name + ".bmp")).read_bytes()
        if (data[:2] != b"BM" or struct.unpack_from("<ii", data, 18) != (w, -h)
                or len(data) != 54 + 4 * w * h or len(set(data[54::4])) < 3):
            raise AssertionError(f"Invalid or empty {name} in {run}")
    if b"Language Preference=1" not in (assets / "WIN.INI").read_bytes():
        raise AssertionError("Chinese selection did not persist")
    return run, log


def check(exe, game, work):
    return run_case(exe, game, work, MENU + "\n5200 end", SCREENS)[0]
