import tempfile
import unittest
from pathlib import Path

import capstone

from games.rich4.generate import X87, package_assets, watcom_state


class Inputs(unittest.TestCase):
    def test_package_excludes_player_state(self):
        with tempfile.TemporaryDirectory() as folder:
            game = Path(folder)
            assets = game / "out"
            assets.mkdir()
            for name in ("data.mkf", "panel.mkf", "effect.mkf", "help.mkf", "map.mkf", "jump.mkf",
                         "SAVE0.DAT", "RICH4.CFG", "rich4.exe", "Over.avi", "midi01.mid"):
                (game / name).touch()
            with self.assertRaisesRegex(ValueError, "speaking"):
                package_assets(game, assets)
            (game / "Speaking.mkf").touch()
            package_assets(game, assets)
            self.assertEqual(len(list(assets.iterdir())), 9)
            self.assertTrue((assets / "Over.avi").is_file())
            self.assertFalse(any((assets / name).exists() for name in ("SAVE0.DAT", "RICH4.CFG", "rich4.exe")))

    def test_watcom_state(self):
        from lift32 import Lifter

        decoder = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
        decoder.detail = True
        memory = bytearray(0x60000)
        lines = ['#include "recomp_types.h"']
        for va, (_, pattern) in X87.items():
            code = bytes.fromhex(pattern)
            memory[va-0x400000:va-0x400000+2] = code
            lines.extend(Lifter().lift_instruction(next(decoder.disasm(code, va))))
        with tempfile.TemporaryDirectory() as folder:
            src = Path(folder)
            chunk = src / "recomp_0000.c"
            chunk.write_text("\n".join(lines), encoding="ascii")
            with self.assertRaisesRegex(ValueError, "fnsave"):
                watcom_state(src, bytes(len(memory)))
            watcom_state(src, memory)
            text = chunk.read_text(encoding="ascii")
            self.assertIn("rich4_fnsave(eax);", text)
            self.assertIn("rich4_frstor(eax);", text)
            with self.assertRaisesRegex(ValueError, "fnsave"):
                watcom_state(src, memory)
