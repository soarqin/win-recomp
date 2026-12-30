"""Civ2 Chinese scenario pack. Keep all scenario and save bytes private."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re

from common.windows import checked_file
from .smoke import MENU, SCREENS, run_case

# Relative file, SHA-256, client sizes, saved length, EVNT offset, trigger
# count and additional prompts before the first reproducible save point.
CATALOG = (
    ('ALEXANDR/ALEXANDR.SCN', 'b10ddb97c6b61135c28042bcac82813fd1adefb15ca1490589158e14b4a58ac8',
     '611x386 640x480 320x106 320x106 640x480 600x211 640x480', 76001, 74769, 3, 9),
    ('ALIEN/ALIEN.SCN', 'c7e5418c84e47892e20e2d908e83abd16458de2265607e444b6342c2bddf98b5',
     '554x446 640x480 320x106 320x106 640x480 340x86 640x480', 76147, 73665, 8, 9),
    ('APOCALYP/APOCALYP.SCN', '412c165a4e1c82c5c525122537e1527775100f4083ced36716d2de04deb7d194',
     '578x406 561x260 320x106 320x106 640x480 340x86 640x480', 149407, 145061, 14, 9),
    ('ATLANTS/ATLANTIS.SCN', '1044de6fbec3c9e161a5716210eedbb6d797f6c54186a8513324432f456e38c5',
     '582x466 640x480 320x106 320x106 640x480 340x86 640x480', 140607, 132793, 20, 9),
    ('BESTNET2/BATTLE/BATTLE.SCN', 'e54a6e6ecddd92b95b769ef594d244e3f2cf59ac3d1b81f02448ae90c8556637',
     '616x326 640x480 320x106 320x106 640x480 340x86 640x480', 79647, -1, 0, 9),
    ('BESTNET2/BEAR/BEARS.SCN', '03cc2e3ae4426aa627eef96e46e76434285583ef08084ab3935057d9af86faaa',
     '500x126 640x480 320x106 320x106 640x480 340x86 640x480', 136703, -1, 0, 9),
    ('BESTNET2/BIO/BIO.SCN', '5a3be0f91042b2d67ed8dd7c5e9bf72c5e19543139a0af2da48f12a8732876c2',
     '500x126 640x480 320x106 320x106 640x480 340x86 640x480', 136729, -1, 0, 9),
    ('BESTNET2/HIDDEN/HIDDEN.SCN', '8dc194b5e13bc29fcc5d44a6e406386706b0cd2ec0161fcaf00097cd8f87e8a3',
     '560x186 640x480 320x106 320x106 640x480 600x211 640x480', 78979, -1, 0, 9),
    ('BESTNET2/PARADISE/PARADISE.SCN', '1e80fa6754a129898415340bb04432772fe8263fea22783aaddc1e29b9b3de8c',
     '620x366 640x480 320x106 320x106 640x480 340x86 640x480', 137073, -1, 0, 9),
    ('BESTNET2/SANTA/SANTA.SCN', '211fc4eaf04b969ae19c1624dbf394072aea40d668f4b7856672f63c326dea9d',
     '633x206 640x480 320x106 320x106 640x480 600x211 640x480', 137039, -1, 0, 9),
    ('BESTNET2/USA2010/USA2010.SCN', 'acccc80377b06bcd26612308bd43489cf7c4ab34d1919f1fcd602a9b42795a07',
     '380x106 460x140 320x106 380x106 640x480 600x211 640x480', 151109, -1, 43, 9),
    ('BESTONET/ATOLON/ATOLON.SCN', '2ab0305785ab977d77c543cacf58331d0402af8dd6777189523b9f0b1f7d3050',
     '540x446 504x130 320x106 320x106 640x480 600x211 640x480', 78987, -1, 0, 9),
    ('BESTONET/BRIT1011/BRITAIN.SCN', '8cb5fde58ece987ba6b5a764db1f32593091ef50351ad67181caa3093a4c6bb8',
     '500x126 640x480 366x106 366x106 640x480 600x211 640x480', 105809, -1, 0, 9),
    ('BESTONET/CROSCRES/CROSCRES.SCN', 'fe174140eb27cf44b44ae2175f87a1475156bd2e3565d5d626112931654fbd49',
     '565x326 640x480 320x106 320x106 640x480 600x211 640x480', 175866, -1, 0, 45),
    ('BESTONET/EASTWIND/EASTWIND.SCN', '2149f4e565f5799bd60c5c27be56c3ab631e95161f81be2fd93a2453bb929eae',
     '584x386 404x114 320x106 320x106 640x480 600x211 640x480', 160579, -1, 0, 45),
    ('BESTONET/GULFWAR/GULFWAR.SCN', '6cfbd2ad97ac2aea7d3a0ce6efa1a9761dcc1676f36f7033f481fc26a3ec6e29',
     '520x246 320x86 332x106 320x106 640x480 600x211 640x480', 91673, -1, 0, 9),
    ('BESTONET/KESH/KESH.SCN', '37a37d4d6669829d48753bea70136238b29748d7dd0f35763bba1a07c1136486',
     '520x426 561x260 320x106 320x106 640x480 600x211 640x480', 161891, -1, 0, 9),
    ('BESTONET/REBEL/REBEL.SCN', '56b35fc34f2ea9061cea3edd50b9557ed54ea4d99e07bc240dfb28cf3511e9b2',
     '500x126 640x480 320x106 320x106 640x480 600x211 640x480', 73463, -1, 0, 9),
    ('BESTONET/ZEUS/ZEUS.SCN', 'fd92a8be52d4976e340e077cab3bd3df8183dfb355a5af5640805ddd56ab9fc7',
     '582x386 640x480 320x106 320x106 640x480 600x211 640x480', 146971, -1, 0, 9),
    ('CIVILWAR/CIVILWAR.SCN', 'cea769f8f1e615e10ba6be56c2604bfebc210be9582a745600192c13a69df52f',
     '584x466 412x106 320x106 320x106 460x146 460x146 640x480', 110121, 100093, 26, 9),
    ('DINOSAUR/DINOSAUR.SCN', '804bdae955ef30f19e8aeb7a7fcd25cfea1473080d463cecc4aa58189552b3e4',
     '490x226 640x480 320x106 320x106 640x480 340x86 640x480', 140287, 137145, 8, 9),
    ('DISCOVER/DISCOVER.SCN', '7ede77bfd9b7db27840d2e22827d40e684415c63f5e78c75a4f3c2fdbfedd1e9',
     '530x426 640x480 320x106 320x106 640x480 600x211 640x480', 147355, 144697, 8, 9),
    ('ICEPLNET/ICEPLNET.SCN', 'd45da05570c2e7d5cbebd7432d911369ac0797bb84537cd7e390cfe676497528',
     '560x426 640x480 320x106 320x106 640x480 340x86 640x480', 142270, 140529, 5, 9),
    ('INDEPEND/INDEPEND.SCN', 'c3575b2ea9f58493d2f2066dcba4affc44acce9bd93eb16e21ed71d27c3a784f',
     '584x466 590x255 320x106 320x106 640x480 600x211 640x480', 114056, 98183, 49, 9),
    ('JIHAD/JIHAD.SCN', 'ca028014337d37ee4a72c2ce56364abb5108d33acb9e7287feae697907d4ffdb',
     '528x426 640x480 320x106 320x106 640x480 600x211 640x480', 143641, 143031, 2, 9),
    ('MARS/MARS.SCN', 'c279628c2e89e574995085bb24662bf0dbd25417e48cc3bd98640099a92505eb',
     '490x386 640x480 320x106 320x106 640x480 340x86 640x480', 153183, 137457, 21, 9),
    ('MIDGARD/MIDGARD.SCN', '8e185980a0c514c7c8ba19685fcc0b342fb1a4657a70e013d5315df66b617bea',
     '582x286 640x480 320x106 320x106 640x480 340x86 640x480', 169445, 152117, 51, 9),
    ('MOMJR/MOM_JR.SCN', '686a68a0590d2cf951e63984f46e81061cff01851d79a2c70d09642d4607e279',
     '667x486 640x480 320x106 320x106 640x480 340x86 640x480', 46300, 43563, 7, 9),
    ('MONGOL/MONGOL.SCN', 'c273871eb407ad52bfaaa127b398c882ffe04e5b8b421f1573d30e76ea30a2f2',
     '380x106 640x480 320x106 380x106 640x480 600x211 640x480', 157599, -1, 10, 9),
    ('MOOJR/MOO_JR.SCN', '762c0974410083049b1b39ec0b4d2c0ef2341a1cb429bca640ee109534d09d07',
     '380x106 640x480 320x106 380x106 640x480 600x211 640x480', 70339, -1, 6, 9),
    ('NAPOLEON/NAPOLEON.SCN', '8dbf5bbbd24c872e76fe479be11cb6cff02615e6c6ab77be257bcb04f95c3f9f',
     '662x466 412x106 320x106 320x106 640x480 340x86 640x480', 154314, 149619, 13, 45),
    ('NEWWORLD/NEWWORLD.SCN', '22cefc379c63f6202bfe3ed869e2488c941861e028f98e7964e8c12c501f745d',
     '777x446 640x480 320x106 320x106 640x480 340x86 640x480', 81057, 80077, 3, 9),
    ('SAMURAI/SAMURAI.SCN', 'e4bc3345659f081afccca80938a3a182d03e1ce3bd996d4d28b88e4ad67d56b5',
     '490x226 640x480 320x106 320x106 640x480 340x86 640x480', 102975, 101067, 6, 9),
    ('VERNE/VERNE.SCN', 'fbcb7dfd46f66e1c7821847fb812c10d71b3968e9b740b48b1f262c13be24248',
     '470x466 504x130 320x106 320x106 640x480 600x211 640x480', 173828, 147315, 67, 9),
    ('WW1/WW1.SCN', '39abc608d63ae649f1ffc9e08d446c6dcb543841ab25103870f9e3a8a63d990b',
     '520x406 504x130 320x106 320x106 640x480 600x211 640x480', 156783, 152005, 14, 9),
    ('WW79/WW79.SCN', '87099334f7c4e26e90bd9f4366dcf4178828dc95846f05e1777ef68eeca5d5b3',
     '584x406 460x140 320x106 320x106 640x480 600x211 640x480', 161787, 161177, 2, 9),
    ('X-COM/X-COM.SCN', '937d9250a04931d3043bb706e27e5669bed6f8b8df9413c4579122a871c08565',
     '518x426 640x480 320x106 320x106 640x480 600x211 640x480', 157227, 145281, 33, 9),
)


def inventory(game):
    actual = {p.relative_to(game/"SCENARIO").as_posix().upper()
              for p in (game/"SCENARIO").rglob("*") if p.suffix.lower() == ".scn"}
    expected = {row[0].upper() for row in CATALOG}
    if len(expected) != len(CATALOG) or expected != actual:
        raise ValueError(f"Review scenario inventory: {sorted(expected ^ actual)}")


def exercise(exe, game, work, row):
    name, sha, sizes, length, evnt, count, prompts = row
    file = "SCENARIO/" + name
    src = checked_file(game, file, sha)
    script = src.parent / "EVENTS.TXT"
    triggers = re.findall(rb"(?im)^@IF\b", script.read_bytes()) if script.exists() else []
    if len(triggers) != count:
        raise ValueError(f"Unexpected script inventory at {script}")
    intro, stage, saved, level, turn, advisor, last = (
        tuple(map(int, item.split("x"))) for item in sizes.split())
    target = Path(file).parent / "probe.sav"
    output = [f"Campaign case {name} save"]
    events = MENU + f"""
5400 click 24 55 10
6100 open {file}
6200 click 28 40 12
9800 shot 0 scenario.bmp"""
    events += "".join(f"\n{11000 + 7500*i} key 0 13" for i in range(7))
    events += "\n75000 shot 0 stage.bmp"
    events += "".join(f"\n{80200 + 8000*i} key 0 13" for i in range(prompts))
    t = 80000 + prompts*8000
    events += f"""
{t} save {target.as_posix()}
{t+850} ctrl 1
{t+1050} key 0 83
{t+1300} ctrl 0
{t+6500} shot 0 saved.bmp
{t+8200} key 0 13
{t+14500} shot 0 final.bmp
{t+16000} end"""
    a, log = run_case(exe, game, work, events, SCREENS | {
        "scenario": intro, "stage": stage, "saved": saved, "final": (640, 480)}, timeout=150, announce=False)
    log = log.replace("\\", "/")
    if f"[dialog] open {file}" not in log or f"[dialog] save {target.as_posix()}" not in log:
        raise AssertionError(f"Scenario/save selection mismatch at {a}")
    if count and "[SCENARIO] EVENTS.TXT" not in log.upper():
        raise AssertionError(f"No event resource opened for {name}")
    path = a/"game"/target
    data = path.read_bytes()
    if len(data) != length or data.find(b"EVNT") != evnt or not data.startswith(b"CIVILIZE"):
        raise AssertionError(f"Unexpected scenario save {path} size {len(data)} EVNT {data.find(b'EVNT')}")
    output.extend([f"Replay: {a}", f"Campaign case {name} reload"])
    events = MENU + f"""
5400 click 25 55 10
5850 shot 20 select.bmp
6100 open {target.as_posix()}
6200 click 28 40 12
8000 shot 30 level.bmp
8600 key 0 13
18200 key 0 13
24500 shot 0 turn.bmp
26200 key 0 114
32500 shot 0 advisor.bmp
34200 key 0 27
42200 key 0 13
50200 key 0 13
58200 key 0 13
64500 shot 0 last.bmp
66000 end"""
    b, log = run_case(exe, game, work, events, SCREENS | {
        "select": SCREENS["menu"], "level": level, "turn": turn, "advisor": advisor, "last": last},
        saved=path, save_path=target, timeout=150, announce=False)
    if (f"[dialog] open {target.as_posix()}" not in log.replace("\\", "/")
            or (b/"game"/target).read_bytes() != data):
        raise AssertionError(f"Scenario save did not survive relaunch in {b}")
    if (src.parent/"RULES.TXT").is_file() and "[SCENARIO] RULES.TXT" not in log.upper():
        raise AssertionError(f"Lost custom rules on reload in {b}")
    return "\n".join([*output, f"Replay: {b}"])


def check(exe, game, work):
    inventory(game)
    # The two halves of each pair share only the intended saved file.
    # Emit the ordered case list even if different desktops finish first.
    with ThreadPoolExecutor(max_workers=3) as pool:
        for result in pool.map(lambda row: exercise(exe, game, work, row), CATALOG):
            print(result, flush=True)
    print(f"Verified {len(CATALOG)} scenarios and reloads, {sum(r[5] for r in CATALOG)} triggers inventoried.")
