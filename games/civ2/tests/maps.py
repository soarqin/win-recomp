"""Test every supplied standalone map and custom world selection."""
from concurrent.futures import ThreadPoolExecutor
from .campaign import MAP, SAVED
from .smoke import MENU, SCREENS, run_case
from common.windows import checked_file

MAPS = (
    ("BATTLE.MP", "a67283086e3304ad1101f06abba1b5d27bf098a26f0f20848416258cd31c0e78", "340x160", "524x130"),
    ("EASTUS.MP", "989b122f7e785508550d08b2c5278c837bc20e146282114ffb60013505ec114e", "340x160", "524x130"),
    ("EUROPE.MP", "8ef3dfa730535aa85292a96bb41a2b4ca4bf11c709afee6487e1cbe17ede5b98", "340x160", "524x130"),
    ("GREECE.MP", "dad06a074ea7b28e521ab496dfb2be77f3382dcc905ef3c9ac7946eb64699f7d", "340x160", "524x146"),
    ("MEDITERR.MP", "5f78c81aae7fb2f872218182f45fabb99e46b9cb341a86462c0fc262465c5327", "340x216", "484x130"),
    ("NAMERICA.MP", "0234afdaa492f5a8f0944b2d89ee7c2072f37d64d0a7e303a49e1bd1f7fdbd0b", "340x160", "524x130"),
    ("PACIFIC.MP", "2cd657954bc67d2b6f15f69492393e41301c031d2c8b79ff9a8f46cc8df8174b", "340x160", "524x130"),
    ("SAMURAI.MP", "a75f6581b632832e7477e22e10f05d89f4399af12d076d978dc276431e9c4d73", "340x216", "524x130"),
    ("WORLD.MP", "bc99986ca2d5ba875951cd5724314be07a816e49bba656532028e84585679587", "340x160", "524x130"),
    ("WORLD_M.MP", "dcdd198fa6c9ab19faf0743ce673e85da177bc746ba23bd9fe21ee0f53e91643", "340x160", "524x130"),
    ("WORLD_S.MP", "b7b12560440b45d6661bc32a852037e290bf7fb9a706fb5ae303244a5bfa3c02", "340x160", "524x130"),
)


def play(exe, game, work, row):
    name, sha, prompt, first = row
    file = checked_file(game, name, sha)
    events = MENU + f"""
5400 click 22 55 10
6100 open {name}
6200 click 28 40 12
9800 shot 0 begin.bmp"""
    events += "".join(f"\n{11200+i*6400} key 0 13" for i in range(10))
    events += """
420000 shot 0 first.bmp
430200 key 0 13
438200 key 0 13
446200 key 0 13
454200 key 0 13
462000 save custom.sav
462850 ctrl 1
463050 key 0 83
463300 ctrl 0
468500 shot 0 saved.bmp
470200 key 0 13
476500 shot 0 map.bmp
478000 end"""
    folder, log = run_case(exe, game, work, events, SCREENS | {
        "begin": tuple(map(int, prompt.split("x"))), "first": tuple(map(int, first.split("x"))),
        "saved": SAVED, "map": MAP}, announce=False, timeout=150)
    data = (folder/"game/custom.sav").read_bytes()
    if (f"[dialog] open {name}" not in log or "[dialog] save custom.sav" not in log
            or data[0x3586:0x358a] != file.read_bytes()[:4]):
        raise AssertionError(f"Map dimensions or filename mismatch in {folder}")
    return f"Campaign case map {name}\nReplay: {folder}"


def check(exe, game, work):
    if {p.name.upper() for p in game.glob("*.mp", case_sensitive=False)} != {row[0] for row in MAPS}:
        raise ValueError("Review new or missing standalone maps")
    with ThreadPoolExecutor(max_workers=3) as pool:
        for line in pool.map(lambda row: play(exe, game, work, row), MAPS):
            print(line, flush=True)
    print("Campaign case custom world parameters", flush=True)
    events = MENU + """
5400 click 23 55 10
6200 click 28 40 12
9800 shot 0 size.bmp"""
    names = ("land", "shape", "climate", "temperature", "age")
    for i, name in enumerate(names):
        events += f"\n{11200+i*6400} key 0 13\n{15900+i*6400} shot 0 {name}.bmp"
    events += "\n43200 key 0 13\n47900 shot 0 difficulty.bmp\n49000 end"
    result, _ = run_case(exe, game, work, events,
                         SCREENS | {k: (340, 141) for k in ("size", *names)} | {"difficulty": (340, 216)})
    if len({(result/f"{name}.bmp").read_bytes() for name in names}) != len(names):
        raise AssertionError(f"Repeated world setting in {result}")
