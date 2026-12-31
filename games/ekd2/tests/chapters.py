"""Exercise campaign scripts in independent, menu-loaded processes."""
import shutil
import struct
from concurrent.futures import ThreadPoolExecutor

from common import replay
from .checkpoints import BATTLES, SCENES
from .smoke import case
from .survey import CITY, checked, clicks

EPILOGUE = {
    2: ("f3ff8245", "155b0f45"),
    3: ("5abfe345", "644a5725"),
    4: ("08730b65", "7b3495a5"),
    5: ("475199a5", "7a6e0bc5"),
    6: ("18390ee5", "8106fdd5"),
    7: ("18390ee5", "8106fdd5"),
    8: ("17b002c5", "644a5725"),
}
NORMALIZED = {
    (0, 0): "4702daeaf04e15cdb314f454548d02aca7fb215ce4c8bc8e40331afd2df2ac1e",
    (1, 1): "c1ed1d30ce268d88c2e310aaaf0164d85da38b1805b63a6e2f8147ff5f120996",
    (3, 0): "565dd9c3360f8d71759daa8479c1d60b74e844ea88e50f93c67ee7d25c3936f2",
}


def prepare(work, source, point, row=0):
    bank, part, scene = point
    ending = (bank, part) == (5, 3) and 2 <= scene <= 9 and row == 0
    start = (bank, part) in SCENES and scene == row == 0
    if not (start or ending or point in BATTLES and row == BATTLES[point][0]):
        raise ValueError((point, row))
    data = bytearray(checked(source, SCENES[5, 2][-1] if ending else CITY))
    # The loader at 004:54B2 restores the event header and a separate decoded command.
    struct.pack_into("<4H", data, 0, bank, part, scene, row)
    data[784:818] = bytes(34)
    struct.pack_into("<H", data, 796, 0xffff)
    copy = replay.directory(work, "chapter-") / "ROUND.E2S"
    copy.write_bytes(data)
    return copy


def deploy(start, count):
    return "".join(f"{p} hold {40 + 56*(i % 7)} {80 + 70*(i // 7)}\n{p+50} drag 470 90\n"
                   for i in range(count) for p in [start + 245*i])


def orders(point, row, phase):
    if point == (1, 1, 8):
        return (clicks(1100, 8700, 55) + "9100 click 228 329\n" + clicks(9460, 13800, 55)
                + deploy(15400, 10) + "17900 shot team.bmp\n18100 click 590 20\n18600 click 288 195\n"
                + clicks(18900, 25500, 55) + "26100 shot goal.bmp\n26500 click 430 180\n"
                + clicks(26800, 31200, 70) + "31600 shot field.bmp\n31800 end")
    if point == (1, 2, 9):
        return (clicks(1100, 9600, 55) + "10300 click 481 208\n" + clicks(10600, 14900, 55)
                + deploy(15400, 4) + "16300 shot team.bmp\n17000 click 590 20\n17500 click 288 195\n"
                + clicks(17800, 24300, 55) + "24700 shot goal.bmp\n24900 click 430 180\n"
                + clicks(25300, 30900, 70) + "31500 shot field.bmp\n31700 end")
    delay = 1400 if row else 0
    count = {(0, 1, 3): 0, (0, 1, 4): 0, (2, 2, 1): 5, (2, 3, 5): 7}.get(point, 10)
    script = ((clicks(950, 3200, 55) if row else "") + deploy(2200 + delay, count)
              + f"{5300+delay} shot team.bmp\n{5500+delay} click 590 20\n{5900+delay} click 288 195\n"
              + clicks(6250 + delay, 14200 + delay, 55)
              + f"{14800+delay} shot goal.bmp\n{15000+delay} click 430 180\n"
              + clicks(15400 + delay, 20400 + delay, 70))
    if point == (0, 2, 0):
        return script + "22200 menu 40154\n23100 shot field.bmp\n23400 end"
    script += f"{21000+delay} shot field.bmp\n"
    if phase:
        return script + "22100 menu 40050\n22500 click 320 195\n32300 shot phase.bmp\n32500 end"
    return script + f"{21400+delay} end"


def check(exe, game, work, load, city):
    def play(bank, saved, events, frames, *, write=False, movie=False):
        result, log = case(exe, game, work, load + events, frames, saved,
                           prepared=True, movie=movie, announce=False)
        for kind in "DM":
            if f"[file] open C:SNR{bank}{kind}.e2 " not in log:
                raise AssertionError(f"Wrong scenario at {result}")
        if write and ("[file] save dialog -> ROUND.E2S" not in log or "[file] create ROUND.E2S " not in log):
            raise AssertionError(f"No new save at {result}")
        return result, log

    def scene(pair):
        first, settled, restored, digest = SCENES[pair]
        source = prepare(work, city, (*pair, 0))
        result, _ = play(pair[0], source, "850 shot firstscene.bmp\n" + clicks(1100, 8700, 55)
                         + "9100 shot settled.bmp\n9400 menu 40007\n9900 end",
                         {"firstscene": first, "settled": settled}, write=True)
        state = checked(result, digest)
        if struct.unpack_from("<HH", state) != pair:
            raise AssertionError(result)
        runs = [result]
        reload = "1200 shot restored.bmp\n1500 menu 40007\n1850 end"
        for _ in range(2 if pair in NORMALIZED else 1):
            again, _ = play(pair[0], runs[-1], reload, {"restored": restored}, write=True)
            checked(again, NORMALIZED.get(pair, digest))
            runs.append(again)
        if runs[-1].read_bytes() != runs[-2].read_bytes():
            raise AssertionError(f"Unstable round trip at {runs[-1]}")
        return runs

    def battle(point):
        row, team, goal, field, phase = BATTLES[point]
        source = prepare(work, city, point, row)
        frames = {"team": team, "goal": goal, "field": field}
        if phase:
            frames["phase"] = phase
        result, log = play(point[0], source, orders(point, row, phase), frames)
        if "HEXZMAP.E2" not in log or "CHR_IDO.E2" not in log:
            raise AssertionError(f"No battlefield at {result}")
        return [result]

    def announce(runs):
        for path in runs:
            print(f"Replay: {path.parents[1]}", flush=True)

    # Use private desktops in parallel, but keep the log order independent of scheduling.
    with ThreadPoolExecutor(max_workers=4) as pool:
        for pair, runs in zip(SCENES, pool.map(scene, SCENES), strict=True):
            announce(runs)
            if pair == (5, 2):
                luoyang = runs[0]
        for runs in pool.map(battle, BATTLES):
            announce(runs)

    for index, (first, last) in EPILOGUE.items():
        source = prepare(work, luoyang, (5, 3, index))
        stop, shot = (5900, 6050) if index < 6 else (2900, 3120)
        result, _ = play(5, source, "850 shot entry.bmp\n" + clicks(1100, stop, 53)
                         + f"{shot} shot dialogue.bmp\n{shot+150} end",
                         {"entry": first, "dialogue": last}, write=index == 2)
        if index == 2:
            checked(result, "bd68185eda3297321b4b59ef3af136df51b474ae4e6e36abfbfe89044f27a194")
        announce([result])

    if ((game / "@ND.AVI").is_file() or (game / "END.AVI").is_file()) and shutil.which("ffmpeg"):
        source = prepare(work, luoyang, (5, 3, 9))
        result, log = play(5, source, "850 shot story.bmp\n" + clicks(1100, 4200, 53)
                           + "5600 movie 1 220\n6000 movie 2 260\n9900 end",
                           {"story": "78ed8cb5"}, write=True, movie=True)
        if "[video] open @ND.AVI result=0" not in log:
            raise AssertionError(result)
        checked(result, "21e824df173ce225907a178468d67d07357b78ebfe23609e27586033e7008800")
        announce([result])
    else:
        print("Ending AVI skipped (requires @ND.AVI or END.AVI and FFmpeg)")
