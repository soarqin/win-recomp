"""Run the original setup, campaign, scenario and media paths on clean copies."""
import os
import shutil
import struct
import subprocess
from concurrent.futures import ThreadPoolExecutor

from common.tests.differential import compare_ne
from common.windows import checked_file
from .smoke import check as smoke, run_case, MENU, SCREENS


def check(exe, game, work):
    from . import paths, private
    compared = paths.check(exe, game, work)
    private.snapshot = private.Snapshot(exe, game, work)
    try:
        suite(exe, game, work)
    finally:
        snapshot, private.snapshot = private.snapshot, None
        snapshot.check()
    return compared


def windows(exe, work, tutorial):
    from common import replay
    from . import private

    start = MENU + """
5200 window modal
5500 click 28 35 12
7000 shot 31 world.bmp
7500 window close"""
    play = tutorial + """
18500 window panels
110000 window close
115000 key 0 13
120000 shot 34 resumed.bmp
125000 window close
130000 key 0 40
135000 key 0 13"""
    for events in (start, play):
        run = replay.directory(work, "windows-")
        private.snapshot.stage(run, events)
        (run / "input.txt").write_text(events + "\n", encoding="ascii")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("RECOMP_", "WINPORT_"))}
        env.update(WINPORT_TEST="1", RECOMP_WATCHDOG_SECS="25")
        log = run / "windows.log"
        with log.open("wb") as output:
            result = subprocess.run([run / exe.name, "--replay", "input.txt"], cwd=run, env=env,
                                    stdout=output, stderr=subprocess.STDOUT, timeout=30)
        data = log.read_bytes()
        if (result.returncode or events.splitlines()[-1].encode() not in data or
                b"[window] frame closed" not in data or b"galloc(" in data):
            raise AssertionError(f"Window regression (status {result.returncode}): {log}")
    print("Modal menu, panel hit tests, repeated resize and frame shutdown passed.")


def suite(exe, game, work):
    from games.civ2.generate import MODULES
    # Sample each original module, both mixed code/data regions and the
    # multimedia code. Retain independent logs for each successful segment.
    inputs = []
    for file, segments in (("CIV2.EXE", (2, 28, 55, 79)), ("TIMERDLL.DLL", (2,)), ("smedsnet.dll", (1,))):
        image = checked_file(game, file, MODULES[file])
        for segment in segments:
            folder = work / f"diff-{file}-{segment}"
            folder.mkdir(exist_ok=True)
            inputs.append((image, segment, folder))
    with ThreadPoolExecutor(max_workers=3) as pool:
        checks = [pool.submit(compare_ne, *args) for args in inputs]
        for (image, segment, folder), job in zip(inputs, checks, strict=True):
            job.result()
            print(f"Differential check {image.name} segment {segment} passed", flush=True)
    checked_file(game, "tutorial.sav", "21b36d9a00aaf1941b124130ffd7225984d2d77a53e36d0a8e25c3c88557cc49")
    first = smoke(exe, game, work)
    silent, log = run_case(exe, game, work, MENU + "\n5200 end", SCREENS, no_audio=True)
    if ("[audio] no output device" not in log or
            (silent / "menu.bmp").read_bytes() != (first / "menu.bmp").read_bytes()):
        raise AssertionError(f"Failed to reach the same menu without an audio device in {silent}")
    setup = MENU + """
5500 click 28 35 12
7000 shot 31 world.bmp
7500 key 0 13
9500 key 0 13
11500 key 0 13
13500 key 0 13
15500 key 0 13
17500 key 0 13
19000 shot 80 tribes.bmp
19500 key 0 13
21500 key 0 13
23000 shot 112 style.bmp
23500 key 0 13
800000 shot 0 start.bmp
810000 key 0 13
830000 key 0 13
850000 map newmap.bmp
852000 end"""
    second, log = run_case(exe, game, work, setup,
                           SCREENS | {"world": (340, 141), "tribes": (620, 241), "style": (340, 270),
                                      "start": (524, 130), "newmap": (460, 478)})
    for name in SCREENS:
        file = name + ".bmp"
        if (first / file).read_bytes() != (second / file).read_bytes():
            raise AssertionError(f"Replay mismatch: {first / file} vs {second / file}")
    for msg in ("0201", "0202"):
        if f"[input] peek {msg}" not in log:
            raise AssertionError(f"Missing mouse message {msg}")
    print("Civ2: Chinese menu, mouse, keyboard and setup through world generation passed.")

    # The file event supplies a selection only when the game requests a
    # common dialog. The menu, file parser and serializer still run in full.
    tutorial = MENU + """
5400 click 25 55 10
5850 shot 20 select.bmp
6100 open tutorial.sav
6200 click 28 40 12
8000 shot 30 level.bmp
8600 key 0 13
13000 shot 41 guide.bmp
13500 key 0 13
18000 shot 34 map.bmp"""
    windows(exe, work, tutorial)
    views = SCREENS | {"select": (220, 241), "level": (320, 106),
                       "guide": (484, 130), "map": (460, 478)}
    save = tutorial + """
19000 save round.sav
19500 ctrl 1
19700 key 0 83
20000 ctrl 0
23000 shot 43 saved.bmp
24000 key 0 13
25000 end"""
    before, log = run_case(exe, game, work, save, views | {"saved": (320, 106)})
    saved = before / "game/round.sav"
    if "[dialog] save round.sav" not in log or saved.stat().st_size != 70019:
        raise AssertionError(f"Ctrl+S did not create the expected tutorial save in {before}")
    reload = tutorial.replace("tutorial.sav", "round.sav") + """
20000 key 0 66
23000 shot 43 name.bmp
24000 key 0 13
26500 shot 48 city.bmp
27000 key 0 13
30000 shot 50 first.bmp
32000 key 0 13
35000 shot 0 cityview.bmp
36000 click 57 22 12
39000 shot 0 change.bmp
40000 key 0 40
41500 shot 0 plan.bmp
43000 key 0 13
46000 shot 0 plan2.bmp
49000 click 55 20 12
55000 key 0 13
59000 shot 0 after.bmp
61000 key 0 13
63000 shot 0 science.bmp
68000 key 0 13
91000 shot 0 news.bmp
92500 save later.sav
93000 ctrl 1
93500 key 0 83
95000 ctrl 0
96500 shot 0 updated.bmp
98000 key 0 13
101000 end"""
    after, log = run_case(exe, game, work, reload,
                          views | {"name": (460, 96), "city": (590, 242), "first": (504, 186),
                                   "cityview": (640, 480), "change": (460, 204), "plan": (460, 204),
                                   "plan2": (640, 480), "after": (504, 130), "science": (320, 340),
                                   "news": (640, 480), "updated": (320, 106)},
                          saved=saved)
    if "[dialog] open round.sav" not in log or "TimerCallBack) -> 0005:00A5" not in log:
        raise AssertionError(f"Failed to load the new save and timer callback in {after}")
    for name in ("level.bmp", "guide.bmp", "map.bmp"):
        if (before / name).read_bytes() != (after / name).read_bytes():
            raise AssertionError(f"Reload changed {name}: {before} vs {after}")
    later = after / "game/later.sav"
    for path, size, expected in ((saved, 70019, (1, -4000)), (later, 70135, (2, -3980))):
        data = path.read_bytes()
        if len(data) != size or struct.unpack_from("<Hh", data, 28) != expected:
            raise AssertionError(f"Wrong save size, turn or year in {path}")
    for left, right in (("change", "plan"), ("cityview", "plan2")):
        if (after / (left + ".bmp")).read_bytes() == (after / (right + ".bmp")).read_bytes():
            raise AssertionError(f"Production choice had no visible effect in {after}")
    if "[audio] queued" not in log or "BLDCITY.WAV" not in log.upper():
        raise AssertionError(f"No PCM data or city sound in {after}")
    print("Tutorial save, restored map, first city, production, research and second save passed.")
    resume = reload.split("\n13000")[0] + "\n15000 shot 0 year.bmp"
    reports = resume
    panels = SCREENS | {"select": (220, 241), "level": (320, 106), "year": (640, 480)}
    for key in range(1, 13):
        when = 10000 * (key + 1)
        reports += (f"\n{when} key 0 {111 + key}\n{when + 3500} shot 0 f{key}.bmp"
                    f"\n{when + 5000} key 0 27")
        panels[f"f{key}"] = ((340, 86) if key in (3, 12) else
                             (616, 415) if key in (7, 8, 9, 11) else (640, 480))
    desk, log = run_case(exe, game, work, reports + "\n139000 end", panels, saved=later)
    if "[dialog] open round.sav" not in log:
        raise AssertionError(f"Missing second reload in {desk}")
    print("3980 BC reload and F1 through F12 passed.")
    government(exe, game, work, resume, later)
    retirement(exe, game, work, resume, later)
    war = scenarios(exe, game, work)
    field = campaign(exe, game, work, resume, later)
    from .campaign import extend
    extend(exe, game, work, saved, later, field, war)
    from . import scenarios as pack, endings, maps
    maps.check(exe, game, work)
    pack.check(exe, game, work)
    endings.check(exe, game, work)
    intro(exe, game, work)


def scenarios(exe, game, work):
    for file, digest, size, name in (
        ("SCENARIO/ALIEN/ALIEN.SCN", "c7e5418c84e47892e20e2d908e83abd16458de2265607e444b6342c2bddf98b5",
         (554, 446), "alien"),
        ("rome.scn", "48ddc0cd7fe911c0799c7ff41e2b1013a35feb08c5d1c69bfea695fef933e563", (560, 326), "rome"),
        ("WWII.SCN", "6a07d0d1ec777071c986e39496ee68f22305da5fca59220be22287bd52d46615", (524, 266), "wwii"),
    ):
        checked_file(game, file, digest)
        events = (MENU + "\n5400 click 24 55 10\n6100 open " + file +
                  "\n6200 click 28 40 12\n9800 shot 0 scenario.bmp")
        for i in range(5):
            events += f"\n{11000 + 7500*i} key 0 13"
        if name in ("rome", "alien"):
            events += "\n48500 key 0 13\n56000 key 0 13\n75000 shot 0 scenario_map.bmp\n77000 end"
            screens = {"scenario_map": (640, 480)}
        else:
            events += """
47000 shot 0 defence.bmp
48500 key 0 13
56000 key 0 13
75000 shot 0 spy.bmp
80000 key 0 13
90000 key 0 13
115000 shot 0 front.bmp
120000 save wwii.sav
120850 ctrl 1
121050 key 0 83
121300 ctrl 0
126500 shot 0 war_saved.bmp
128200 key 0 13
136000 end"""
            screens = {"defence": (404, 114), "spy": (465, 323), "front": (640, 480), "war_saved": (320, 106)}
        run, log = run_case(exe, game, work, events, SCREENS | {"scenario": size} | screens)
        if name == "wwii" and ("DIVEBOMB.WAV" not in log.upper() or "[audio] queued" not in log):
            raise AssertionError(f"No battle sound in {run}")
        if name == "alien":
            for resource in ("CITIES.GIF", "RULES.TXT", "EVENTS.TXT", "UNITS.GIF"):
                if f"[scenario] {resource}" not in log:
                    raise AssertionError(f"Missing {resource} in {run}")
        if f"[dialog] open {file}" not in log.replace("\\", "/"):
            raise AssertionError(f"Missing {file} in {run}")
        if name == "wwii":
            war = run / "game/wwii.sav"
            data = war.read_bytes()
            if (len(data) != 154571 or struct.unpack_from("<HH", data, 58) != (396, 99)
                    or "[dialog] save wwii.sav" not in log):
                raise AssertionError(f"Unexpected WWII save in {run}")
        print(f"Scenario {name} passed.")
    return war


def government(exe, game, work, resume, saved):
    events = resume
    checks = SCREENS | {"year": (640, 480)}
    choices = (("ctrl", "O", "options", (500, 341)), ("ctrl", "P", "graphics", (500, 216)),
               ("ctrl", "E", "reports", (500, 341)), ("shift", "T", "tax", (416, 290)),
               ("shift", "H", "palace", (640, 479)), ("shift", "C", "find", (380, 340)),
               ("shift", "R", "revolution", (294, 160)))
    for i, (modifier, key, name, size) in enumerate(choices):
        when = 20000 + 12000*i
        checks[name] = size
        events += (f"\n{when} {modifier} 1\n{when+400} key 0 {ord(key)}\n{when+800} {modifier} 0"
                   f"\n{when+5000} shot 0 {name}.bmp\n{when+6500} key 0 {13 if key == 'R' else 27}")
    events += """
106000 shot 0 revolt.bmp
108000 key 0 13
118000 key 0 13
128000 key 0 13
136000 shot 0 gov.bmp
138000 key 0 13
146000 shot 0 rates.bmp
148000 key 0 13
156000 shot 0 news.bmp
158000 key 0 13
166000 shot 0 map.bmp
167000 end"""
    run_case(exe, game, work, events, checks | {"revolt": (324, 130), "gov": (260, 91),
             "rates": (416, 290), "news": (494, 100), "map": (640, 480)}, saved=saved)
    print("Options, palace, treasury, revolution and government selection passed.")


def retirement(exe, game, work, resume, saved):
    events = resume + """
17000 ctrl 1
17500 key 0 82
18500 ctrl 0
23000 shot 0 retire.bmp
24000 key 0 40
25000 key 0 13
45000 shot 0 over.bmp
50000 key 0 13
64000 shot 0 history.bmp
68000 key 0 13
82000 shot 0 score.bmp
86000 key 0 13
100000 shot 0 hall.bmp
104000 key 0 13
118000 shot 0 back.bmp
120000 end"""
    run, _ = run_case(exe, game, work, events, SCREENS | END | {"retire": (404, 140)}, saved=saved)
    check_end(run)
    print("Voluntary retirement and return to menu passed.")


END = {"over": (616, 459), "history": (616, 415), "score": (616, 415),
       "hall": (616, 415), "back": SCREENS["menu"]}


def check_end(run):
    if ((run / "menu.bmp").read_bytes() != (run / "back.bmp").read_bytes() or
            (run / "game/HALLFAME.DAT").stat().st_size != 432):
        raise AssertionError(f"Incorrect final menu or hall of fame in {run}")


def campaign(exe, game, work, resume, saved):
    events = resume + "".join(f"\n{18000 + i*7500} key 0 13" for i in range(70))
    events += "\n560000 shot 0 growth.bmp"
    for t in range(570000, 1687500, 7500):
        events += f"\n{t} key 0 13"
        if t == 855000:
            events += "\n860000 shot 0 council.bmp"
    events += """
1684600 save field.sav
1685000 ctrl 1
1685500 key 0 83
1686000 ctrl 0
1690000 shot 0 field.bmp
1695000 key 0 13
1700000 end"""
    run, log = run_case(exe, game, work, events, SCREENS | {"year": (640, 480),
                        "growth": (504, 146), "council": (404, 200), "field": (320, 106)},
                        saved=saved, timeout=180)
    later = run / "game/field.sav"
    data = later.read_bytes()
    if ("[dialog] save field.sav" not in log or len(data) != 72113 or
            struct.unpack_from("<Hh", data, 28) != (100, -2020)):
        raise AssertionError(f"Incorrect turn 100 save in {run}")
    automatic = [p for p in (run / "game").glob("*.sav", case_sensitive=False)
                 if p.name.lower() not in {"tutorial.sav", "round.sav", "field.sav"}]
    if len(automatic) != 1 or struct.unpack_from("<Hh", automatic[0].read_bytes(), 28) != (3, -3960):
        raise AssertionError(f"Unexpected automatic save in {run}")
    print("Turn 100 reached through ordinary input. Automatic and manual saves passed.")
    common = resume + """
18000 key 0 13
26000 key 0 13
31000 shot 0 assembly.bmp
34000 key 0 13
42000 key 0 13
47000 shot 0 contact.bmp
50000 key 0 13
58000 key 0 13
63000 shot 0 demand.bmp"""
    start = SCREENS | {"year": (640, 480), "assembly": (404, 200),
                       "contact": (340, 160), "demand": (340, 180)}
    deny = common
    names = ("refuse", "capture", "theft", "loss", "warning", "over", "history", "score", "hall", "back")
    for i, name in enumerate(names):
        deny += f"\n{66000 + i*8000} key 0 13\n{71000 + i*8000} shot 0 {name}.bmp"
    defeat, _ = run_case(exe, game, work, deny + "\n145000 end", start | END | {
        "refuse": (404, 130), "capture": (590, 255), "theft": (376, 86),
        "loss": (524, 130), "warning": SCREENS["notice"]}, saved=later)
    check_end(defeat)
    accept = common + """
64000 key 0 40
66000 key 0 13
71000 shot 0 peace.bmp
74000 key 0 13
79000 shot 0 treaty.bmp
82000 key 0 13
87000 shot 0 relations.bmp
90000 key 0 13
98000 key 0 13
106000 key 0 13
111000 shot 0 live.bmp
113000 end"""
    peace, log = run_case(exe, game, work, accept, start | {
        "peace": (404, 180), "treaty": (404, 146), "relations": (340, 215), "live": (640, 480)}, saved=later)
    for name in ("year.bmp", "contact.bmp", "demand.bmp"):
        if (peace / name).read_bytes() != (defeat / name).read_bytes():
            raise AssertionError(f"Two reloads of turn 100 differ at {name}")
    if (peace / "game/HALLFAME.DAT").exists():
        raise AssertionError("Unexpected end of game after peace")
    print("Two turn 100 reloads, tribute, treaty, defeat and rankings passed.")
    return later


def intro(exe, game, work):
    without_movie = MENU.split("\n2400")[0] + "\n5000 shot 0 cd.bmp\n5200 end"
    screens = {k: SCREENS[k] for k in ("lang", "herald")} | {"cd": SCREENS["menu"]}
    run, log = run_case(exe, game, work, without_movie, screens, disc=True)
    if r"[disc] probe d:\civ2\civ2.exe result=0001" not in log:
        raise AssertionError(f"Data disc not detected in {run}")
    if os.name != "nt":
        print("Opening AVI skipped. The portable host has no AVIFile driver.")
        return
    decoder = os.getenv("WINPORT_FFMPEG") or shutil.which("ffmpeg.exe")
    if not decoder:
        print("Opening AVI skipped. Set WINPORT_FFMPEG to enable this check.")
        return
    events = MENU.split("\n2400")[0] + "\n3550 shot 0 movie.bmp\n11200 shot 0 cd.bmp\n11600 end"
    run, log = run_case(exe, game, work, events,
                        screens | {"movie": (640, 240)},
                        disc=True, decoder=decoder, timeout=120)
    for marker in ("type=73646976 frames=1380 rate=15/1", "type=73647561", "[video] frame=1300 ",
                   "[video] pcm samples=2028600 bytes=4057200 rate=22050"):
        if marker not in log or "[video] decode failure" in log:
            raise AssertionError(f"Missing {marker} or failed movie in {run}")
    print("Original AVI streams and Indeo decode passed.")
