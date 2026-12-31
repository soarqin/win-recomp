"""Script tests on private Atlantis copies. Every substituted script is special."""
import struct
from pathlib import Path

from .campaign import LOAD, MAP, SAVED, sequence
from .smoke import MENU, SCREENS, run_case

FILE = "SCENARIO/ATLANTS/ATLANTIS.SCN"
CHECK = Path("SCENARIO/ATLANTS/check.sav")


def event(turn, command):
    return (f"@BEGINEVENTS\n@IF\nTURN\nturn={turn}\n@THEN\n{command}\n"
            "@ENDIF\n@ENDEVENTS\n").replace("\n", "\r\n").encode("gbk")


def start(exe, game, work, name, script):
    print(f"Campaign case event {name}", flush=True)
    setup = MENU + f"""
5400 click 24 55 10
6100 open {FILE}
6200 click 28 40 12
9800 shot 0 scenario.bmp"""
    setup += "".join(f"\n{11000+i*7500} key 0 13" for i in range(7))
    setup += "\n75000 shot 0 stage.bmp"
    steps = [(13, None, None)]*9 + [(("save", "event"), "saved", SAVED), (13, None, None)]
    events, screens = sequence(steps, 80000, 8000)
    folder, log = run_case(exe, game, work, setup + "\n" + events,
                           SCREENS | {"scenario": (582, 466), "stage": MAP} | screens,
                           special=True, event_script=script)
    if "[scenario] EVENTS.TXT" not in log or "[dialog] save event.sav" not in log:
        raise AssertionError(f"No event load or save at {folder}")
    return folder/"game/event.sav"


def state(path, turn):
    data = path.read_bytes()
    if b"EVNT" not in data or struct.unpack_from("<H", data, 28)[0] != turn:
        raise AssertionError(f"Missing event state or wrong turn in {path}")
    return struct.unpack_from("<H", data, 0x24cc-4*0x594)[0], struct.unpack_from("<H", data, 58)[0]


def check(exe, game, work):
    ledgers = []
    for amount in (0, 431):
        script = event(2, f"CHANGEMONEY\nreceiver=Europeans\namount={amount}")
        save = start(exe, game, work, f"turn 2 grant {amount}", script)
        if state(save, 1) != (11, 37):
            raise AssertionError(f"Premature grant in {save}")
        print(f"Campaign case reload grant {amount}", flush=True)
        events, screens = sequence([(32, None, None)]*24 + [
            (("save", "next"), "saved", SAVED), (13, "map", MAP)], 18000, 5200)
        prefix = LOAD.replace("round.sav", CHECK.as_posix())
        folder, log = run_case(exe, game, work, prefix+"\n"+events, SCREENS | screens,
                               saved=save, save_path=CHECK, special=True, event_script=script)
        if f"[dialog] open {CHECK.as_posix()}" not in log.replace("\\", "/"):
            raise AssertionError(f"Wrong save loaded in {folder}")
        automatic, = [p for p in (folder/"game").glob("*.sav", case_sensitive=False) if p.name.lower() not in {
            "tutorial.sav", "next.sav"}]
        ledgers.append((state(automatic, 2)[0], state(folder/"game/next.sav", 4)[0]))
    if ledgers != [(12, 14), (443, 445)]:
        raise AssertionError(f"Expected one grant of 431 on turn 2, got {ledgers}")

    create = event(1, "CREATEUNIT\nowner=Europeans\nunit=战士\nveteran=true\n"
                      "homecity=none\nlocations\n79,45\nendlocations")
    if state(start(exe, game, work, "unit creation", create), 1) != (11, 38):
        raise AssertionError("Turn 1 must add one unit without a grant")
    print("Turn trigger, troop creation and treasury controls passed.")
