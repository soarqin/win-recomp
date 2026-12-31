"""Carry only saves written through the preceding replay's own menu."""
import hashlib

from common import replay
from .smoke import case

CITY = "e19ef4a2cde057e5241d17385bce39ff71c2ac149e97193765af557706960325"


def checked(path, digest):
    data = path.read_bytes()
    if len(data) != 20051 or hashlib.sha256(data).hexdigest() != digest:
        raise AssertionError(f"Unexpected EKD2 state: {path}")
    return data


def clicks(start, stop, step, x=270, y=135):
    return "".join(f"{i} click {x} {y}\n" for i in range(start, stop + 1, step))


def menus(start, step, commands):
    return "".join(f"{start + i*step} menu {cmd}\n" for i, cmd in enumerate(commands))


def campaign(load, saved, run):
    positions = [(495, 350), (478, 203), (448, 187), (415, 169), (384, 151),
                 (193, 345), (160, 326), (128, 310), (96, 295)]
    talks = ""
    for i, (x, y) in enumerate(positions):
        poll = 1200 + i * 900
        talks += f"{poll} click {x} {y}\n" + clicks(poll + 230, poll + 650, 60)
    changes = [
        (talks + "9200 shot hall.bmp\n9400 menu 40007\n9700 end", "hall", "2338c515"),
        ("1200 click 287 250\n" + clicks(1500, 5100, 40) +
         "5400 shot messenger.bmp\n5500 menu 40007\n6000 end", "messenger", "5a44f995"),
    ]
    for script, name, checksum in changes:
        saved = run(saved, load + script, {name: checksum})
    return saved


def check(exe, game, work, load, saved):
    def run(source, script, frames, *, prepared=False):
        result, log = case(exe, game, work, script, frames, source, prepared=prepared)
        if ("[file] save dialog -> ROUND.E2S" not in log or "[file] create ROUND.E2S " not in log
                or result.stat().st_size != 20051 or result.read_bytes() == source.read_bytes()):
            raise AssertionError(result)
        print(f"Save: {result} {hashlib.sha256(result.read_bytes()).hexdigest()}", flush=True)
        return result

    ready = campaign(load, saved, run)
    deploy = load + "1200 click 490 350\n" + clicks(1550, 5700, 44) + "6000 shot goal.bmp\n"
    battle = deploy + "6100 click 430 180\n" + clicks(6450, 9250, 55, 310, 229)

    encounters = [
        (menus(9600, 250, (40063, 40062, 40065, 40064, 40055, 40056, 40057, 40058, 40059, 40008, 40009,
                           40011, 40010, 40054, 40053, 40061, 40060, 40068, 40067, 40111, 40110, 40155))
         + "15400 shot conditions.bmp\n16000 end", {"conditions": "d293c085"}),
        ("9600 menu 40151\n10000 shot forces.bmp\n10500 click 90 60\n11300 right 250 170\n"
         "12200 menu 40153\n12500 shot list.bmp\n12700 click 132 69\n13300 shot officer.bmp\n13800 end",
         {"forces": "b39db4f5", "list": "940c67e5", "officer": "6381af95"}),
        ("9600 menu 40154\n10000 shot mini.bmp\n10200 click 311 162\n11000 click 317 224\n"
         "11900 shot enemy.bmp\n13000 end", {"mini": "fcb00575", "enemy": "27fec885"}),
        ("9600 menu 40150\n10000 shot units.bmp\n10500 end", {"units": "9f7360d5"}),
        ("9600 menu 40152\n10000 shot info.bmp\n10200 click 160 72\n10700 shot general.bmp\n10900 end",
         {"info": "c4c41685", "general": "bd08c2b5"}),
        ("9600 menu 40051\n10000 shot retreat.bmp\n10100 click 319 225\n11000 shot again.bmp\n13000 end",
         {"retreat": "8f892685", "again": "d2eb9ba5"}),
    ]
    turns = ""
    frames = {}
    for i, digest in enumerate(("d5c94e05", "c8b88815", "d99690c5", "65b43cc5", "4d4d3515")):
        start = 9600 + 7000*i
        turns += f"{start} menu 40050\n{start+400} click 320 195\n{start+6900} shot move{i}.bmp\n"
        frames[f"move{i}"] = digest
    turns += clicks(44600, 53000, 55, 280, 130) + "54000 shot city.bmp\n54200 menu 40007\n55000 end"
    encounters.append((turns, frames | {"city": "0e82cbd5"}))
    for script, expected in encounters:
        result = run(ready, battle + script, {"goal": "b82d76d5"} | expected)
        log = (result.parents[1] / "replay.log").read_bytes()
        for key in (b"HEXZMAP.E2", b"CHR_ATT.E2", b"[dialog] confirm selection", b"[dialog] save before battle"):
            if key not in log:
                raise AssertionError((key, result))
    city = result
    run(city, load + "1100 click 310 323\n1750 click 270 226\n2100 click 288 194\n"
        + clicks(2400, 5900, 52) + "6100 shot longzhong.bmp\n6300 menu 40007\n6500 end",
        {"longzhong": "6636d8e5"})
    roster = "".join(f"{10300+200*i} hold {40+56*i} 80\n{10350+200*i} drag 520 143\n" for i in range(6))
    xinye = (load + "1100 click 315 194\n" + clicks(1750, 4500, 56) + "4750 click 493 350\n"
             + clicks(5100, 9900, 55) + roster + "11600 shot roster.bmp\n11800 click 590 20\n"
             "12200 click 288 195\n" + clicks(12700, 21000, 55)
             + "21500 shot battle2.bmp\n22000 click 430 180\n" + clicks(22300, 26300, 70)
             + "27000 shot battlefield.bmp\n")
    orders = xinye + clicks(28000, 29000, 500, 368, 216) + "30000 click 178 216\n31000 shot orders.bmp\n"
    run(city, orders + "31200 click 280 208\n32100 shot tactics.bmp\n32500 click 280 230\n"
        "33300 shot fire.bmp\n34000 end", {"orders": "9e9ae195", "tactics": "af1a7cc5", "fire": "767ee905"})
    run(city, orders + "31200 click 280 226\n32100 shot items.bmp\n34000 end",
        {"orders": "9e9ae195", "items": "e703f775"})
    xinye += "28000 menu 40050\n28700 click 320 195\n35000 shot marched.bmp\n"
    field = {"roster": "13f52b55", "battle2": "fb65a725", "battlefield": "5e977de5", "marched": "bfb9d895"}
    attack = xinye + "36000 menu 40050\n36400 click 320 195\n43800 shot contact.bmp\n"
    struck = run(city, attack + clicks(44000, 45500, 500, 320, 120) +
                 "47000 click 320 120\n48500 click 232 121\n49200 shot target.bmp\n49800 click 272 120\n"
                 "50100 shot hit.bmp\n50500 click 272 120\n56200 shot cleared.bmp\n57000 end",
                 field | {"contact": "5aed0ed5", "target": "932ad845", "hit": "40313ca5", "cleared": "ca9be225"})
    log = (struck.parents[1] / "replay.log").read_bytes().split(b"[event] 48500 ")[-1]
    if b"TAIKYAKU.WAV" not in log.partition(b"KOUGEKIC.WAV")[2]:
        raise AssertionError(f"Missing attack or withdrawal in {struck}")
    turns = "".join(f"{p} menu 40050\n{p+400} click 320 195\n" for p in range(36000, 68001, 8000))
    lost = run(city, xinye + turns + "74800 shot zhou.bmp\n" + clicks(75000, 77700, 60)
               + "80000 menu 40050\n80400 click 320 195\n" + clicks(82000, 84160, 540, 320, 195)
               + "84560 shot loss.bmp\n" + clicks(84700, 90400, 65, 320, 195)
               + "91000 shot retry.bmp\n92000 click 430 180\n" + clicks(92300, 96300, 70)
               + "97000 shot resumed.bmp\n97500 end",
               field | {"zhou": "463b1e25", "loss": "8ae48bd5", "retry": "fb65a725", "resumed": "e5c8bd45"})
    if (lost.read_bytes() != struck.read_bytes()
            or (lost.parents[1] / "replay.log").read_bytes().count(b"HEXZMAP.E2") != 4):
        raise AssertionError(f"Expected a fresh battle from the same deployment at {lost}")
    _, log = case(exe, game, work, load + "1200 menu 40073\n1500 shot back.bmp\n1700 menu 40002\n"
                  "2100 shot officers.bmp\n2300 end", {"back": "0e82cbd5", "officers": "9454db25"}, city)
    if any(key not in log for key in ("dlgproc=seg7:1412", "EndDialog(result=1)", "dialog loop exit: ended=1",
                                      "[event] 1700 menu 40002 focus=1")):
        raise AssertionError("About dialog did not close")
    case(exe, game, work, load + menus(1200, 260, (40013, 40015, 40014, 40012, 40019, 40018, 40021,
                                                 40020, 40081, 40085, 40068, 40067, 40005))
         + "4880 shot options.bmp\n5100 end", {"options": "0e82cbd5"}, city)
    case(exe, game, work, load + "1200 menu 40017\n1600 shot small.bmp\n2000 menu 40016\n"
         "2350 shot large.bmp\n2600 menu 40005\n3250 shot hint.bmp\n3650 end",
         dict.fromkeys(("small", "large", "hint"), "0e82cbd5"), city)
    for x, y, name, digest in [(544, 288, "arms", "977d9d35"), (478, 258, "meeting", "1d948c65"),
                               (310, 323, "map", "62f92045"), (315, 194, "council", "452e0415")]:
        case(exe, game, work, load + f"1100 click {x} {y}\n1600 shot {name}.bmp\n1700 end", {name: digest}, city)

    sword = load + ("1100 click 544 288\n1750 click 486 323\n2400 click 270 135\n3300 hold 483 77\n"
                    "3350 drag 41 76\n3650 shot warning.bmp\n")
    for x, digest, balance, item in [(460, "0f4e3045", 500, 255), (405, "977ed975", 300, 48)]:
        result = run(city, sword + f"3800 click {x} 197\n4190 shot stock.bmp\n4450 click 590 20\n"
                     "4900 click 275 135\n5300 shot shop.bmp\n5400 menu 40007\n5900 end",
                     {"warning": "964c53d5", "stock": digest, "shop": "66b138c5"})
        if wallet(result) != (balance, item):
            raise AssertionError(f"Unexpected short sword receipt at {result}")
    case(exe, game, work, load + "1200 shot shop.bmp\n1400 menu 40002\n1800 click 123 70\n"
         "2100 shot status.bmp\n2200 click 416 127\n2540 shot sword.bmp\n2900 end",
         {"shop": "66b138c5", "status": "e1b166f5", "sword": "d6fa1565"}, result)

    purchase = load + """1100 click 191 288
1750 click 150 330
2400 click 270 135
3000 hold 483 77
3050 drag 41 82
3200 shot item.bmp
3300 click 320 224
3600 shot buy.bmp
3800 click 590 20
4100 shot done.bmp
4300 click 275 135
4700 shot leave.bmp
5000 menu 40007
5500 end"""
    final = {"done": "dbb31f95", "leave": "e05a54f5"}
    purchased = run(city, purchase, final | {"item": "06bfc6a5", "buy": "96000215"})
    if wallet(city) != (500, 255) or wallet(purchased) != (400, 0):
        raise AssertionError("Expected a 100 gold purchase")
    case(exe, game, work, load + """1200 menu 40002
1550 shot generals.bmp
1700 click 123 70
1930 shot status.bmp
2050 click 416 127
2400 shot bag.bmp
2600 end""", {"generals": "3a8206f5", "status": "c88dc0b5", "bag": "29be66b5"}, purchased)
    original = checked(city, CITY)
    for gold, item, receipt in [(99, "2a294265", "9f2a88c5"), (100, "d2151195", "1596f385"),
                                (101, "20828795", "c2bbd6c5")]:
        source = replay.directory(work, "gold-") / "ROUND.E2S"
        data = bytearray(original)
        data[2070:2072] = gold.to_bytes(2, "little")
        source.write_bytes(data)
        result = run(source, purchase, final | {"item": item, "buy": receipt}, prepared=True)
        expected = (gold - 100, 0) if gold >= 100 else (gold, 255)
        if wallet(result) != expected:
            raise AssertionError((result, expected))
    # Keep the original fan in slot zero. Copy the purchased scroll into the free slots.
    for count, balance, item, receipt in [(13, 400, "06bfc6a5", "96000215"), (14, 500, "fa80c775", "96ef3435")]:
        source = replay.directory(work, "inventory-") / "ROUND.E2S"
        data = bytearray(original)
        data[6751:6751+count] = purchased.read_bytes()[6751:6752] * count
        source.write_bytes(data)
        result = run(source, purchase, final | {"item": item, "buy": receipt}, prepared=True)
        if wallet(result) != (balance, 0) or result.read_bytes()[6750:6765] != original[6750:6751] + bytes(14):
            raise AssertionError(f"Unexpected inventory at {result}")
    return city


def wallet(path):
    data = path.read_bytes()
    if len(data) != 20051:
        raise ValueError(path)
    return int.from_bytes(data[2070:2072], "little"), data[6751]
