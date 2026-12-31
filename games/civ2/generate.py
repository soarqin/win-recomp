"""Chinese Civilization II, Windows NE edition. DLLs precede the application."""
import shutil
import subprocess
import tempfile
from pathlib import Path

from common.assets import copy_tree
from common.tools import msexpand
from common.translate import generate_ne
from common.windows import checked_file

TARGET = "Civ2Port"
MODULES = {
    "smedsnet.dll": "a1bb992c239154e1d17e44831439b28faa1039f8f7a1ac9195003fa727a8edfd",
    "TIMERDLL.DLL": "8c53ca7974ee05ba9b12cdf1368d5669a2eddd32eb81d36347ee3be8b80f1287",
    "CIV2.EXE": "4a6b4d0ee94d166c12708003fb1929e5f7998be40467e20e67cb6a0f23f7a922",
}
PREREQ = {
    "PREREQ/VFW_INST/AVIFILE.DL_": "c7c064795254cea587ff77afe8aef25a5c558fadaf553e66f30c0db1b548dbb0",
    "PREREQ/VFW_INST/MSVIDEO.DL_": "5a6feee93ad3ee05712e0c6fc9010e6cb4558ac5e4bdc5f04d5037b7f3c31e5f",
    "PREREQ/WING/WING.DL_": "8814c9bf162070f05d3fd19b229ef5e05dc52b3900a730b9c3a0027683081b33",
}


def generate(game, out):
    files = {name: checked_file(game, name, sha) for name, sha in (MODULES | PREREQ).items()}
    # ne_link consults the DLLs next to its inputs for the callee's RETF size.
    # Never expand Microsoft's installers into a player's directory.
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        root = Path(tmp)
        for name in MODULES:
            shutil.copyfile(files[name], root / name)
        libraries = []
        for name in PREREQ:
            lib = root / (Path(name).stem + ".DLL")
            subprocess.run([msexpand(), files[name], lib], check=True)
            libraries.append(lib)
        generate_ne(out, [root / name for name in MODULES], Path(__file__).parent / "src",
                    libraries=libraries, driver=Path(__file__).with_name("link.py"))


def package_assets(game, out):
    copy_tree(game, out, skip={"prereq", "civ2port", "civ2port.exe", "mem_image.bin", "notices.txt",
                               "win.ini", "civ.ini", "civ2.ini", "main_gamex.ini",
                               "civ2map.exe", "delevent.exe"})
