"""Regression cases selected from the council and campaign save survey."""
import struct
from concurrent.futures import ThreadPoolExecutor

from common.tests.pe_suite import check_save
from games.sango1.tests.saves import prepare
from games.sango2.tests.smoke import OPENING, SIZE

LOAD = [*OPENING, (400, 408, 195), (560, 329, 119), (627, 287, 394)]
FIELD = [*LOAD, (785, 217, 367), (845, 222, 413)]
READ = r"[file] 631 read SAVES\SANGO01.SAV ok"
LAYOUT = [(464, 850, 19), (27664, 178, 60), (53392, 287, 398)]
PANELS = [
    (123, "auto", {"panel": "8EDC9249", "choice": "E26CC0C9", "next": "95749F21", "back": "95749F21"}),
    (150, "reward", {"panel": "3FC70925", "choice": "7EBEAAF1", "next": "968CEAE9", "back": "968CEAE9"}),
    (178, "search", {"panel": "B9BD0481", "choice": "94CD860D", "next": "BA28AE7D", "ack": "D8EE2069", "after": "5087E47D", "saved": "23A57531"}),
    (205, "develop", {"panel": "65A037B1", "choice": "ABF73345", "next": "CBEDD205", "ack": "CBEDD205", "back": "9D35C915", "after": "9D35C915", "saved": "313D4579"}),
    (229, "equipment", {"panel": "DF3A6915", "choice": "32060BE1", "next": "527F7769", "back": "49B65211"}),
    (259, "officer", {"panel": "8DE4E24D", "choice": "2430EA1D", "next": "F83C5D09", "back": "BB417DAD"}),
    (285, "map", {"panel": "9DBC6E11", "choice": "3985223D", "next": "663E5F1D", "back": "8686DFAD"}),
    (338, "slots", {"panel": "5412B5A5", "choice": "B7C01B2D", "next": "A08902C5", "back": "E6FF3B1D"}),
]
CHANGES = {
    "search": ("26c27ee6f081a53f529da3cf718499dc6a8a1c03039fa61758feb59d25ab37aa",
               {"list": "D364E549", "council": "19AF4FD1", "third": "23A57531"}),
    "develop": ("675571c5eca9985f5046dfcb051ecd2661ba698cf1e7271be72213ba598fc4f8",
               {"list": "D364E549", "council": "7EDEAA99", "third": "313D4579"}),
}


def council(suite, source, case):
    y, name, frames = case
    x, row = 220, 67
    actions = [*LOAD, (821, x, y), (928, "shot panel"), (950, 54, row),
               (1060, "shot choice"), (1090, 320, 410), (1200, "shot next")]
    if name not in CHANGES:
        suite.run(name, [*actions, (1300, 320, 410, 3), (1390, "shot back"), (1420, "end")],
                  frames, [READ], source)
        return
    actions.extend([(1300, 320, 410), (1390, "shot ack")])
    if name == "search":
        actions.extend([(1420, 310, 410), (1540, 300, 413), (1660, 300, 413), (1780, 300, 410),
                        (1900, 320, 410, 3), (2000, 320, 410, 3), (2100, "shot after")])
        tick = 2210
    else:
        actions.extend([(1420, 320, 410, 3), (1510, "shot back"), (1550, 320, 410, 3), (1630, "shot after")])
        tick = 1710
    actions.extend([(tick, 222, 313), (tick + 100, 329, 145), (tick + 190, 287, 394),
                    (tick + 310, "shot saved"), (tick + 340, "end")])
    folder = suite.run(name, actions, frames, [READ, r"write SAVES\SANGO02.SAV ok"], source)
    digest, restored = CHANGES[name]
    save = check_save(folder / "SAVES/SANGO02.SAV", SIZE, digest)
    old, new = source.read_bytes(), save.read_bytes()
    if name == "develop":
        delta = [struct.unpack_from("<I", new, p)[0] - struct.unpack_from("<I", old, p)[0]
                 for p in (0x72E4, 0x72E8)]
        if delta != [6674, 41]:
            raise AssertionError("Development did not change population and defense")
    if (old[0x24462], new[0x24462]) != (0, 1):
        raise AssertionError("Officer action not recorded")
    third_slot(suite, name, save, restored)


def third_slot(suite, name, save, frames):
    actions = [*OPENING, (400, 408, 195), (515, "shot list"), (560, 329, 145), (627, 287, 394),
               (800, "shot council"), (850, 222, 313), (933, 329, 171), (990, 287, 394),
               (1068, "shot third"), (1090, "end")]
    data = suite.run("reload-" + name, actions, frames,
                     [r"[file] 631 read SAVES\SANGO02.SAV ok", r"[file] 994 write SAVES\SANGO03.SAV ok"], save)
    if (data / "SAVES/SANGO03.SAV").read_bytes() != save.read_bytes():
        raise AssertionError(f"Unstable second load for {name}")


OUTCOMES = {
    "one": {"map": "E54394B1", "later": "A4623EDD"},
    "two": {"map": "E54394B1", "later": "C5BB2991"},
    "win": {"unified": "7EF24835", "date": "268007FD", "first": "D3B124A9", "last": "F7755105", "after": "B741B2C5", "movie": "E3005E65", "staff": "2EDE56E9"},
    "loss": {"lost": "2BB77CFD", "movie": "DA8A2475", "back": "ACDD6DA5", "menu": "D7D9D8F9"},
    279: {"january": "F075E3D5", "june": "F30851FD", "august": "678B7BD5"},
    280: {"january": "1EB922DD", "june": "2835EC95", "august": "39D3F89D"},
    281: {"january": "52494BD1", "june": "C71A32B9", "august": "079F4E41"},
}


def outcome(suite, source, digest, variant, decoder):
    save = prepare(suite.work, source, SIZE, digest, b"\x00\x00\x02\x00", LAYOUT, variant)
    expected = [READ]
    if variant == "win":
        end = [(1100, "shot unified"), (1120, 310, 410), (1220, "shot date"), (1310, 310, 409),
               (1490, "shot first"), (2030, "shot last"), (2350, "shot after"),
               (3040, "shot movie"), (4020, "shot staff"), (4110, "end")]
        expected.extend(["[movie] END open 2822 PCM 1487625 7D5EC035",
                         "[movie] END closed 1012/1012 at 3834"])
    elif variant == "loss":
        end = [(1060, "shot lost"), (1120, 310, 410), (1180, "shot movie"),
               (1400, "shot back"), (1550, "down 27"), (1560, "up 27"), (1820, "shot menu"), (1850, "end")]
        expected.extend(["[movie] GAMEOVER open 1124 PCM 179332 D2C409DC",
                         "[movie] GAMEOVER closed 122/122 at 1247",
                         "[movie] START closed 209/1417 at 1552"])
    elif variant in ("one", "two"):
        end = [(1100, "shot map"), (1530, "shot later"), (1590, "end")]
    else:
        end = [(1060, "shot january"), (2260, "shot june"), (2960, "shot august"), (3140, "end")]
    name = f"prepared-{variant}"
    folder = suite.run(name, [*FIELD, *end], OUTCOMES[variant], expected, save, prepared=True, decoder=decoder)
    if (folder / "SAVES/SANGO01.SAV").read_bytes() != save.read_bytes():
        raise AssertionError(f"Unexpected write during {name}")


def check(suite, source, digest, decoder):
    suite.run("config", [*OPENING, (400, 235, 225), (540, "shot options"), (600, 277, 230),
                         (688, "shot settings"), (710, 441, 404, 3), (882, "shot back"), (950, "end")],
              {"options": "92FC3855", "settings": "428135B5", "back": "57385DCD"})
    suite.run("idle", [*OPENING, (490, "shot title"), (1740, "shot wait"), (3380, "shot demo"), (3670, "end")],
              {"title": "24A4846D", "wait": "24A4846D", "demo": "DFBE2055"}, ["[movie] START closed 1417/1417 at 3557"], decoder=decoder)
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(council, suite, source, case) for case in PANELS]
        jobs.extend(pool.submit(outcome, suite, source, digest, key, decoder) for key in OUTCOMES)
        jobs.extend(pool.submit(era, suite, case) for case in ERAS)
        for job in jobs:
            job.result()


# Year, menu row, original slot digest, exact first reload changes, checkpoints.
ERAS = [
    (201, 227, "5a6a11e97c3fd355a8e7cad5220414b6b28920de364c5f11ae971ae6c868a0f6",
     [(0x8316, 2, -1), (0x845E, 33, 32)],
     {"options": "52A3B5A1", "confirm": "82FDF361", "start": "58874D65", "saved": "5E502835"},
     {"list": "DD2498F9", "restored": "C9F26F05", "saved": "5E502835", "january": "5B872AED", "february": "92483C75"},
     {"list": "CC1AAE55", "council": "C9F26F05", "third": "5E502835"}),
    (209, 263, "8e8317b4a5e18525a9ae0601422483f0d0158346bf672c1845250234dd39c5f0",
     [(0x18F8, 37, -1), (0x85DE, 6, -1)],
     {"options": "12BA8035", "confirm": "63D536B5", "start": "429AA331", "saved": "95DBE8A9"},
     {"list": "A13134A1", "restored": "7D0081A9", "saved": "95DBE8A9", "january": "80ADB251", "february": "2CCD8489"},
     {"list": "03DCFE91", "council": "7D0081A9", "third": "95DBE8A9"}),
    (220, 300, "87bbbd9e66f9aac085f66c581ad5dcb8c7e8c6aa0a86612941c50cd7a237303e",
     [],
     {"options": "18AD2E0D", "confirm": "BA0219F5", "start": "60967DF5", "saved": "A828671D"},
     {"list": "63B6451D", "restored": "6D0C253D", "saved": "A828671D", "january": "F21293CD", "february": "13DF6055"},
     {"list": "3A66D631", "council": "6D0C253D", "third": "A828671D"}),
]


def era(suite, case):
    year, y, digest, changes, first, second, third = case
    name = f"era-{year}"
    data = suite.run(name, [*OPENING, (400, 239, 195), (540, 320, y), (680, "shot options"),
                            (720, 54, 65), (790, "shot confirm"), (820, 182, 64), (980, "shot start"),
                            (1050, 222, 313), (1120, 329, 119), (1210, 287, 394),
                            (1290, "shot saved"), (1320, "end")],
                     first, [r"1214 write SAVES\SANGO01.SAV ok"])
    source = check_save(data / "SAVES/SANGO01.SAV", SIZE, digest)
    expected = bytearray(source.read_bytes())
    if struct.unpack_from("<i", expected, 88)[0] != year:
        raise AssertionError("Wrong campaign")
    for offset, old, new in changes:
        if struct.unpack_from("<i", expected, offset)[0] != old:
            raise AssertionError(f"Unexpected starting field {offset:#x}")
        struct.pack_into("<i", expected, offset, new)
    data = suite.run("restore-" + name,
                     [*OPENING, (400, 408, 195), (515, "shot list"), (560, 329, 119), (627, 287, 394),
                      (799, "shot restored"), (850, 222, 313), (933, 329, 145), (990, 287, 394),
                      (1068, "shot saved"), (1120, 217, 367), (1190, 222, 413),
                      (1350, "shot january"), (1550, "shot february"), (1575, "end")],
                     second, [READ, r"994 write SAVES\SANGO02.SAV ok"], source)
    save = data / "SAVES/SANGO02.SAV"
    if save.read_bytes() != expected:
        raise AssertionError(f"Unexpected serialization delta in {year}")
    third_slot(suite, name, save, third)

# Rows in the city, army and Space menus. Derive the common approach from
# the battle replay so the selection, scroll distance and orders stay identical.
FIELD_FRAMES = {
    "own158": {"panel": "598DE471", "choice": "8B003BA5", "back": "976DB96D"},
    "own182": {"panel": "60832195", "choice": "824924B5", "back": "BD248A09"},
    "cmd459": {"panel": "A612C37D", "choice": "B149A9A9", "done": "486685C1"},
    "cmd257": {"panel": "DE5AB121", "choice": "EDCDCFF1", "done": "FE44A811"},
    "cmd289": {"panel": "4998B971", "choice": "EDCDCFF1", "done": "FE44A811"},
    "cmd323": {"panel": "1654A881", "choice": "EDCDCFF1", "done": "FE44A811"},
    "cmd359": {"panel": "452CE971", "choice": "EDCDCFF1", "done": "FE44A811"},
    "space322": {"panel": "8392E189", "choice": "4A381AAD", "back": "B7D9C4D9"},
    "space352": {"panel": "4E971841", "choice": "6ED8B56D", "back": "6D6AED09"},
    "space389": {"panel": "CF735D0D", "choice": "84B8AAF5", "back": "B7D9C4D9"},
    "space422": {"panel": "BD694551", "choice": "4C3D37B1", "back": "B7D9C4D9"},
    "space459": {"panel": "9203A9A5", "choice": "46421179", "back": "D804DD15"},
    "troop": {"march": "B7132341", "panel": "15C1766D"},
    "armycmd137": {"panel": "05185CB5", "command": "6EEB6111", "choice": "F277AF69", "back": "589A2195"},
    "armycmd162": {"panel": "05185CB5", "command": "34F3E499", "choice": "E4E30D91", "back": "9EA840E9"},
    "armycmd185": {"panel": "05185CB5", "command": "9B35EC51", "choice": "76903F51", "back": "524A5A81"},
    "armycmd210": {"panel": "05185CB5", "command": "3EFD763D", "choice": "3E96FF1D", "back": "FE33C019"},
    "all": {"rows": "9F535345", "confirm": "7D4D205D", "dest": "BFAB9685"},
    "cash": {"rows": "BEFD2AB9", "confirm": "9403E7B1", "dest": "7912CB91"},
}


def field_orders(suite, source, battle):
    def prefix(tick):
        return [a for a in battle if a[0] <= tick and not str(a[1]).startswith("shot")]

    def play(name, tick, actions):
        suite.run("field-" + name, [*prefix(tick), *actions], FIELD_FRAMES[name], [READ], source)

    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = []

        def add(name, tick, actions):
            jobs.append(pool.submit(play, name, tick, actions))

        for y in (158, 182):
            add(f"own{y}", 1050, [(1110, 220, y), (1210, "shot panel"), (1230, 55, 67),
                                  (1330, "shot choice"), (1350, 310, 413), (1490, "shot back"), (1515, "end")])
        for y in (459, 257, 289, 323, 359):
            menu = [(1110, 220, 110), (1220, 466, 459)] if y == 459 else [(1110, 220, 206), (1220, 197, y + 45)]
            add(f"cmd{y}", 1050, [*menu, (1320, "shot panel"), (1370, 353, 198), (1450, "shot choice"),
                                  (1490, 323, 415), (1550, "shot done"), (1570, "end")])
        for y in (322, 352, 389, 422, 459):
            add(f"space{y}", 1030, [(1110, "down 32"), (1120, "up 32"), (1200, 401, y),
                                    (1300, "shot panel"), (1340, 60, 65), (1440, "shot choice"),
                                    (1490, 312, 413, 3), (1600, "shot back"), (1620, "end")])
        for y in (137, 162, 185, 210):
            add(f"armycmd{y}", 1380, [(1640, 397, 358), (2060, "shot panel"), (2080, 221, y),
                                      (2180, "shot command"), (2250, 61, 89), (2380, "shot choice"),
                                      (2400, 300, 402, 3), (2510, "shot back"), (2550, "end")])
        add("troop", 1380, [(1840, "shot march"), (1842, 280, 294), (1920, "shot panel"), (1940, "end")])
        for name in ("all", "cash"):
            choices = [(1140 + j * 18, 52, 192 + 22 * j) for j in range(8)]
            if name == "cash":
                choices = [(1140, 52, 192), (1200, 255, 430), (1260, 265, 430)]
            add(name, 1050, [(1100, 213, 83), *choices, (1330, "shot rows"), (1350, 520, 458),
                             (1450, "shot confirm"), (1490, 151, 145), (1580, "shot dest"), (1610, "end")])
        for job in jobs:
            job.result()
