"""Optional reference measurements. No automatic acceptance of new images."""
import csv
import struct
import subprocess
from pathlib import Path
from zipfile import ZipFile

from common import replay
from common.tools import WORK, fetch, zig
from games.civ2.generate import package_assets
from .gallery import write as write_gallery


def compare(a, b):
    def load(path):
        data = path.read_bytes()
        if len(data) < 54 or struct.unpack_from("<II", data, 10) != (54, 40):
            raise ValueError(f"Invalid bitmap header {path}")
        w, h, planes, bits = struct.unpack_from("<iiHH", data, 18)
        if (data[:2] != b"BM" or bits != 32 or planes != 1 or w < 1 or h >= 0
                or len(data) != 54 - w * h * 4 or len(set(data[54::4])) < 3):
            raise ValueError(f"Invalid reference frame {path}")
        return (w, -h), data[54:]

    size, x = load(a)
    other, y = load(b)
    if size != other:
        raise ValueError(f"{a.name}: size mismatch {size} vs {other}")
    total = len(x) // 4
    diff = sum(x[i:i+3] != y[i:i+3] for i in range(0, len(x), 4))
    return total, diff


def check(game, work, port):
    from .smoke import MENU, SCREENS, run_case

    # Read the desktop resolution without switching modes. The guest
    # chooses its own layout for that resolution. Preserve actual pixels.
    fields = ("world", "difficulty", "opponents", "barbarians", "rules", "gender", "tribe", "leader", "style")
    script = MENU.replace("shot 20 menu", "shot 0 menu")
    for i, name in enumerate(fields):
        script += f"\n{5500 + i*2000} key 0 13\n{7000 + i*2000} shot 0 {name}.bmp"
    desktop, _ = run_case(port / "Civ2Port.exe", game, work, script + "\n23400 end",
                          {k: v for k, v in SCREENS.items() if k != "menu"}, reference=True)
    names = (*SCREENS, *fields)
    dimensions = []
    for name in names:
        path = desktop / (name + ".bmp")
        w, h = struct.unpack_from("<ii", path.read_bytes(), 18)
        if not (0 < w <= 4096 and 0 < -h <= 4096):
            raise ValueError(f"Invalid window dimensions in {path}")
        dimensions.append(f"{w}x{-h}")
    run = replay.directory(work, "reference-")
    print(f"Reference: {run}", flush=True)
    archive = fetch(WORK / "reference/otvdm.zip",
                    "https://github.com/otya128/winevdm/releases/download/v0.9.0/otvdm-v0.9.0.zip",
                    "842b11aed5fa81f3e1d4272e0ee7d37f1a5a8f936de825309dda672835e16fd4")
    with ZipFile(archive) as z:
        z.extractall(run)
    home = run / "otvdm-v0.9.0"
    ini = home / "otvdm.ini"
    ini.write_bytes(ini.read_bytes().replace(b";EnableRegistryRedirection=1", b"EnableRegistryRedirection=1"))
    original = run / "civ2"
    original.mkdir()
    package_assets(game, original)
    helper = run / "observe.exe"
    subprocess.run([zig(), "cc", Path(__file__).with_suffix(".c"), "-o", helper,
                    "-O1", "-luser32", "-lgdi32"], check=True)
    subprocess.run([helper, home / "otvdm.exe", *dimensions], cwd=original, check=True, timeout=90)
    with (run / "comparison.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f)
        writer.writerow(["frame", "size", "pixels", "different_rgb", "match", "port"])
        for i, (name, size) in enumerate(zip(names, dimensions, strict=True)):
            ref = run / f"{name}.bmp"
            (run / f"original-{i:02d}.bmp").rename(ref)
            count, diff = compare(ref, desktop / ref.name)
            match = f"{1 - diff / count:.4%}"
            writer.writerow([name, size, count, diff, match, desktop.name])
            print(f"Original vs port {name}: {diff}/{count} pixels differ ({match} match)")
    write_gallery(run)
