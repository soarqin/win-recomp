"""Carry only saves written through the preceding replay's own menu."""
import hashlib

from common import replay
from .smoke import case


def clicks(start, stop, step, x=270, y=135):
    return "".join(f"{i} click {x} {y}\n" for i in range(start, stop + 1, step))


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
             + "27000 shot battlefield.bmp\n28000 menu 40050\n28700 click 320 195\n"
             "35000 shot marched.bmp\n36000 end")
    run(city, xinye, {"roster": "13f52b55", "battle2": "fb65a725", "battlefield": "5e977de5",
                      "marched": "bfb9d895"})
    for x, y, name, digest in [(544, 288, "arms", "977d9d35"), (478, 258, "meeting", "1d948c65"),
                               (310, 323, "map", "62f92045"), (315, 194, "council", "452e0415")]:
        case(exe, game, work, load + f"1100 click {x} {y}\n1600 shot {name}.bmp\n1700 end", {name: digest}, city)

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
    for gold, item, receipt in [(99, "2a294265", "9f2a88c5"), (100, "d2151195", "1596f385"),
                                (101, "20828795", "c2bbd6c5")]:
        source = replay.directory(work, "gold-") / "ROUND.E2S"
        data = bytearray(city.read_bytes())
        data[2070:2072] = gold.to_bytes(2, "little")
        source.write_bytes(data)
        result = run(source, purchase, final | {"item": item, "buy": receipt}, prepared=True)
        expected = (gold - 100, 0) if gold >= 100 else (gold, 255)
        if wallet(result) != expected:
            raise AssertionError((result, expected))


def wallet(path):
    data = path.read_bytes()
    if len(data) != 20051:
        raise ValueError(path)
    return int.from_bytes(data[2070:2072], "little"), data[6751]
