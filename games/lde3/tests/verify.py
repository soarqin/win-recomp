"""Drive the game's own serializer and resume in a new process."""
import hashlib
import os
import re
import shutil
import subprocess

from common import replay
from common.assets import stage_binary
from common.tests.differential import compare_pe
from games.lde3.generate import IMAGE, FINALIZERS, package_assets
from games.lde3.import_save import import_save
from games.lde3.tests import entries, survey
from games.lde3.tests.smoke import WORLD, check as smoke

START = WORLD + """
72 button 1
76 wait 1064
80 button 1
84 wait 1034
88 button 1
262 advance
280 list
285 frame
295 menu 57665
302 wait 1
304 list
305 shot
308 button 1
"""
RESUME = """
3 list
5 frame
8 menu 57665
12 wait 1
16 button 2
23 list
25 menu 57665
30 wait 1
34 button 1
"""


TOWN = """
3 list
5 frame
8 menu 32827
15 list
17 shot
20 key 27
30 list
35 menu 32898
44 list
46 shot
48 key 27
55 list
60 menu 32841
80 list
85 frame
110 menu 32840
140 list
145 frame
154 menu 57665
160 wait 1
165 button 1
"""
PARTY = "01610b2449f089793cffd8fcbb1e21d264d3a04a181cce2fc62d3389ed410d45"


def campaign(exe, game, work, previous=None, *, legacy=False, route=None):
    name = route.name if route else "party" if legacy else "resume" if previous else "campaign"
    run = replay.directory(work, name + "-")
    print(f"Campaign: {run}", flush=True)
    package_assets(game, run)
    stage_binary(exe, run)
    if previous:
        shutil.copyfile(previous / "lde3.cfg", run / "lde3.cfg")
        shutil.copytree(previous / "saves", run / "saves")
    else:
        shutil.copyfile(work / "offline.cfg", run / "lde3.cfg")
    if legacy:
        import_save(game, run)
    if route and route.menu_load:
        (run / "saves/lde3s.le3").rename(run / "incoming.le3")
    (run / "lde3.ini").write_text("[Switch]\nMovie=0\nMusic=0\nSE=0\nCDDA=0\n", encoding="ascii")
    script = run / "input.txt"
    events = route.events if route else TOWN if legacy else RESUME if previous else START
    script.write_text(events.strip() + "\n", encoding="ascii")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("RECOMP_", "WINPORT_", "NATIVE32_"))}
    env.update(WINPORT_TEST="1", RECOMP_DISPATCH_STRICT="1")
    log = run / "replay.log"
    with log.open("wb") as out:
        result = subprocess.run([run / exe.name, "--replay", script.name], cwd=run, env=env,
                                stdout=out, stderr=subprocess.STDOUT, timeout=120)
    text = log.read_bytes().decode("ascii", "replace").replace("\r", "")
    last = route.last_event if route else f"{165 if legacy else 34 if previous else 308} button 1"
    evidence = ["[menu] 32835 ", "[frame]", "[quit] 0", "[exit] 1 live=0", f"[event] {last} "]
    written = r"[file] write saves\lde3s.le3 ok"
    if route == survey.BATTLE:
        if written in text or hashlib.sha256((run / "saves/lde3s.le3").read_bytes()).hexdigest() != PARTY:
            raise AssertionError(f"Battle abort changed the saved world in {run}")
    else:
        evidence.append(written)
    if legacy:
        evidence.append(r"[file] read saves\lde3s.le3 ok")
        if route not in (survey.ENTER, survey.BATTLE):
            if hashlib.sha256((run / "saves/lde3s.bak").read_bytes()).hexdigest() != PARTY:
                raise AssertionError(f"Original world changed before load in {run}")
    if route:
        evidence.extend(route.checkpoints)
        if route in (survey.SHOPS, survey.PURCHASE):
            balances = re.findall(r"^\[control\] Static 1003 \S+ \S+ 1 (\d+)$", text, re.M)
            if route == survey.SHOPS:
                if not balances or balances.pop(0) != "1833":
                    raise AssertionError(f"Unexpected starting balance in {run}")
            if len(balances) < (3 if route == survey.SHOPS else 1) or set(balances) != {"1766"}:
                raise AssertionError(f"Purchase or restored balance mismatch in {run}")
        if route.menu_load:
            before, marker, after = text.partition("[load-menu] 0")
            if (not marker or r"[file] read saves\lde3s.le3 ok" in before
                    or r"[file] read saves\lde3s.le3 ok" not in after or (run / "incoming.le3").exists()):
                raise AssertionError(f"Load command did not open selected primary in {run}")
        if route == survey.RETIRE:
            if (run / "saves/lde3s.le3").exists():
                raise AssertionError(f"Retirement did not retain the backup and reset the primary in {run}")
            for report in ("life_chronology.html", "life_data.html"):
                output = (run / "web/Ending/Output" / report).read_bytes()
                if not output or output == (run / "web/Ending/Model" / report).read_bytes():
                    raise AssertionError(f"Missing generated {report} in {run}")
        elif route == survey.ENTER:
            if (hashlib.sha256((run / "saves/lde3s.bk2").read_bytes()).hexdigest() != PARTY
                    or (run / "saves/lde3s.le3").stat().st_size <= 950000):
                raise AssertionError(f"No transition save and dungeon state in {run}")
    elif legacy:
        evidence.extend([r"[file] read saves\lde3s.le3 ok", "[control] ListBox 1073 ",
                         "[control] msctls_trackbar32 1071 ", "[control] Button 1065 ",
                         "[control] ListBox 1177 "])
    if previous:
        evidence.append(r"[file] read saves\lde3s.le3 ok")
        if not route:
            evidence.append("[event] 16 button 2 ")
        if (run / "saves/lde3s.bak").read_bytes() != (previous / "saves/lde3s.le3").read_bytes():
            raise AssertionError(f"Backup mismatch in {run}")
    elif not legacy:
        evidence.extend(["[control] Edit 1087 ", "[control] Button 1039 "])
    missing = [s for s in evidence if s not in text]
    if result.returncode != 1 or missing or re.search(
            r"unresolved VA|no lifted function|^\[(?:MessageBox|abort|denied|CRASH|dispatch|socket|internet)\]", text, re.M):
        raise AssertionError(f"Guest exit {result.returncode}, missing {missing} in {log}")
    if (run / "usr").exists() or (route != survey.RETIRE and not (run / "saves/lde3s.le3").stat().st_size):
        raise AssertionError(f"Save redirection failed in {run}")
    if previous:
        def party(path):
            data = (path / "replay.log").read_bytes()
            return set(re.findall(rb"^\[control\] Afx:\S+ 6528[2-9] \S+ \S+ 1 (.+?)\r?$", data, re.M))
        if not party(run) or party(run) != party(previous):
            raise AssertionError(f"Restored party differs in {run}")
    if replay.coverage_dir:
        hits = set(re.findall(r"^\[hit\] (.+)$", text, re.M))
        if any(f"{IMAGE} {va:08X}" not in hits for va in FINALIZERS):
            raise AssertionError(f"Missing CRT cleanup in {run}")
        if f"{IMAGE} 00553670" in hits:
            raise AssertionError(f"Disc scan in {run}")
        replay.record(run.name, hits)
        shutil.copyfile(script, replay.coverage_dir / (run.name + ".events"))
    return run


def check(exe, game, work):
    smoke(exe, game, work)
    missing = replay.directory(work, "missing-")
    stage_binary(exe, missing)
    result = subprocess.run([missing / exe.name, "--replay", "input.txt"], cwd=missing,
                            env=dict(os.environ, WINPORT_TEST="1"), capture_output=True, timeout=20)
    if result.returncode != 2 or rb"[startup] Missing or invalid local resource: res\Bg\s_backg0.bmh" not in result.stderr:
        raise AssertionError(f"Missing background did not fail locally in {missing}")
    if (work / "offline.cfg").exists():
        first = campaign(exe, game, work)
        campaign(exe, game, work, first)
        original = game / "usr/lde3s.le3"
        if (original.is_file() and not original.is_symlink() and not original.parent.is_junction()
                and hashlib.sha256(original.read_bytes()).hexdigest() == PARTY):
            campaign(exe, game, work, legacy=True)
            campaign(exe, game, work, legacy=True, route=survey.LOAD)
            purchase = campaign(exe, game, work, legacy=True, route=survey.SHOPS)
            campaign(exe, game, work, purchase, route=survey.PURCHASE)
            campaign(exe, game, work, legacy=True, route=survey.BATTLE)
            dungeon = campaign(exe, game, work, legacy=True, route=survey.ENTER)
            campaign(exe, game, work, dungeon, route=survey.RESTORE)
            if (game / "web/Ending/Model/life_data.html").is_file():
                campaign(exe, game, work, legacy=True, route=survey.RETIRE)
    else:
        print("No private offline.cfg, skipping registered world checks", flush=True)
    compare_pe(game / IMAGE, work / "generated/src",
               (0x501550, 0x526EC0, 0x531100, 0x531110, 0x5335D0, 0x578000), work)
    out = replay.directory(work, "probe-")
    checked = entries.check(game, work / "generated", out)
    if len(checked) != 23854:
        raise AssertionError(f"Recheck the LDE3 comparison inventory in {out}")
    return checked
