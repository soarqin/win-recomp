"""Survey known saves through the title menu. No dispatch or state injection."""
import hashlib

from common.tests.differential import compare_pe
from games.swordman.generate import IMAGE
from games.swordman.tests.smoke import Suite, new_game

CAMPS = (
    ("e23fdd62f96957b61067ef00a81d2acc6d28e5981ea2eab62e00bcea400c92b2", 33, "6A23A0E8", "42B3615D"),
    ("7ee09c93817762682d209ae1f50c9290a40e8392734aa4b08f52d1058881786e", 29, "7DE8133C", "9D783665"),
    ("d81685b630d2c27d26de51d0d78a3d3d702615c1dc79a0983536da335714b29a", 30, "C7EC411B", "53A8B38B"),
    ("f04b886b46a1782a3d9955e8b10119b2d428ab2e569ef9c228e612d6e94035c9", 31, "F7680B4B", "107B107D"),
    ("d34dbf189a479ab9e1d57a08733d559abeaa81003dbc6e67756be5e93c7f75d4", 33, "6A23A0E8", "42B3615D"),
)
BATTLE = "cb4ad9d7d6142b3101aa2fc68a7913676ba2888b7451bb6cbee7611ceb50823e"
COMPARE = (0x44D400, 0x44F760, 0x44F7A0, 0x44F7B0)
STAGES = ((34, "66D46BFD"), (30, "FC8E94E4"), (31, "E399EDBD"), (32, "2E989794"), (33, "31F2281A"))
BATTLE_MENU = [(100, 40), (110, 40), (120, 13)]
BATTLE_FILES = ["read GAMEDATA.GCF ok", r"STAGE\STAGE35\EVENT_35.COD ok"]


def matches(path, sha):
    return (path.is_file() and not path.is_symlink() and not path.is_junction() and
            hashlib.sha256(path.read_bytes()).hexdigest() == sha)


def load(slot):
    return [(100, 40), (110, 13), *((150 + k * 9, 40) for k in range(slot)),
            (200, 13), (213, 37), (224, 13), (300, "shot camp")]


def camp(suite, saves, slot):
    _, number, frame, after = CAMPS[slot]
    script = rf"CAMP\SCRIPT\CAMP{number:02d}.DAT ok"
    selection = f"[file] 254 read GD0{slot}.GSF ok"
    saved = suite.run(f"camp{slot}", [*load(slot), (310, 40), (320, 40), (330, 40), (340, 40),
                                     (350, 13), (405, 13), (435, 37), (445, 13),
                                     (505, "shot saved"), (520, "end")],
                      {"camp": frame, "saved": after}, [selection, script, "write GD00.GSF ok"], saves)
    output = saved / "game/GD00.GSF"
    before, recorded = saves[slot].read_bytes(), output.read_bytes()
    if (len(recorded) != 3898 or before[:8] != recorded[:8] or before[26:-4] != recorded[26:-4]
            or before[8:26] == recorded[8:26]):
        raise AssertionError(f"Changed campaign state or stale save: {output}")
    stage, scene = STAGES[slot]
    restored = suite.run(f"restore{slot}", [*load(0), (310, 27), (355, 37), (372, 13), (503, 27),
                                           (650, "shot next"), (665, "end")],
                         {"camp": frame, "next": scene},
                         ["[file] 254 read GD00.GSF ok", script, rf"STAGE\STAGE{stage}\EVENT_{stage}.COD ok"],
                         [output])
    if (restored / "camp.bmp").read_bytes() != (saved / "camp.bmp").read_bytes():
        raise AssertionError(f"Different camp after restoring {output}")
    return output


def camp_menus(suite, saves):
    cases = (
        ("inventory", [(315, 13), (350, "shot inventory")], "E755A2C4"),
        ("refine", [(315, 40), (325, 13), (392, 13), (434, "shot refine")], "51C0DEB9"),
        ("equipment", [(310, 40), (320, 40), (335, 13), (395, 13), (440, "shot equipment")], "4E23B4E4"),
        ("elements", [(310, 40), (320, 40), (330, 40), (345, 13), (397, 13), (440, "shot elements")], "6E74240E"),
    )
    for slot, (name, actions, frame) in enumerate(cases):
        suite.run(name, [*load(slot), *actions, (455, "end")], {"camp": CAMPS[slot][2], name: frame},
                  [f"[file] 254 read GD0{slot}.GSF ok"], saves)


def battle_cases(suite, battle):
    suite.run("battle", [*BATTLE_MENU, (190, "shot field"), (210, 27), (260, 13),
                         (305, 13), (333, "shot orders"), (355, "end")],
              {"field": "F6AB175D", "orders": "1D4EE3DF"}, BATTLE_FILES, [battle])
    empty = [*BATTLE_MENU, (190, 39, 25), (225, 13)]
    saved = suite.run("savebattle", [*empty, (255, 13), (270, 13), (300, "shot prompt"),
                                     (325, 13), (365, "shot saved"), (390, "end")],
                      {"prompt": "7D9F0418", "saved": "52E2CB4A"},
                      [*BATTLE_FILES, "write GAMEDATA.GCF ok"], [battle])
    result = saved / "game/GAMEDATA.GCF"
    if result.stat().st_size != 56458 or result.read_bytes() == battle.read_bytes():
        raise AssertionError(f"Invalid battle save: {result}")
    suite.run("resumebattle", [*BATTLE_MENU, (190, "shot field"), (210, 112), (255, "shot unit"),
                               (268, 27), (287, 113), (334, "shot map"), (345, "end")],
              {"field": "25AC5E81", "unit": "A5841B85", "map": "F22FB5AA"}, BATTLE_FILES, [result])
    suite.run("turn", [*empty, (240, 37), (255, 13), (280, "shot prompt"), (300, 13),
                       (540, "shot enemy"), (1430, "shot player"), (1440, "end")],
              {"prompt": "11CB972C", "enemy": "8AA81A68", "player": "60137E42"}, BATTLE_FILES, [battle])
    return result


def check(exe, game, work):
    from common import replay
    from games.swordman.tests import paths
    from games.swordman.tests.survey import campaign, combat, opening

    suite = Suite(exe, game, work)
    new_game(suite)
    saves = [game / f"GD0{i}.GSF" for i in range(len(CAMPS))]
    if all(matches(save, row[0]) for save, row in zip(saves, CAMPS)):
        records = [camp(suite, saves, slot) for slot in range(len(CAMPS))]
        camp_menus(suite, saves)
        campaign(suite, records)
    else:
        print("SKIP five-camp survey: different or missing GD00..04.GSF")
    battle = game / "GAMEDATA.GCF"
    if matches(battle, BATTLE):
        combat(suite, battle_cases(suite, battle), battle)
    else:
        print("SKIP battle restore: different or missing GAMEDATA.GCF")
    opening(suite)
    compare_pe(game / IMAGE, work / "generated/src", COMPARE, work)
    out = replay.coverage_dir or replay.directory(work, "comparisons-")
    return paths.check(game, work / "generated", out)
