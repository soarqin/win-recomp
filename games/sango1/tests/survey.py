"""Regression cases selected from the council and campaign save survey."""
import struct
from concurrent.futures import ThreadPoolExecutor

from common.tests.pe_suite import check_save
from games.sango1.tests.saves import prepare
from games.sango1.tests.smoke import OPENING, SIZE

LOAD = [*OPENING, (400, 320, 252), (560, 324, 141), (627, 320, 401)]
FIELD = [*LOAD, (770, 171, 382), (822, 290, 369)]
READ = r"[file] 564 read SAVES\SANGO01.SAV ok"
LAYOUT = [(464, 340, 19), (11344, 166, 60), (35280, 206, 253)]
PANELS = [
    (140, "equipment", {"panel": "4B4BDF61", "choice": "769198A1", "next": "A3FFDA55", "back": "DB8F5795"}),
    (170, "officer", {"panel": "B0771821", "choice": "B2054A45", "next": "698123A9", "back": "67910139"}),
    (200, "reward", {"panel": "E922CF15", "choice": "AE2989D1", "next": "8187B535", "back": "8187B535"}),
    (230, "search", {"panel": "B4699D25", "choice": "8C7F6D31", "next": "AAD36389", "ack": "D34F978D", "after": "C18F80ED", "saved": "BE2D4D31"}),
    (263, "walls", {"panel": "7B65D5FD", "choice": "F7AC3645", "next": "F6A74C9D", "ack": "F6A74C9D", "back": "53AD1D69", "after": "53AD1D69", "saved": "4518FD55"}),
    (295, "develop", {"panel": "42CC3D51", "choice": "F4068755", "next": "01CE9C51", "ack": "01CE9C51", "back": "9959C4D9", "after": "9959C4D9", "saved": "5FD08E49"}),
    (318, "map", {"panel": "9E56B135", "choice": "C5EBD1A1", "next": "BF18BEB9", "back": "931B09F5"}),
    (350, "reports", {"panel": "39359B15", "choice": "620F9B4D", "next": "51269B39", "back": "51269B39"}),
]
CHANGES = {
    "search": ("0628982091b3edca983661fbeb164919bef02725a7617e712f7393c7c55fb757",
               {"list": "F5BA4995", "council": "F9056A6D", "third": "BE2D4D31"}),
    "walls": ("49340506ec49744fd73f42d6eb7e1550a91dea24b754c926bcb4d66b1922e845",
               {"list": "4379C469", "council": "350FA639", "third": "4518FD55"}),
    "develop": ("01a2d09b3069c5765aa6f475f00800a4bf84c4fb3a539276e197dc96028d8623",
               {"list": "4379C469", "council": "BD891FE5", "third": "5FD08E49"}),
}


def council(suite, source, case):
    y, name, frames = case
    x, row = 174, 95
    actions = [*LOAD, (821, x, y), (928, "shot panel"), (950, 245 if y == 140 else 54, row),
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
    actions.extend([(tick, 174, 411), (tick + 100, 324, 171), (tick + 190, 320, 401),
                    (tick + 310, "shot saved"), (tick + 340, "end")])
    folder = suite.run(name, actions, frames, [READ, r"write SAVES\SANGO02.SAV ok"], source)
    digest, restored = CHANGES[name]
    save = check_save(folder / "SAVES/SANGO02.SAV", SIZE, digest)
    old, new = source.read_bytes(), save.read_bytes()
    if name == "search" and (old[30:33], new[30:33]) != (b"008", b"009"):
        raise AssertionError("Recruitment did not add an officer")
    if name != "search":
        offset, gain = (0x32B0, 45) if name == "walls" else (0x32AC, 11037)
        if struct.unpack_from("<I", new, offset)[0] - struct.unpack_from("<I", old, offset)[0] != gain:
            raise AssertionError("City improvement did not survive the save")
    third_slot(suite, name, save, restored)


def third_slot(suite, name, save, frames):
    actions = [*OPENING, (400, 320, 252), (515, "shot list"), (560, 324, 171), (627, 320, 401),
               (755, "shot council"), (810, 174, 411), (900, 324, 201), (960, 320, 401),
               (1050, "shot third"), (1070, "end")]
    data = suite.run("reload-" + name, actions, frames,
                     [r"[file] 564 read SAVES\SANGO02.SAV ok", r"[file] 964 write SAVES\SANGO03.SAV ok"], save)
    if (data / "SAVES/SANGO03.SAV").read_bytes() != save.read_bytes():
        raise AssertionError(f"Unstable second load for {name}")


OUTCOMES = {
    "one": {"map": "52709BFD", "later": "C0D3F615"},
    "two": {"map": "52709BFD", "later": "C0D3F615"},
    "win": {"unified": "99939589", "date": "9527C405", "first": "EA16DC25", "last": "1D27C6C5", "after": "08B621C5", "staff": "C7408C0D"},
    "loss": {"lost": "D429B25D", "movie": "D73400E9", "back": "B56B74BD", "menu": "2F91209D"},
    279: {"january": "D82AF861", "june": "54FE5125", "august": "202854C1"},
    280: {"january": "B41DAC85", "june": "39CD4591", "august": "A3111371"},
    281: {"january": "7C62E675", "june": "28A0C111", "august": "A3111371"},
}


def outcome(suite, source, digest, variant):
    save = prepare(suite.work, source, SIZE, digest, b"\x05\x00\x01\x00", LAYOUT, variant)
    expected = [READ]
    if variant == "win":
        end = [(1100, "shot unified"), (1120, 310, 410), (1220, "shot date"), (1310, 310, 409),
               (1490, "shot first"), (2030, "shot last"), (2350, "shot after"),
               (2890, "shot staff"), (3090, "end")]
        expected.extend([r"1314 read MOVIE\END.ANI ok", r"1314 read MOVIE\END.WAV ok"])
    elif variant == "loss":
        end = [(1060, "shot lost"), (1120, 310, 410), (1180, "shot movie"),
               (1400, 320, 415), (1550, "shot back"), (1630, "down 27"), (1640, "up 27"),
               (1920, "shot menu"), (1950, "end")]
        expected.append(r"1588 read MOVIE\START.ANI ok")
    elif variant in ("one", "two"):
        end = [(1100, "shot map"), (1530, "shot later"), (1590, "end")]
    else:
        end = [(1060, "shot january"), (2260, "shot june"), (2960, "shot august"), (3140, "end")]
    name = f"prepared-{variant}"
    folder = suite.run(name, [*FIELD, *end], OUTCOMES[variant], expected, save, prepared=True)
    if (folder / "SAVES/SANGO01.SAV").read_bytes() != save.read_bytes():
        raise AssertionError(f"Unexpected write during {name}")


def check(suite, source, digest):
    suite.run("config", [*OPENING, (400, 320, 285), (540, "shot options"), (600, 277, 230),
                         (688, "shot settings"), (710, 441, 404, 3), (882, "shot back"), (950, "end")],
              {"options": "CA54432D", "settings": "CB09AD99", "back": "1B303329"})
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(council, suite, source, case) for case in PANELS]
        jobs.extend(pool.submit(outcome, suite, source, digest, key) for key in OUTCOMES)
        for job in jobs:
            job.result()

# Rows in the city, army and Space menus. Derive the common approach from
# the battle replay so the selection, scroll distance and orders stay identical.
FIELD_FRAMES = {
    "own209": {"panel": "BE77BAF5", "choice": "C58C6D61", "back": "F0E8682D"},
    "cmd240": {"panel": "549A60D5", "choice": "5DAD5B35", "done": "5576D9F9"},
    "cmd275": {"panel": "AF8DD689", "choice": "D8A69691", "done": "946C1FCD"},
    "cmd308": {"panel": "3DF09119", "choice": "D0F46379", "done": "0E71E389"},
    "space335": {"panel": "20786BD9", "choice": "54EA9E35", "back": "5B741785"},
    "space367": {"panel": "08084441", "choice": "351E0941", "back": "5B741785"},
    "space397": {"panel": "7BA1261D", "choice": "00AD8C6D", "back": "5B741785"},
    "space430": {"panel": "D7DD77C1", "choice": "E99FB941", "back": "2F790F39"},
    "troop": {"march": "6F462E65", "panel": "A64B9581"},
    "armycmd135": {"panel": "A2B66E5D", "command": "C3676145", "choice": "1832E9E1", "back": "D518F03D"},
    "armycmd165": {"panel": "A2B66E5D", "command": "557D49D5", "choice": "B87E33F1", "back": "898E4B55"},
    "armycmd195": {"panel": "A2B66E5D", "command": "E942CD55", "choice": "4EEEBE8D", "back": "30E046B5"},
    "all": {"rows": "2669F4E1", "confirm": "FD827571", "dest": "5A05A51D"},
    "cash": {"rows": "0A039979", "confirm": "C1C22C2D", "dest": "5A05A51D"},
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

        for y in (209,):
            add(f"own{y}", 1050, [(1110, 119, y), (1210, "shot panel"), (1230, 55, 67),
                                  (1330, "shot choice"), (1350, 310, 413), (1490, "shot back"), (1515, "end")])
        for y in (240, 275, 308):
            menu = [(1110, 119, 177), (1220, 79, y)]
            add(f"cmd{y}", 1050, [*menu, (1320, "shot panel"), (1370, 353, 198), (1450, "shot choice"),
                                  (1490, 323, 415), (1550, "shot done"), (1570, "end")])
        for y in (335, 367, 397, 430):
            add(f"space{y}", 1030, [(1110, "down 32"), (1120, "up 32"), (1200, 401, y),
                                    (1300, "shot panel"), (1340, 60, 65), (1440, "shot choice"),
                                    (1490, 312, 413, 3), (1600, "shot back"), (1620, "end")])
        for y in (135, 165, 195):
            add(f"armycmd{y}", 1380, [(1840, 447, 390), (2060, "shot panel"), (2080, 118, y),
                                      (2180, "shot command"), (2250, 61, 89), (2380, "shot choice"),
                                      (2400, 300, 402, 3), (2510, "shot back"), (2550, "end")])
        add("troop", 1380, [(1840, "shot march"), (1842, 271, 313), (1920, "shot panel"), (1940, "end")])
        for name in ("all", "cash"):
            choices = [(1140 + j * 18, 180, 173 + 30 * j) for j in range(8)]
            if name == "cash":
                choices = [(1140, 180, 173), (1200, 133, 209), (1260, 114, 220)]
            add(name, 1050, [(1100, 119, 146), *choices, (1330, "shot rows"), (1350, 80, 407),
                             (1450, "shot confirm"), (1490, 150, 134), (1580, "shot dest"), (1610, "end")])
        for job in jobs:
            job.result()
