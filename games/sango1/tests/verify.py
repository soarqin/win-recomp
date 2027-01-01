import struct
from concurrent.futures import ThreadPoolExecutor

from common.tests.pe_suite import Suite, check_save, compare
from games.sango1 import generate
from games.sango1.tests import survey
from games.sango1.tests.smoke import DIGEST, OPENING, SIZE, new_game

TRAPS = {
    0x44611B: (0x446146, b"\xcc"), 0x44613F: (0x446146, b"\xcc"),
    0x4461EB: (0x4461F7, b"\xcc"), 0x44625C: (0x446261, b"\xcc"),
    0x446877: (0x44688E, b"\xcc"), 0x446B29: (0x446B2E, b"\xcc"),
    0x446BC1: (0x446BC1, b"\xcc"),
}
LONG_LOOPS = (0x45234C, 0x43EDE8, 0x43EE76, 0x452513, 0x452ACA,
              0x42D310, 0x4399FE, 0x43E050, 0x44614E, 0x4509AA, 0x4509EC,
              0x45260D, 0x452685, 0x4526C1, 0x452702)


ALTERNATE = "540e62db8912be19471058034cb4fbc1f3e0e19555be3c9ac19393fb6ed9e46b"
LOAD = [*OPENING, (400, 320, 252), (515, "shot list"), (560, 324, 141), (627, 320, 401),
        (738, "shot restored"), (795, 174, 411), (875, 324, 171), (950, 320, 401),
        (1032, "shot saved"), (1090, 171, 382), (1170, 290, 369)]


def restore(suite, source, name, digest, frames, january, february):
    actions = [*LOAD, (january, "shot january"), (february, "shot february"), (february + 25, "end")]
    data = suite.run(name, actions, frames,
                     [r"[file] 564 read SAVES\SANGO01.SAV ok", r"[file] 954 write SAVES\SANGO02.SAV ok"], source)
    copy = check_save(data / "SAVES/SANGO02.SAV", SIZE, digest)
    if copy.read_bytes() != source.read_bytes():
        raise AssertionError("Changed state after the menu load")


def alternate(suite):
    data = suite.run("liubei", [*OPENING, (400, 320, 222), (540, 70, 115), (588, "shot pick"),
                                (620, 247, 101), (695, "shot ruler"), (742, 174, 411),
                                (832, 324, 141), (900, 320, 401), (960, "shot slot"), (985, "end")],
                     {"pick": "49B7E675", "ruler": "A928A8D1", "slot": "49031EB9"},
                     [r"write SAVES\SANGO01.SAV ok"])
    return check_save(data / "SAVES/SANGO01.SAV", SIZE, ALTERNATE)


ANNUAL = "109ed48fc5646df2c80d5fdc01b86a2628c0d3266580050f3699ab44abeb75c9"


def battle(suite, save):
    actions = [*OPENING,
               (400, 320, 252), (560, 324, 141), (627, 320, 401), (770, 171, 382),
               (822, 290, 369), (1000, "mouse 0 639 250"), (1015, "shot scroll"), (1030, "mouse 0 320 250"),
               (1050, 360, 389), (1100, 119, 146), (1140, 181, 173), (1160, 180, 202),
               (1180, 179, 232), (1196, "shot roster"), (1200, 80, 407), (1250, 148, 134),
               (1310, 486, 410), (1840, "shot march"), (2560, 322, 414), (2650, "shot brief"),
               (2660, 320, 340), (2780, 310, 419), (2880, 310, 419), (2990, 309, 418),
               (3090, "shot talk"), (3130, 306, 419), (3220, 545, 231), (3320, 333, 412),
               (3690, "shot field"), (4510, "shot order"), (4600, 324, 416), (4920, "shot soldiers"),
               (5620, "shot duel"), (6200, "shot next"), (7500, "shot later"), (8500, "shot finish"),
               (9600, "shot result"),
               (9700, 310, 418), (9890, "shot report"), (10000, 310, 419), (10200, "shot options"),
               (10300, 310, 456), (10500, 456, 414), (10630, "shot withdraw"), (10840, 310, 419),
               (11050, "shot april"), (12200, "shot august"), (13550, "shot december"), (15120, "shot notice"),
               (15200, 310, 415), (15500, "shot council"), (15600, 174, 411), (15700, 324, 171),
               (15800, 320, 401), (15900, "shot newyear"), (15930, "end")]
    frames = {"scroll": "E4478BC1", "roster": "E6D23B41", "march": "6F462E65",
              "brief": "B9E12F01", "talk": "739BFD0D", "field": "9623C4F5",
              "order": "D8B0B691", "soldiers": "0FAB0205", "duel": "D0E68F5D",
              "next": "D6FAEAE1", "later": "72F37761", "finish": "FF34F681",
              "result": "DAB69BF1",
              "report": "DD4680C9", "options": "2BF14D65", "withdraw": "7E939669",
              "april": "3CDE2C7D", "august": "67A0CC1D", "december": "87A5F669",
              "notice": "E85C5EBD", "council": "3C80CB05", "newyear": "BAFF2A51"}
    survey.field_orders(suite, save, actions)
    # Repeat the opening orders, then spend skill points instead of withdrawing.
    branch = [event for event in actions if event[0] <= 4510]
    branch.extend([(4600, 324, 416), (4900, 575, 214), (5050, "shot command"),
                   (5100, 553, 259), (5300, "shot skills"), (5400, 562, 234),
                   (5580, "shot start"), (5600, 310, 419), (6000, "shot effect"), (6650, "shot result"),
                   (7220, "shot later"), (7980, "shot scene"), (8600, "shot after"), (8700, "end")])
    skill_frames = {"scroll": "E4478BC1", "roster": "E6D23B41", "march": "6F462E65", "brief": "B9E12F01",
                   "talk": "739BFD0D", "field": "9623C4F5", "order": "D8B0B691", "command": "7CA38299",
                   "skills": "AB5C1861", "start": "EDC90891", "effect": "E4F745B5", "result": "38253E1D",
                   "later": "3956F765", "scene": "7988D0F9", "after": "7988D0F9"}
    with ThreadPoolExecutor(max_workers=2) as pool:
        skill = pool.submit(suite.run, "skill", branch, skill_frames, [survey.READ, r"5998 read SHAPE\MAGIC\M012BALLB6.SHP"],
                  save, timeout=240)
        folder = suite.run("battle", actions, frames, [r"[file] 564 read SAVES\SANGO01.SAV ok",
                             r"[file] 15804 write SAVES\SANGO02.SAV ok"], save, timeout=240)
        skill.result()
    year = check_save(folder / "SAVES/SANGO02.SAV", SIZE, ANNUAL)
    before, after = save.read_bytes(), year.read_bytes()
    if (struct.unpack_from("<I", before, 0x58)[0], struct.unpack_from("<I", after, 0x58)[0]) != (190, 191):
        raise AssertionError("The calendar did not advance to the next council")
    if tuple(struct.unpack_from("<H", b, 0xD97E + 46)[0] for b in (before, after)) != (86, 66):
        raise AssertionError("Expected the post-battle officer state")
    actions = [*OPENING,
               (400, 320, 252), (515, "shot list"), (560, 324, 171), (627, 320, 401),
               (755, "shot council"), (810, 174, 411), (900, 324, 201), (960, 320, 401),
               (1050, "shot third"), (1070, "end")]
    data = suite.run("next-year", actions,
                     {"list": "DE4444B9", "council": "DB32B27D", "third": "BAFF2A51"},
                     [r"[file] 564 read SAVES\SANGO02.SAV ok", r"[file] 964 write SAVES\SANGO03.SAV ok"], year)
    if (data / "SAVES/SANGO03.SAV").read_bytes() != after:
        raise AssertionError("Reloading the next council changed the campaign")
    return year


def check(exe, game, work):
    suite = Suite(generate, exe, game, work)
    source = new_game(suite)
    restore(suite, source, "restore", DIGEST,
            {"list": "B3DF6CB1", "restored": "350FA639", "saved": "4518FD55",
             "january": "C8F7CC9D", "february": "6B245A8D"}, 1260, 1590)
    second = alternate(suite)
    survey.check(suite, source, DIGEST)
    battle(suite, source)
    restore(suite, second, "restore-liubei", ALTERNATE,
            {"list": "AE68D321", "restored": "6572F0B5", "saved": "49031EB9",
             "january": "557D7BBD", "february": "3245CCC5"}, 1330, 1500)
    suite.run("town", [*LOAD, (1370, 106, 233), (1440, "shot town"), (1490, 222, 84), (1580, "shot orders"), (1605, "end")],
              {"list": "B3DF6CB1", "restored": "350FA639", "saved": "4518FD55", "town": "56EC94B9",
               "orders": "17BFFEB1"}, [r"[file] 564 read SAVES\SANGO01.SAV ok"], source)
    suite.run("opening", [(700, "shot riders"), (1800, "shot after"), (1950, "end")],
              {"riders": "315E03C5", "after": "E79952AD"},
              [r"read MOVIE\START.ANI ok", r"read MOVIE\START.SND ok"])
    suite.run("audio", [*OPENING, (410, "shot title"), (450, "end")],
              {"title": "E79952AD"}, no_audio=False)
    return compare(generate, game, work, count=4076, traps=TRAPS, stack_jumps=(0x45E470,),
                   long_loops=LONG_LOOPS)
