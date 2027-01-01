from common.tests.pe_suite import Suite, check_save
from games.sango2 import generate

OPENING = [(200, "down 27"), (210, "up 27"), (245, "down 27"), (255, "up 27")]
DIGEST = "494224fbb10148a9b290c8167e8706509faca6cb5133428f5af97d429f53a7b2"
SIZE = 209584


def new_game(suite):
    data = suite.run("new", [*OPENING, (371, "shot title"), (400, 239, 195), (540, 320, 156),
                             (680, 54, 65), (760, 182, 64), (881, "shot council"),
                             (940, 222, 313), (1020, 329, 119), (1100, 287, 394), (1170, "shot saved"), (1195, "end")],
                     {"title": "7773B409", "council": "E3F27BB5", "saved": "44F9DA1D"},
                     [r"[file] 1104 write SAVES\SANGO01.SAV ok"])
    return check_save(data / "SAVES/SANGO01.SAV", SIZE, DIGEST)


def check(exe, game, work):
    new_game(Suite(generate, exe, game, work))
