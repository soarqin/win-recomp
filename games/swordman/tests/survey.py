"""Menu-loaded continuations. No direct calls or writes into live state."""
import hashlib
import struct
from concurrent.futures import ThreadPoolExecutor

from common import replay
from games.swordman.tests.verify import BATTLE_MENU, load

CAMP = "GD00.GSF"
BATTLE = "GAMEDATA.GCF"
UNIT = 604
ROSTER = 3896
MASK = bytes(x ^ 0xA5 for x in range(256))
ENTER, ESC, LEFT, UP, RIGHT, DOWN = 13, 27, 37, 38, 39, 40
KEYS = dict(A=ENTER, B=ESC, L=LEFT, U=UP, R=RIGHT, D=DOWN)
ATTACK = [(190, ENTER), (216, ENTER), (242, ENTER), (268, ENTER)]

# SHA-256 of fresh outputs from the port, never the player's files.
SOURCES = {
    "camp": "170b56f455c30dfbf9c780a38f7a22f804d14c6b9f1d2b598fd14e123e1b3dfc",
    0: "83274271b288cd27260b874f3d72131816d9256dc1f1149572c05a9d77e2031a",
    23: "59dd110d845d66245e237e2802a2a09ac294df4de94c4f5be6fbcf9a11d2d23e",
    31: "1c96134f042cc0f961948393f67f0522b06e9aaf646cf870a3fd7ef111f10b2a",
    34: "c3c3d1bcb509fe048b0d58935ed555bd319d618424a023942e1bed598a276b18",
    35: "449f90e7cdff536662f2f14913000279d87b776078bfb8f707c1044882b8fa45",
}


def checked(path, revision, size):
    data = path.read_bytes()
    if len(data) != size or hashlib.sha256(data).hexdigest() != SOURCES[revision]:
        raise AssertionError(f"Unexpected serializer output for {revision}: {path}")
    return bytearray(data)


def prepare(suite, name, data):
    path = replay.directory(suite.work, "prepared-") / name
    path.write_bytes(data)
    return path


def camp_input(suite, source, index, *, first_visit=False):
    data = checked(source, "camp", 3898)
    state = data[26:].translate(MASK)
    if struct.unpack_from("<6i", state) != (30, 14, 7, -1, 29, 29) or not 0 <= index <= 28:
        raise ValueError("Expected the chapter 29 camp record and an earlier camp")
    struct.pack_into("<i", data, 0, index)
    struct.pack_into("<i", state, 0, index + 1)
    struct.pack_into("<ii", state, 16, index, index)
    if first_visit:
        if index != 7 or struct.unpack_from("<ii", state, 348) != (13, 1):
            raise ValueError("Unexpected RPG07 visit state")
        struct.pack_into("<i", state, 352, 0)
    return prepare(suite, CAMP, data[:26] + state.translate(MASK))


def battle_state(source, stage, count, size):
    data = checked(source, stage, size).translate(MASK)
    if struct.unpack_from("<i4xii", data) != (count, stage, 1) or len(data) < ROSTER + count * UNIT:
        raise ValueError(f"Unexpected deployment for stage {stage}")
    return data


def change(state, index, offset, before, after):
    if not 0 <= index < struct.unpack_from("<I", state)[0]:
        raise ValueError("Invalid unit index")
    pos = ROSTER + UNIT * index + offset
    fmt = "<" + "H" * len(before)
    if len(before) != len(after) or struct.unpack_from(fmt, state, pos) != before:
        raise ValueError(f"Unexpected unit {index} at {offset}")
    struct.pack_into(fmt, state, pos, *after)


def keys(seq, start, step=12):
    return [(start + i * step, KEYS[key]) for i, key in enumerate(seq) if key != "."]


def advance(start, stop, step):
    return [(tick, ESC) for tick in range(start, stop, step)]


def save_at(t):
    return [(t, RIGHT, 25), (t+35, ENTER), (t+65, ENTER), (t+80, ENTER), (t+135, ENTER)]


def end_turn(t):
    return [(t, RIGHT, 25), (t+35, ENTER), (t+50, LEFT), (t+65, ENTER), (t+110, ENTER)]


def event(stage):
    return rf"STAGE\STAGE{stage:02d}\EVENT_{stage:02d}.COD ok"


def route(suite, name, actions, frames, expected, record=None, *, prepared=True):
    if prepared and record is None:
        raise ValueError("Prepared routes must load a save")
    shots = [(tick, f"shot f{tick}") for tick in frames]
    inputs = sorted([*actions, *shots], key=lambda e: e[0])
    inputs.append((inputs[-1][0] + 12, "end"))
    return suite.run(name, inputs, {f"f{tick}": value for tick, value in frames.items()},
                     expected, [record] if record else [], prepared=prepared)


def resume(suite, name, stage, state, actions, frames, expected=()):
    record = prepare(suite, BATTLE, state.translate(MASK))
    return route(suite, name, [*BATTLE_MENU, *actions], frames,
                 ["read GAMEDATA.GCF ok", event(stage), *expected], record)


def opening(suite):
    start = route(suite, "prologue", [(100, ENTER), (145, ESC), *advance(205, 1550, 15), *save_at(1590)],
                  {1699: "AE85F4AA", 1790: "83C97207"}, [event(0), "write GAMEDATA.GCF ok"], prepared=False)
    state = battle_state(start / "game" / BATTLE, 0, 7, 8138)
    # Keep every enemy alive. The attack, counterattacks and ally AI resolve the fight.
    for i, (old, new) in enumerate(zip(((6, 7), (8, 8), (7, 8), (8, 11)),
                                       ((21, 9), (20, 10), (22, 10), (21, 11))), 1):
        change(state, i, 158, old, new)
        change(state, i, 18, (89,), (1,))
    resume(suite, "victory", 0, state, [*ATTACK, *advance(520, 7520, 11)],
           {1700: "5A50F775", 3080: "E0BC186F", 5100: "D4DB6CD0", 7540: "0DB9E4C9"},
           [r"MOVIE\MOVIE_17.MOV", r"RPG\RPG00\EVENT_00.COD ok"])


def combat(suite, source, original):
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = (pool.submit(ordinary_battle, suite, original), pool.submit(bonus_victory, suite, source),
                pool.submit(commands, suite, source), pool.submit(targeting, suite, source))
        damage(suite, source)
        for job in jobs:
            job.result()


def damage(suite, source):
    state = battle_state(source, 35, 87, 56458)
    change(state, 13, 158, (19, 67), (20, 77))
    fought = resume(suite, "damage", 35, state, [*ATTACK, *end_turn(690), *save_at(2100)],
                    {333: "2D7D26C4", 428: "5A4EDF03", 2040: "0A0776E6", 2280: "A83F5A88"},
                    ["write GAMEDATA.GCF ok"])
    output = fought / "game" / BATTLE
    after = output.read_bytes().translate(MASK)
    if len(after) != len(state) or struct.unpack_from("<4i", after) != (87, 1, 35, 2):
        raise AssertionError("Wrong battle or turn after counterattack")
    for i, hp, active in ((0, 772, 1), (1, 496, 1), (13, 2540, 0)):
        pos = ROSTER + UNIT * i
        if struct.unpack_from("<H6xH", after, pos + 10) != (active, hp):
            raise AssertionError(f"Wrong turn ownership or HP for unit {i}")
    route(suite, "damage-reload", [*BATTLE_MENU, (220, 112)], {190: "A01ADB0C", 260: "0849DFAF"},
          ["read GAMEDATA.GCF ok", event(35)], output)
    resume(suite, "spell", 35, state, keys("AALAAUA", 190, 26),
           {333: "FB2E8BF3", 430: "31536131", 625: "5A7E586D"}, [r"MAGIC\MAGIC020\M20.SAF ok"])
    change(state, 0, 18, (1113,), (1,))
    resume(suite, "defeat", 35, state, [*ATTACK, *advance(620, 1870, 20)],
           {720: "48041F13", 990: "8B1D3F19", 1980: "C645D1CD"},
           [r"MISC\GAMEOVER.SAF ok", r"[movie] 1303 MOVIE\TITLE.MOV"])
    boss = battle_state(source, 35, 87, 56458)
    change(boss, 10, 158, (20, 29), (20, 77))
    change(boss, 10, 18, (45000,), (1,))
    resume(suite, "reinforcements", 35, boss, [*ATTACK, *advance(540, 1920, 18)],
           {990: "B56FE56C", 1980: "12B7E1D1"})


# Paths from each inn to the town exit. Directions use the original map grid.
TOWNS = {
    3: (2, "UUUURURRRRRRRUUU", "LLDDDDDDDDDLDLDLDDLDDDLDDLDDDLLLLLLLLL"),
    4: (4, "UUUURURRRRRRRUUU", "LLDDDDDDDDDLDLDLDDLDDDLDDLDDDLLLLLLLLL"),
    6: (6, "DDDRDDRRR", "DDDDDLLLLLUULUUULLLLLLLLDLLDLDLLLDLLLL"),
    7: (8, "DDRDDRRR", "DDDDDLLLLLUULUUULLLLLLLLDLLDLDLLLDLLLL"),
    9: (10, "DDRDDRRR", "DDDDDLLLLLUULUUULLLLLLLLDLLDLDLLLDLLLL"),
    10: (12, "L"*12, "DLDLLLLLUUULLLLLLLLLLLLL"),
    11: (14, "L"*12, "DLDLLLLLUUULLLLLLLLLLLLL"),
    13: (16, "L"*12, "DLDLLLLLUUULLLLLLLLLLLLL"),
    15: (18, "RRRRRDDDDRD", "RDRDDDRDRRRRRRURRRRRRDRDRR"),
    16: (20, "RRRRRDDDDRD", "RDRDDDRDRRRRRRURRRRRRDRDRR"),
    19: (22, "RRRRRDDDDRD", "RDRDDDRDRRRRRRURRRRRRDRDRR"),
    22: (24, "RRRRRDDDDRD", "RDRDDDRDRRRRRRURRRRRRDRDRR"),
}
SCENES = (
    "1844F7AE", "EA59C142", "045C1235", "B2291DCE", "8ACCAC48", "F1B9B82B", "C28C6D14",
    "E5AEA5C7", "734F4C6F", "F03F77E3", "6B4890A0", "63B651F9", "222CF0A6", "59D98EC3",
    "B7B1A09A", "B8E101B7", "C75DB249", "C18FD320", "4274D97A", "DC1B9569", "B73E8A3F",
    "1FAB1A7E", "17CC620D", "A4A03229", "51FD3F37", "159DD506", "A553F67C", "A4AB4FC3", "80AD36A5",
)
DEPART = [*load(0)[:-1], (310, ESC), (355, LEFT), (372, ENTER)]


def chapter(suite, source, index, alternate=False):
    record = camp_input(suite, source, index)
    actions = DEPART.copy()
    wanted = ["[file] 254 read GD00.GSF ok", rf"CAMP\SCRIPT\CAMP{index:02d}.DAT ok"]
    stage, tick, frame = index + 1, 654, SCENES[index]
    if index == 0:
        actions += keys("RRRRRRRRUUURUURUUURUURURURUUUUUUUUURRU", 505) + advance(1100, 1610, 14)
        tick = 1650
    if index in TOWNS:
        town, inn_path, town_path = TOWNS[index]
        wanted.extend(rf"RPG\RPG{n:02d}\EVENT_{n:02d}.COD ok" for n in (town, town-1))
        actions += keys(inn_path, 505) + keys(town_path, 840) + [(1390, ENTER)] + advance(1500, 2150, 15)
        tick = 2110
    if index == 7:
        actions += [(2180, ENTER), *advance(2300, 4700, 15), *keys("DDDDDLLLLLUUULUULLUUUUA", 4800),
                    *advance(5140, 6700, 12)]
        wanted.append(r"RPG\RPG26\EVENT_26.COD ok")
        tick = 6750
    if index == 22:
        actions += keys("A" if alternate else "DA", 2180, 22) + advance(2300, 4700, 15) + save_at(4800)
        tick = 4770
        if alternate:
            stage, frame = 24, "CE59DD47"
        wanted.append("write GAMEDATA.GCF ok")
    if index == 14:
        actions += advance(525, 5100, 12) + save_at(5180)
        tick, frame = 5125, "2A727C43"
        wanted.append("write GAMEDATA.GCF ok")
    frames = {tick: frame}
    # Wait for the player phase before handing the turn to the map's scripted units.
    if index in (10, 15, 18):
        start, result = {
            10: (5850, {6350: "53666D37", 8550: "3E2DF976"}),
            15: (7200, {7700: "0B49B64D", 9900: "14D5E6F8"}),
            18: (3200, {3700: "708BB159", 5900: "31510BBC"}),
        }[index]
        actions += advance(2200 if index in TOWNS else 525, start, 13) + end_turn(start + 90)
        actions += advance(start + 235, start + 2650, 18)
        frames.update(result)
    run = route(suite, "fork24" if alternate else f"chapter{stage:02d}", actions, frames,
                [*wanted, event(stage)], record)
    return run / "game" / BATTLE


def shops(suite, source):
    record = camp_input(suite, source, 0)
    for shop, walk, commands, start, tick, frame in (
        (8, "R"*15 + "U", "ALAA", 880, 1110, "D7275A99"),
        (7, "RRRRRRRUUUUUUUUULUL", "RAALA", 880, 960, "576E1208"),
        (6, "RRRRRRRRUUURUURUUURUURURUUUUUUUULLULULULUUUU", "AAA", 1240, 1285, "AED627F1"),
    ):
        route(suite, f"shop{shop}", [*DEPART, *keys(walk, 505), *keys(commands, start, 35)],
              {tick: frame}, ["[file] 254 read GD00.GSF ok", rf"SHOP\SHOP{shop:02d}.SAF ok"], record)


def deadline(suite, source, turn):
    state = battle_state(source, 23, 59, 39630)
    struct.pack_into("<I", state, 12, turn)
    lost = turn == 33
    result = resume(suite, f"deadline{turn}", 23, state, [*end_turn(195), *advance(355, 1720, 13)],
                    {1100: "B8464085" if lost else "BA4EADBB", 1730: "C645D1CD" if lost else "686702B2"})
    if (r"GAMEOVER.SAF" in (result / "replay.log").read_text()) != lost:
        raise AssertionError("Stage 23 turn event fired at an unexpected boundary")


def finale(suite, source, turn):
    state = battle_state(source, 34, 104, 66726)
    change(state, 12, 158, (17, 20), (16, 46))
    change(state, 12, 18, (50000,), (1,))
    struct.pack_into("<I", state, 12, turn)
    bonus = turn <= 35
    result = resume(suite, f"finale{turn}", 34, state, [*ATTACK, *advance(459, 6260, 11)],
                    {330: "77B86501", 5480: "FC96F4A0", 6350: "28BB46E9" if bonus else "C645D1CD"},
                    [rf"MOVIE\MOVIE_{n:02d}.MOV" for n in (8, 6, 11, 12, 15, 16, 14)])
    log = (result / "replay.log").read_text()
    if (event(35) in log) != bonus or log.count(r"MOVIE\TITLE.MOV") != (1 if bonus else 2):
        raise AssertionError(f"Unexpected finale on turn {turn}")


def inventory_cases(suite, records):
    for slot, name, actions, frames in (
        (0, "compare-item", [(316, ENTER), (372, RIGHT), (400, 32, 55)], {430: "E7A41BD7", 465: "26EFFC17"}),
        (0, "unequip", [(316, ENTER), (400, 9), *keys("ADAA", 428, 28)], {465: "7D5A6869", 555: "8F58EDCB"}),
        (0, "abilities", keys("DDARAA", 316, 28), {507: "B24E30C7"}),
        (1, "recipe", [*keys("DA", 316, 28), (400, ENTER), *keys("DDDDDAAA", 456, 28),
                       *keys("LA", 730, 25)], {690: "0FFD1F2B", 875: "C0A9C344", 1098: "AEB927E7"}),
        (0, "switch-member", [*keys("DDDAAA", 316, 28), *keys("DDRRRAA", 575, 25)], {875: "DC9C4925"}),
    ):
        expected = ["[file] 254 read GD00.GSF ok"]
        if name == "recipe":
            expected.append(r"MOVIE\FORGEITE.MOV")
        route(suite, name, [*load(0)[:-1], *actions], frames, expected, records[slot], prepared=False)
    market = [*DEPART, *keys(TOWNS[7][1], 505), *keys("DDDDDLLDLLDDLLDLLLL", 840), *advance(1150, 2150, 15)]
    expected = ["[file] 254 read GD00.GSF ok", r"RPG\RPG07\EVENT_07.COD ok"]
    route(suite, "market", market, {2110: "2D21C22D"}, [*expected, r"MISC\ITEM_MB.SAF ok"],
          camp_input(suite, records[1], 7))
    route(suite, "first-visit", market, {1300: "269E498D", 1860: "9C64D918"},
          [*expected, r"[music] 1101 MUSIC\MUSIC_41.MP3"], camp_input(suite, records[1], 7, first_visit=True))


def ending31(suite, record):
    start = route(suite, "ice", [*DEPART, *advance(525, 4300, 12), *save_at(4350)],
                  {4230: "32AD6239", 4440: "2F5AAC2D"},
                  ["[file] 254 read GD00.GSF ok", event(31), "write GAMEDATA.GCF ok"], record, prepared=False)
    for branch in (1, 3):
        state = battle_state(start / "game" / BATTLE, 31, 60, 40164)
        # Switch the active form of the same boss. Preserve both unit IDs and their event tables.
        change(state, 51, 8, (1,), (2,))
        change(state, 51, 18, (20000,), (1,))
        change(state, 52, 8, (2,), (1,))
        change(state, 52, 18, (20000,), (1,))
        change(state, 52, 88, (999,), (300,))
        change(state, 52, 158, (12, 25), (13 if branch == 1 else 12, 44 if branch == 1 else 45))
        struct.pack_into("<I", state, 76, branch)
        if branch == 1:
            # Select the weapon already present in inventory slot eight.
            if struct.unpack_from("<H", state, ROSTER + 54)[0] != 14:
                raise AssertionError("Missing second weapon")
            change(state, 0, 32, (13,), (14,))
            resume(suite, "ice-camp", 31, state, [*ATTACK, *advance(560, 2860, 11)],
                   {1550: "15B30F97", 2840: "5632608C"}, [r"CAMP\SCRIPT\CAMP31.DAT ok"])
        else:
            resume(suite, "ice-ending", 31, state, [*keys("LDAAAA", 190, 26), *advance(560, 9650, 11)],
                   {1550: "B420C382", 5350: "395338E5", 9600: "C645D1CD"},
                   [*(rf"MOVIE\MOVIE_{n:02d}.MOV" for n in (6, 9, 10, 13)), r"[movie] 8798 MOVIE\TITLE.MOV"])


def bonus_victory(suite, source):
    state = battle_state(source, 35, 87, 56458)
    # One split boss down. Enter the second fight through the normal battle menu.
    change(state, 10, 8, (1, 1), (2, 0))
    change(state, 10, 18, (45000,), (1,))
    change(state, 11, 8, (2,), (1,))
    change(state, 11, 18, (55000,), (1,))
    change(state, 11, 158, (18, 30), (20, 77))
    struct.pack_into("<I", state, 76, 1)
    actions = sorted([*ATTACK, *advance(459, 1520, 11), (1075, "ack-victory")], key=lambda e: e[0])
    resume(suite, "bonus-ending", 35, state, actions, {334: "549AB443", 936: "C9E5DE08", 1120: "C645D1CD"},
           ["[victory] 1075 dialog 1 OK", "[victory] 1075 dialog 2 OK", r"[movie] 1077 MOVIE\TITLE.MOV"])


def commands(suite, source):
    state = battle_state(source, 35, 87, 56458)
    change(state, 13, 158, (19, 67), (20, 77))
    for name, seq, extra, frames in (
        ("equipment-detail", "AARARRA", [(460, 32, 50)], {482: "05B1FD53", 590: "5DEF959B"}),
        ("change-weapon", "AARARRAA", [], {425: "ACAEBC66", 496: "2702AD70"}),
        ("give-range", "AARARADADLA", [], {499: "B6FF8B62", 560: "33F6A633"}),
        ("discard", "AARALAAALALA", [], {499: "A36B14E3", 669: "1EDCB554"}),
        ("inspect", "AALLAA", [], {344: "C099D7B0", 453: "2029140E"}),
        ("orders-right", "AARRAA", [], {344: "6FDCD316", 453: "6B4EEA38"}),
        ("summon", "AARAAAAA", [], {319: "B5660DEA", 453: "EF5190F3", 584: "B1DA73AB"}),
        ("spell-turn", "AALAAUA", end_turn(690), {990: "4B37BA76", 1980: "39E21033"}),
    ):
        resume(suite, name, 35, state, [*keys(seq, 190, 26), *extra], frames)
    change(state, 13, 158, (20, 77), (19, 80))
    for name, seq, frame in (("area", "DDAALADAA", "0A6EA888"), ("line", "DDAALAAA", "C9AE4F63"),
                             ("strike", "DDAALADDAA", "C92F3355")):
        resume(suite, name, 35, state, keys(seq, 190, 26), {558: frame})
    adjacent = battle_state(source, 35, 87, 56458)
    change(adjacent, 1, 158, (19, 79), (19, 78))
    resume(suite, "give", 35, adjacent, keys("AARARADAA", 190, 26),
           {475: "84B61E5C", 520: "B1C8F3B4"})
    resume(suite, "give-cancel", 35, adjacent, keys("AARARADAB", 190, 26), {510: "97622C43"})


def targeting(suite, source):
    state = battle_state(source, 35, 87, 56458)
    change(state, 13, 158, (19, 67), (20, 77))
    for name, seq, tick, frame in (
        ("cancel-move", "AB", 430, "58A4F1F7"),
        ("cancel-order", "AAB", 430, "72BB93F8"),
        ("cancel-spell", "AALADAB", 430, "632FD378"),
        ("cancel-attack", "AAAB", 430, "EED13B7F"),
        ("partner", "LDAALAAA", 491, "B3E180A3"),
    ):
        resume(suite, name, 35, state, keys(seq, 190, 26), {tick: frame})
    change(state, 0, 18, (1113,), (700,))
    resume(suite, "medicine", 35, state, keys("AARAADAAB", 190, 26), {563: "AC713E86"})
    resume(suite, "cancel-item", 35, state, keys("AARAADAB", 190, 26), {563: "15D930AD"})
    resume(suite, "item-movie", 35, state, keys("AARAADDAA", 190, 26), {1050: "275F1C13"},
           [r"MAGIC\MAGIC071\M71.SAF ok", r"[movie] 441 MAGIC\MAGIC071\M71.MOV"])


def ordinary_battle(suite, original):
    for name, seq, frames in (
        ("mission", "AARRAA", {357: "85E821AE", 425: "F9694922"}),
        ("music", "ARAARAA.LA", {391: "22A3241D", 505: "53F9293C"}),
        ("effects", "ARARAA.AA", {425: "71F3C927", 555: "35155BBA"}),
        ("reload", "AARAA", {445: "7BE8E149", 485: "77ACD477"}),
    ):
        extra = [(448, 122)] if name == "reload" else []
        expected = ["[file] 133 read GAMEDATA.GCF ok", event(35)]
        if name == "reload":
            expected.append("[file] 335 read GAMEDATA.GCF ok")
        route(suite, name, [*BATTLE_MENU, (190, RIGHT, 25), *keys(seq, 225, 26), *extra],
              frames, expected, original, prepared=False)
    route(suite, "field-loss", [*BATTLE_MENU, *end_turn(190), (1450, ENTER), *keys("UUUUU", 1470, 8),
                                *keys("AAAA", 1560, 73), *end_turn(2270), *advance(3950, 5470, 20)],
          {1660: "D5A9BD5C", 1930: "F7A89FAC", 3900: "35AE72BA", 4400: "125E07C7", 4930: "C645D1CD"},
          ["read GAMEDATA.GCF ok", event(35), r"MISC\GAMEOVER.SAF ok", r"[movie] 4633 MOVIE\TITLE.MOV"],
          original, prepared=False)


def campaign(suite, records):
    with ThreadPoolExecutor(max_workers=4) as pool:
        last = pool.submit(route, suite, "endgame", [*DEPART, *advance(525, 5100, 12), *save_at(5180)],
                           {5125: "70F637A9"}, ["[file] 254 read GD00.GSF ok", event(34), "write GAMEDATA.GCF ok"],
                           records[0], prepared=False)
        chapters = [pool.submit(chapter, suite, records[1], i) for i in range(len(SCENES))]
        fork = pool.submit(chapter, suite, records[1], 22, True)
        jobs = [pool.submit(shops, suite, records[1]), pool.submit(ending31, suite, records[2]),
                pool.submit(inventory_cases, suite, records)]
        for turn in (34, 35, 36):
            jobs.append(pool.submit(finale, suite, last.result() / "game" / BATTLE, turn))
        for turn in (32, 33, 34):
            jobs.append(pool.submit(deadline, suite, chapters[22].result(), turn))
        for job in [*chapters, *jobs]:
            job.result()
        for stage, path, key, frame in ((15, chapters[14].result(), 112, "2AA931B7"),
                                         (24, fork.result(), 113, "1E441399")):
            route(suite, f"mid{stage}", [*BATTLE_MENU, (222, key)], {260: frame},
                  ["read GAMEDATA.GCF ok", event(stage)], path)
        route(suite, "treasure", [*BATTLE_MENU, *keys("AUUURA", 190, 15), *keys("RRAAA", 390, 20)],
              {462: "52AAA957", 663: "4157889E"}, ["read GAMEDATA.GCF ok", event(15)],
              chapters[14].result())
