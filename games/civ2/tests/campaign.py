"""Civ2 2.7.8l. Build every branch from this run's menu-created saves."""
import hashlib
import struct

from .smoke import MENU, SCREENS, run_case

LOAD = MENU + """
5400 click 25 55 10
5850 shot 20 select.bmp
6100 open round.sav
6200 click 28 40 12
8000 shot 30 level.bmp
8600 key 0 13"""
GUIDE = LOAD + """
13000 shot 41 guide.bmp
13500 key 0 13
18000 shot 34 map.bmp"""
MAP = (640, 480)
SAVED = (320, 106)
EDITOR = (576, 414)
END = (616, 415)
CITY = 68128
SHIP = 0x28CA
# Inputs are produced by the original serializer in verify.py. Refuse new
# layouts before applying revision-specific offsets, even on the same EXE.
SEEDS = {
    "round": "15711f225bdcdc9a2bba9faebf0660e8f428ab0c53049b50394f73be85131ab0",
    "later": "9255f283a62d6cf373a3712e1bc6dd94915f81c89d4a9e4165d6665b77de699c",
    "field": "9df658e488823799090cb38f5ed0cdaf45500282a134242f12b2cd47d8a497cd",
}


def checked_seed(path, name):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != SEEDS[name]:
        raise ValueError(f"Unexpected serialized {name} save in {path}")
    return data


def production(seed, item, shields):
    """Only edit the stockpile and the signed project ID of Washington."""
    if (len(seed) != 70135 or struct.unpack_from("<Hh", seed, 28) != (2, -3980)
            or struct.unpack_from("<HH", seed, CITY) != (35, 47)
            or seed[CITY+8] != 5 or seed[CITY+57] != 254
            or struct.unpack_from("<H", seed, CITY+28)[0] != 3):
        raise ValueError("Unexpected production record")
    data = bytearray(seed)
    struct.pack_into("<H", data, CITY+28, shields)
    struct.pack_into("<b", data, CITY+57, item)
    return bytes(data)


def ready_ship(data):
    """Start with a real one-piece spacecraft and preserve its owner and state."""
    if len(data) != 70135 or struct.unpack_from("<HhhH6H", data, SHIP) != (
            1, -3533, -3960, 0, 1, 0, 0, 0, 0, 0):
        raise ValueError("Expected a fresh one-piece spacecraft")
    result = bytearray(data)
    struct.pack_into("<6H", result, SHIP+8, 39, 8, 8, 4, 4, 4)
    return bytes(result)


def action(time, key):
    if isinstance(key, tuple):
        command, *args = key
        if command in ("click", "menu", "ship-preview", "window"):
            return [f"{time} " + " ".join(map(str, key))]
        if command == "save":
            return [f"{time} save {args[0]}.sav"] + action(time+850, ("ctrl", 83))
        mods, code = key[:-1], key[-1]
        if not set(mods) <= {"ctrl", "shift"}:
            raise ValueError(key)
        return ([f"{time} {m} 1" for m in mods] + [f"{time+200} key 0 {code}"] +
                [f"{time+450} {m} 0" for m in mods])
    return [f"{time+200} key 0 {key}"]


def sequence(steps, start, period):
    events, screens = [], {}
    for i, (keys, name, size) in enumerate(steps):
        when = start + i * period
        for j, key in enumerate(keys if isinstance(keys, list) else [keys]):
            if key is not None:
                events.extend(action(when + j*850, key))
        if name:
            events.append(f"{when+period-1500} shot 0 {name}.bmp")
            if name in screens:
                raise ValueError(name)
            screens[name] = size
    events.append(f"{start + len(steps)*period} end")
    return "\n".join(events), screens


def extend(exe, game, work, round_save, later, field, war):
    tutorial = checked_seed(round_save, "round")
    seed = checked_seed(later, "later")
    checked_seed(field, "field")

    def play(label, saved, steps, *, period=8000, start=18000, prefix=LOAD, special=False):
        print(f"Campaign case {label}", flush=True)
        events, screens = sequence(steps, start, period)
        folder, log = run_case(exe, game, work, prefix + "\n" + events,
                               SCREENS | {"select": SCREENS["menu"], "level": SAVED} | screens,
                               saved=saved, special=special, timeout=120)
        raw = saved if isinstance(saved, bytes) else saved.read_bytes()
        if "[dialog] open round.sav" not in log or (folder/"game/round.sav").read_bytes() != raw:
            raise AssertionError(f"Expected menu load of the unchanged fixture in {folder}")
        if special:
            if "[special] return CIV2 057:005A ax=0001" not in log:
                raise AssertionError(f"Unconfirmed direct entry in {folder}")
            if "[hit]" in log and "[hit] CIV2 057:1865" not in log:
                raise AssertionError(f"Missing automatic display branch in {folder}")
        return folder

    expanded_city(play, round_save)
    ordinary_cases(play, later, field, round_save)
    editor = editor_cases(play, later, seed)
    conquest(play, editor, tutorial)
    production_cases(play, seed)
    space_cases(play, seed)
    missions(play, tutorial)
    alternate_cases(play, seed, war)
    print("Extended campaign checks passed.")


def ordinary_cases(play, later, field, round_save):
    steps = []
    for n, name, size in ((0, "advance", (500, 266)), (1, "building", (572, 206)),
                          (2, "wonder", (572, 206)), (3, "unit", (628, 286)), (5, "government", (620, 386))):
        steps.extend([(("menu", 8, n), name+"_index", (500, 340) if n == 5 else (560, 356)),
                      (13, name, size), (27, None, None), (27, None, None)])
    play("Civilopedia via enabled menu items", later, steps)
    play("map scales and grid", later, [
        (("ctrl", 90), "largest", MAP), (("ctrl", 88), "smallest", MAP),
        (("shift", 88), "medium", MAP), (("shift", 90), "normal", MAP),
        (90, None, None), (88, None, None), (("ctrl", 71), "grid", MAP),
        (86, None, None), (84, "terrain", (270, 106)), (13, "restored", MAP)])
    play("settler movement tutorial", round_save, [(39, "movement", (404, 126)), (13, "map2", MAP),
         (37, None, None), (38, None, None), (40, "moved", MAP)], prefix=GUIDE, start=21000)
    prefix = LOAD + """
15000 shot 0 year.bmp
18000 key 0 13
26000 key 0 13
34000 key 0 13
42000 key 0 13
50000 key 0 13
58000 key 0 13
64000 key 0 40
66000 key 0 13
74000 key 0 13
82000 key 0 13
87000 shot 0 relations.bmp"""
    for name, steps in (
        ("alliance", [([40, 13], "offer", (340, 180)), (13, "answer", (340, 106)),
                      (13, "return", (340, 215))]),
        ("demand", [([40, 40, 13], "offer", (404, 146)), (13, "answer", (340, 146))]),
        ("exchange", [([40, 40, 40, 13], "offer", (340, 190)),
                      ([40, 13], "answer", (340, 205)), (13, "return", (340, 215))]),
    ):
        play(name, field, steps, prefix=prefix, start=90000)


def editor_cases(play, later, seed):
    # The original game's own editor creates the prerequisite. Do not
    # supply a fabricated cheat flag or a patched live CPU.
    setup = [(("ctrl", 75), "warning", (404, 180)), ([40, 13], "enabled", MAP)]
    catalog = play("enable editor", later, setup + [
        (("save", "editor"), "saved", SAVED), (13, "back", MAP)])
    editor = catalog / "game/editor.sav"
    data = editor.read_bytes()
    if len(data) != len(seed) or {i: a ^ b for i, (a, b) in enumerate(zip(data, seed)) if a != b} != {
            15: 0x80, 20: 0x10}:
        raise AssertionError("Unexpected editor flag changes")
    steps = []
    for i in range(8):
        steps.append((("ctrl", "shift", 49+i), f"editor{i+1}", (576, 487) if i == 2 else EDITOR))
        if i < 7:
            steps.append((27, None, None))
    steps.extend([(("window", "control", "MSControlClass", 35, 12), "trigger", (350, 291)), (13, "killed", (240, 204)),
                  (13, "attacker", (240, 204)), (27, "cancelled", EDITOR), (27, "back", MAP)])
    result = play("all eight editors and kill trigger", editor, steps)
    if (result/"editor8.bmp").read_bytes() != (result/"cancelled.bmp").read_bytes():
        raise AssertionError(f"Unexpected event edit in {result}")

    play("technology icon", editor, [(("ctrl", "shift", 49), "tech", EDITOR),
         (("click", 57, 25, 12), "icon", (418, 368)), (27, "restored", EDITOR), (27, "back", MAP)])
    play("turn trigger and text action", editor, [
         (("ctrl", "shift", 56), "events", EDITOR), (("click", 42, 35, 12), "types", (350, 291)),
         ([40, 40, 13], "turn", (320, 120)), (13, "added", EDITOR),
         (("click", 45, 35, 12), "actions", (350, 366)), (13, "text", (616, 462)),
         (27, None, None), (27, None, None), (27, "back", MAP)])

    advanced = play("advanced technology grant", later, setup + [
        (("ctrl", "shift", 117), "owner", (460, 241)), (13, "tech", (340, 340)),
        (("click", 60, 30, 12), "all", (460, 86)), (13, None, None), (27, "map", MAP),
        (("save", "modern"), "saved", SAVED), (13, None, None),
        (("shift", 112), "units", (500, 340)), (27, None, None), (117, "science", MAP),
        (27, "restored", MAP)])
    data = (advanced/"game/modern.sav").read_bytes()
    if len(data) != len(seed) or data[0x2522:0x252F] != b"\xff"*11 + b"\xfd\x0f":
        raise AssertionError(f"Technology flags missing in {advanced}")
    return editor


def production_cases(play, seed):
    # The city generates three shields. The first wonder costs 200.
    results = {}
    for stock in (196, 197, 198):
        made = stock >= 197
        steps = [(13, "production", (532, 140) if made else MAP)]
        if made:
            steps.append((13, "map", MAP))
        steps.extend([(("save", "result"), "saved", SAVED), (13, None, None),
                      (118, "wonders", END), (27, None, None)])
        run = play(f"Pyramids {stock}", production(seed, -39, stock), steps)
        saved = (run/"game/result.sav").read_bytes()
        got = (struct.unpack_from("<Hh", saved, 28), struct.unpack_from("<h", saved, 0x10a)[0],
               struct.unpack_from("<H", saved, CITY+28)[0])
        if got != ((3, -3960), 4 if made else -1, 0 if made else 199):
            raise AssertionError(f"Bad turn, wonder owner or production at {stock}: {got}")
        results[stock] = (run/"wonders.bmp").read_bytes()
    if results[197] != results[198] or results[196] == results[197]:
        raise AssertionError("Wonder list did not distinguish completion")
    play("Darwin double discovery", production(seed, -57, 397), [
        (13, "built", (532, 140)), (13, "first", (412, 106)), (13, "advance", (500, 286)),
        (13, "research", (320, 340)), (13, "second", (412, 106)),
        (13, "advance2", (500, 266)), (13, "research2", (320, 340)), (13, "back", MAP)])
    play("Apollo program", production(seed, -64, 597), [
        (13, "built", (532, 140)), (13, "apollo", (340, 86)), (13, "back", MAP)])


def space_cases(play, seed):
    for item, stock, size in ((-36, 157, (340, 116)), (-37, 317, (340, 141))):
        play(f"space part {item}", production(seed, item, stock),
             [(13, "built", (532, 140)), (13, "choice", size), (13, "ship", MAP)])
    launchpad = play("space frame", production(seed, -35, 77), [
        (13, "built", (532, 140)), (13, None, None), (None, None, None),
        (None, "structure", MAP), (None, None, None), (13, None, None), (27, None, None),
        (("save", "frame"), "saved", SAVED), (13, "back", MAP)], period=16000)
    full = ready_ship((launchpad/"game/frame.sav").read_bytes())
    launched = play("completed spacecraft", full, [
        (123, "select", (340, 91)), (13, None, None), (13, "ready", MAP),
        (("click", 46, 590, 432), None, None), (13, None, None),
        (("save", "flight"), "saved", SAVED), (13, "back", MAP)], period=15000)
    flight = (launched/"game/flight.sav").read_bytes()
    if struct.unpack_from("<HhhH6H", flight, SHIP) != (3, -3945, -3960, 4, 39, 8, 8, 4, 4, 4):
        raise AssertionError(f"Unexpected flight state or arrival year in {launched}")
    from .verify import check_end
    ending = [(13, None, None)] * 34 + [
        (13, "warning", SCREENS["notice"]), (13, "over", (616, 459)), (13, "history", END),
        (13, "score", END), (13, "hall", END), (13, "continue", (404, 180)), (13, "back", SCREENS["menu"])]
    check_end(play("reload in flight through arrival", flight, ending, period=7200))
    play("automatic ship display", full, [(("ship-preview",), "automatic", MAP),
         (13, "return", MAP)], special=True)


def deployed(seed, kind):
    """Relocate the sole American settler as a test unit east of Kyoto."""
    unit = 67766
    if (len(seed) != 70019 or struct.unpack_from("<HHHBB", seed, unit) != (35, 47, 512, 0, 5)
            or struct.unpack_from("<HHH", seed, 0x3586) != (100, 80, 4000)
            or struct.unpack_from("<HH", seed, 67844+84) != (56, 22)
            or kind not in (22, 47, 48)):
        raise ValueError("Expected tutorial unit, map and city layout")
    data = bytearray(seed)
    # Seven per-civilization maps precede the six-byte world records.
    # The tile index is y*50 + floor(x/2) on this staggered map.
    for tile, flag in ((47*50 + 17, 0), (22*50 + 29, 1)):
        view = 0x3594 + 4*4000 + tile
        pos = 0x3594 + 7*4000 + 6*tile
        if data[view] != 1-flag or data[pos+1] != 1-flag or data[pos] != 2:
            raise ValueError("Expected unstacked grassland tiles")
        data[view] = data[pos+1] = flag
        if flag:
            data[pos+4] |= 0x20
            data[pos+5] = (data[pos+5] & 15) | 0x50
        else:
            data[pos+5] |= 0xf0
    struct.pack_into("<HH", data, unit, 58, 22)
    data[unit+6] = kind
    return bytes(data)


def missions(play, tutorial):
    common = [(37, "envoy", (340, 160)), (13, None, None)]
    spy = common + [(37, "choices", (468, 166))]
    operations = (
        ("embassy", 47, spy + [(13, "embassy", END), (13, None, None)]),
        ("technology theft", 47, spy + [([40, 40, 13], "orders", (468, 162)),
         (13, "report", (412, 106)), (13, "advance", (500, 286)), (13, "result", (468, 162)), (13, None, None)]),
        ("sabotage", 47, spy + [([40, 40, 40, 13], "report", (340, 86)),
         (13, "result", (468, 162)), (13, None, None)]),
        ("capture Kyoto", 22, common + [(37, "capture", (590, 255)), (13, "tech", (340, 340)),
         (13, "advance", (500, 286)), (13, "eliminated", (524, 130)), (13, None, None)]),
        ("trade", 48, common + [(37, "route", (504, 114)), (13, None, None)]),
    )
    choices = None
    for label, kind, steps in operations:
        run = play(label, deployed(tutorial, kind), steps, prefix=GUIDE, start=21000)
        if kind == 47:
            image = (run/"choices.bmp").read_bytes()
            if choices is not None and image != choices:
                raise AssertionError(f"Spy choices changed in {run}")
            choices = image
            if "SPYSOUND.WAV" not in (run/"replay.log").read_text("ascii", errors="replace").upper():
                raise AssertionError(f"No espionage sound in {run}")


def alternate_cases(play, seed, war):
    screens = [MAP, MAP, (600, 211), MAP, MAP, MAP, END, END, END, MAP, END, (340, 86)]
    reports = []
    for i, size in enumerate(screens, 1):
        reports.extend([(111+i, f"f{i}", size), (27, None, None)])
    play("WWII advisor survey after reload", war, reports)
    near_end = bytearray(seed)
    struct.pack_into("<Hh", near_end, 28, 569, 2018)
    from .verify import check_end
    check_end(play("forced retirement year", bytes(near_end), [
        (13, None, None), (13, "notification", (500, 266)), (13, None, None),
        (13, "retire", (524, 130)), (13, "over", (616, 459)), (13, "history", END),
        (13, "score", END), (13, "hall", END), (13, "continue", (404, 180)), (13, "back", SCREENS["menu"])]))


def conquest(play, editor, tutorial):
    # Reach a year past the respawn era. The original editor handles
    # removing the other nations, rebuilding state and writing this save.
    data = bytearray(editor.read_bytes())
    struct.pack_into("<Hh", data, 28, 520, 1950)
    remove = ("shift", 116)
    keys = [13, 13, 13, 13, 27, 27, remove, 13, 13, 13, 13, 27, remove,
            13, 13, remove, 13, 13, remove, 13, 13, remove, 40, 13, 13,
            ("save", "duel"), 13]
    steps = [(k, None, None) for k in keys]
    steps[6] = (remove, "seven", (460, 241))
    steps[21] = (remove, "three", (460, 141))
    steps[25] = (keys[25], "save", SAVED)
    target = play("prepare two surviving cities", bytes(data), steps)
    world = bytearray((target/"game/duel.sav").read_bytes())
    if (len(world) != 69747 or struct.unpack_from("<HH", world, 58) != (0, 2)
            or struct.unpack_from("<HH", world, 67740) != (35, 47)
            or struct.unpack_from("<HH", world, 67824) != (45, 57)
            or world[67748] != 5 or world[67832] != 7):
        raise AssertionError(f"Unexpected duel layout in {target}")
    # Insert a single unstacked unit ahead of both city records.
    unit = bytearray(tutorial[67766:67792])
    unit[6] = 22
    struct.pack_into("<HH", unit, 0, 43, 57)
    world[67740:67740] = unit
    struct.pack_into("<H", world, 58, 1)
    struct.pack_into("<H", world, 34, 0)
    tile = 57*50+21
    pos = 0x3594 + 28000 + tile*6
    if world[pos+1] or world[pos] != 2:
        raise ValueError("Unexpected terrain at the siege origin")
    world[0x3594+16000+tile] = world[pos+1] = 1
    world[pos+4] |= 0x20
    world[pos+5] = 0x54
    from .verify import check_end
    steps = [(39, "envoy", (340, 160)), (13, None, None), (39, "capture", (590, 255)),
             (13, "tech", (340, 340)), (13, "advance", (500, 266)),
             (13, "elimination", (524, 130)), (32, None, None), (32, None, None)]
    steps.extend([(13, None, None)] * 5)
    steps.extend([(13, "history", END), (13, "score", END), (13, "hall", END),
                  (13, "continue", (404, 180)), (13, "back", SCREENS["menu"])])
    check_end(play("last city capture and conquest", bytes(world), steps, period=13500))



def expanded_city(play, original):
    founding = GUIDE + """
20000 key 0 66
23000 shot 43 name.bmp
24000 key 0 13
26500 shot 48 city.bmp
27000 key 0 13
30000 shot 50 first.bmp
32000 key 0 13
35000 shot 0 cityview.bmp"""
    def click(control):
        return ("click", control, 18, 10)

    run = play("city panels and aerial view", original, [
        (click(60), "info", MAP), (click(61), "district", MAP),
        (click(63), "happiness", MAP), (click(62), "rename", (460, 96)),
        (27, "cancel", MAP), (click(56), "buy", (588, 162)), (27, "leave", MAP),
        (click(64), "aerial", (640, 479)), (27, "restored", MAP), (click(55), None, None)],
        prefix=founding, start=36000)
    if len({(run/(n+".bmp")).read_bytes() for n in ("info", "district", "happiness")}) != 3:
        raise AssertionError(f"City panels did not change in {run}")
    for n in ("cancel", "leave", "restored"):
        if (run/(n+".bmp")).read_bytes() != (run/"happiness.bmp").read_bytes():
            raise AssertionError(f"City panel changed after cancelling {n} in {run}")
    for name, orders in (("mining", [("shift", 68), 27, 77] + [13]*5),
                         ("roads and irrigation", [82] + [13]*7 + [73, 13, 13]),
                         ("settler automation", [71, 27, 75] + [13]*7)):
        steps = [(key, None, None) for key in orders]
        if name == "mining":
            steps[0] = (orders[0], "disband", (524, 140))
        steps[-1] = (orders[-1], "after", MAP)
        folder = play(name, original, steps, prefix=GUIDE, start=21000)
        if not any(p.stat().st_size == 70077 for p in (folder/"game").glob("*.sav", case_sensitive=False)):
            raise AssertionError(f"Missing automatic save after {name} in {folder}")
