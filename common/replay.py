"""Private, deterministic input files with separate gameplay and special runs."""
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from common.assets import stage_binary

coverage_dir = None


def directory(work, prefix="run-"):
    return Path(tempfile.mkdtemp(dir=work, prefix=prefix))


def record(name, keys, *, special=False, prepared=False):
    inventory = (coverage_dir / "blocks.txt").read_text(encoding="ascii").splitlines()
    unknown = keys.difference(inventory)
    if not keys or unknown:
        raise ValueError(f"Missing or unknown coverage in {name}: {sorted(unknown)[:4]}")
    prefix = "special-" if special else "prepared-" if prepared else ""
    dest = coverage_dir / (prefix + name + ".bin")
    with dest.open("xb") as stream:
        stream.write(bytes(key in keys for key in inventory))


def replay(exe, run, events, *, special=False, timeout=75, decoder=None, disc=False,
           reference=False, no_audio=False, prepared=False, staged=False, announce=True):
    if not staged:
        stage_binary(exe, run)
    script = run / "input.txt"
    script.write_text(events.strip() + "\n", encoding="ascii")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("RECOMP_", "WINPORT_"))}
    env.update(WINPORT_TEST="1", RECOMP_DISPATCH_STRICT="1", RECOMP_LOG_INPUT="1",
               RECOMP_WATCHDOG_SECS=str(timeout - 5))
    if special:
        env["WINPORT_SPECIAL"] = "1"
    if reference:
        env["WINPORT_REFERENCE"] = "1"
    if no_audio:
        env["WINPORT_NO_AUDIO"] = "1"
    if disc:
        env["WINPORT_CD"] = str(run / "game")
    if decoder:
        env.update(WINPORT_MOVIES="1", WINPORT_FFMPEG=str(decoder))
    if coverage_dir:
        env["RECOMP_FN_COUNT"] = "1"
    log = run / "replay.log"
    if announce:
        print(f"Replay: {run}", flush=True)
    with log.open("wb") as output:
        result = subprocess.run([run / exe.name, "--replay", script.name], cwd=run,
                                env=env, stdout=output, stderr=subprocess.STDOUT, timeout=timeout)
    text = log.read_bytes().decode("ascii", "replace")
    if (result.returncode or not re.search(r"^\[event\] \d+ end ", text, re.M)
            or re.search(r"^\[(dispatch|CRASH|UNLIFTED|watchdog|abort|MessageBox)\]", text, re.M)):
        raise RuntimeError(f"Replay did not complete (status {result.returncode}): {log}")
    if ("[special] enter " in text) and not special:
        raise AssertionError(f"Direct invocation in gameplay replay {log}")
    if coverage_dir:
        hits = set(re.findall(r"^\[hit\] (.+)$", text.replace("\r", ""), re.M))
        record(run.name, hits, special=special, prepared=prepared)
        shutil.copyfile(script, coverage_dir / (run.name + ".events"))
    return text
