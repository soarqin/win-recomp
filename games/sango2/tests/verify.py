import os
import shutil
import struct
from concurrent.futures import ThreadPoolExecutor

from common.tests.pe_suite import Suite, check_save, compare
from games.sango2 import generate
from games.sango2.tests import survey
from games.sango2.tests.smoke import DIGEST, OPENING, SIZE, new_game

TRAPS = {0x46DD98: (0x46DD98, b"\xcc")}
TRAPS.update({va: (va + 3, b"\xcd\x06") for va in (
    0x4766AA, 0x4766B5, 0x4766EE, 0x476709, 0x47677E, 0x47679D, 0x476822, 0x476841,
    0x4768C6, 0x4768E5, 0x47696A, 0x476989, 0x476A0E, 0x476A2D, 0x476AB2, 0x476AD1)})
LONG_LOOPS = (0x4577D4, 0x441E64, 0x441EF2, 0x45799B, 0x457E91, 0x457F52,
              0x43B631, 0x440855, 0x440CB2, 0x457A95, 0x457B0D, 0x457B49,
              0x457B8A, 0x458F8A, 0x458FCC)


ALTERNATE = "c785be144c54738f478b8fafd7f5a7aea000a7d197dbfbd268378bb16a78168d"
LOAD = [*OPENING, (400, 408, 195), (515, "shot list"), (560, 329, 119), (627, 287, 394),
        (799, "shot restored"), (850, 222, 313), (933, 329, 145), (990, 287, 394),
        (1068, "shot saved"), (1120, 217, 367), (1190, 222, 413)]


def restore(suite, source, name, digest, frames, january, february):
    actions = [*LOAD, (january, "shot january"), (february, "shot february"), (february + 25, "end")]
    data = suite.run(name, actions, frames,
                     [r"[file] 631 read SAVES\SANGO01.SAV ok", r"[file] 994 write SAVES\SANGO02.SAV ok"], source)
    copy = check_save(data / "SAVES/SANGO02.SAV", SIZE, digest)
    if copy.read_bytes() != source.read_bytes():
        raise AssertionError("Changed state after the menu load")


def alternate(suite):
    data = suite.run("caocao", [*OPENING, (400, 239, 195), (540, 320, 193), (680, 54, 65),
                                (728, "shot pick"), (760, 182, 64), (882, "shot ruler"),
                                (940, 222, 313), (1020, 329, 119), (1100, 287, 394), (1170, "shot slot"), (1195, "end")],
                     {"pick": "0BC32621", "ruler": "354FEAD5", "slot": "30E79D71"},
                     [r"write SAVES\SANGO01.SAV ok"])
    return check_save(data / "SAVES/SANGO01.SAV", SIZE, ALTERNATE)


def movies(suite):
    decoder = shutil.which(os.environ.get("WINPORT_FFMPEG", "ffmpeg.exe"))
    if not decoder:
        raise RuntimeError("Set WINPORT_FFMPEG to an FFmpeg executable with Indeo 5 decoding")
    start = [(200, "down 27"), (210, "up 27"), (300, "shot opening")]
    suite.run("skip", [*start, (400, "shot movie"), (430, "down 27"), (440, "up 27"),
                       (650, "shot title"), (685, "end")],
              {"opening": "D412CFC5", "movie": "744D8345", "title": "24A4846D"},
              ["[movie] START closed 185/1417 at 432"], decoder=decoder)
    suite.run("movies", [*start, (900, "shot middle"), (1580, "shot late"), (1800, "shot victory"),
                         (2300, "shot ending"), (2735, "shot defeat"), (2990, "shot title"), (3020, "end")],
              {"opening": "D412CFC5", "middle": "471DDB45", "late": "9404E805", "victory": "DAEC8165",
               "ending": "A5723825", "defeat": "1352C5A5", "title": "24A4846D"},
              ["[movie] START open 246 PCM 2082975 2E675D68", "[movie] START closed 1417/1417",
               r"[special] enter 004308F8 MOVIE\END.", "[movie] END open 1663 PCM 1487625 7D5EC035",
               "[movie] END closed 1012/1012", r"[special] enter 004308F8 MOVIE\GAMEOVER.",
               "[movie] GAMEOVER open 2675 PCM 179332 D2C409DC", "[movie] GAMEOVER closed 122/122"],
              special=True, decoder=decoder)
    return decoder


ANNUAL = "e78411578463186512b929a236a6b72c6d4c67020115101eaa4df9dce89f0f09"


def battle(suite, save):
    actions = [*OPENING,
               (400, 408, 195), (560, 329, 119), (627, 287, 394), (785, 217, 367),
               (845, 222, 413), (1000, "mouse 0 639 250"), (1015, "shot scroll"), (1030, "mouse 0 320 250"),
               (1050, 354, 365), (1100, 213, 83), (1140, 52, 192), (1160, 52, 214),
               (1180, 52, 235), (1196, "shot roster"), (1200, 520, 458), (1250, 151, 145),
               (1300, 152, 143), (1380, 481, 415), (1840, "shot march"), (2650, "shot brief"),
               (2730, 297, 414), (2860, 320, 350), (2990, 310, 420), (3090, "shot talk"),
               (3100, 309, 420), (3200, 309, 421), (3410, 577, 221), (3530, 329, 414),
               (3690, "shot field"), (4070, "shot panel"), (4170, 586, 218), (4450, "shot command"),
               (4540, 581, 327), (4830, "shot retreat"), (4990, 308, 419), (5510, "shot outcome"),
               (7590, "shot after"),
               (7810, 310, 419), (8000, "shot report"), (8100, 312, 419), (8320, "shot options"),
               (8350, 313, 444), (8540, 429, 413), (8670, "shot withdraw"), (8800, 310, 419),
               (9850, "shot july"), (10650, "shot october"), (11350, "shot december"), (12600, "shot notice"),
               (12700, 310, 415), (13000, "shot council"), (13100, 222, 313), (13200, 329, 145),
               (13300, 287, 394), (13400, "shot newyear"), (13430, "end")]
    frames = {"scroll": "1D41F4BD", "roster": "01F96425", "march": "B7132341",
              "brief": "A8211B29", "talk": "02325BFD", "field": "639D8835",
              "panel": "E04E1859", "command": "46382995", "retreat": "BD8D9B85",
              "outcome": "6167D47D", "after": "4E82EF05",
              "report": "468E8501", "options": "FB0BA891", "withdraw": "FE4D58AD",
              "july": "B493DF21", "october": "7DA00E71", "december": "906A65A5",
              "notice": "55EABE09", "council": "39A2E68D", "newyear": "EEA8CD55"}
    survey.field_orders(suite, save, actions)
    # Repeat the opening orders, then spend skill points instead of withdrawing.
    branch = [event for event in actions if event[0] <= 4450]
    branch.extend([(4540, 581, 250), (4690, "shot skills"), (4750, 573, 86),
                   (5580, "shot start"), (5600, 310, 419), (6000, "shot effect"), (6650, "shot result"),
                   (7220, "shot later"), (7980, "shot scene"), (8600, "shot after"), (8700, "end")])
    skill_frames = {"scroll": "1D41F4BD", "roster": "01F96425", "march": "B7132341", "brief": "A8211B29",
                   "talk": "02325BFD", "field": "639D8835", "panel": "E04E1859", "command": "46382995",
                   "skills": "3A7F7109", "start": "F2A64751", "effect": "A8F8D4A1", "result": "3DE827B5",
                   "later": "F390D125", "scene": "2491DBA9", "after": "819C2EBD"}
    with ThreadPoolExecutor(max_workers=2) as pool:
        skill = pool.submit(suite.run, "skill", branch, skill_frames, [survey.READ, r"5202 read SHAPE\MAGIC\039\M039TUB01F.SHP"],
                  save, timeout=240)
        folder = suite.run("battle", actions, frames, [r"[file] 631 read SAVES\SANGO01.SAV ok",
                                              r"SHAPE\MAGIC\039\M039TUB01F.SHP",
                             r"[file] 13304 write SAVES\SANGO02.SAV ok"], save, timeout=240)
        skill.result()
    year = check_save(folder / "SAVES/SANGO02.SAV", SIZE, ANNUAL)
    before, after = save.read_bytes(), year.read_bytes()
    if (struct.unpack_from("<I", before, 0x58)[0], struct.unpack_from("<I", after, 0x58)[0]) != (190, 191):
        raise AssertionError("The calendar did not advance to the next council")
    if tuple(struct.unpack_from("<H", b, 0x1C619 + 84)[0] for b in (before, after)) != (80, 70):
        raise AssertionError("Expected the post-battle officer state")
    actions = [*OPENING,
               (400, 408, 195), (515, "shot list"), (560, 329, 145), (627, 287, 394),
               (800, "shot council"), (850, 222, 313), (933, 329, 171), (990, 287, 394),
               (1068, "shot third"), (1090, "end")]
    data = suite.run("next-year", actions,
                     {"list": "C125A80D", "council": "D27F54B5", "third": "EEA8CD55"},
                     [r"[file] 631 read SAVES\SANGO02.SAV ok", r"[file] 994 write SAVES\SANGO03.SAV ok"], year)
    if (data / "SAVES/SANGO03.SAV").read_bytes() != after:
        raise AssertionError("Reloading the next council changed the campaign")
    return year


def check(exe, game, work):
    suite = Suite(generate, exe, game, work)
    suite.run("division", [*OPENING, (400, "check-division-arms"), (410, "shot title"), (450, "end")],
              {"title": "24A4846D"},
              [f"[special] enter {va:08X} selector {i//2*8+i%2*2+1} handled INT 6 at {va+3:08X}"
               for i, va in enumerate(sorted(TRAPS)[1:])], special=True)
    decoder = movies(suite)
    source = new_game(suite)
    restore(suite, source, "restore", DIGEST,
            {"list": "7C010E3D", "restored": "49BE88C1", "saved": "3ED99D71",
             "january": "58B6D995", "february": "53B329C9"}, 1280, 1610)
    second = alternate(suite)
    survey.check(suite, second, ALTERNATE, decoder)
    battle(suite, second)
    restore(suite, second, "restore-caocao", ALTERNATE,
            {"list": "EC5DEA51", "restored": "19AF4FD1", "saved": "23A57531",
             "january": "3A077DF1", "february": "39C0D761"}, 1350, 1550)
    suite.run("town", [*LOAD, (1380, 85, 148), (1450, "shot town"), (1530, 224, 183), (1640, "shot orders"), (1665, "end")],
              {"list": "7C010E3D", "restored": "49BE88C1", "saved": "3ED99D71", "town": "893AEAAD",
               "orders": "A0BCFA95"}, [r"[file] 631 read SAVES\SANGO01.SAV ok"], source)
    suite.run("audio", [*OPENING, (410, "shot title"), (450, "end")],
              {"title": "24A4846D"}, no_audio=False)
    return compare(generate, game, work, count=5016, traps=TRAPS, fp_top={0x47479E: 2}, stack_jumps=(0x4703F0, 0x47D920),
                   long_loops=LONG_LOOPS)
