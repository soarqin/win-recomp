from common.tests.pe_suite import Suite, check_save
from games.sango1 import generate

OPENING = [(200, "down 27"), (210, "up 27")]
DIGEST = "a108e5c65b8a7e2dbc77c8c49b198e1f64f44b89e31f07fda964fae45b76181f"
SIZE = 98448


def new_game(suite):
    data = suite.run("new", [*OPENING, (371, "shot title"), (400, 320, 222), (540, 70, 84),
                             (620, 247, 70), (699, "shot council"), (742, 174, 411),
                             (832, 324, 141), (900, 320, 401), (962, "shot saved"), (987, "end")],
                     {"title": "E79952AD", "council": "4DD73019", "saved": "4518FD55"},
                     [r"[file] 904 write SAVES\SANGO01.SAV ok"])
    return check_save(data / "SAVES/SANGO01.SAV", SIZE, DIGEST)


def check(exe, game, work):
    new_game(Suite(generate, exe, game, work))
