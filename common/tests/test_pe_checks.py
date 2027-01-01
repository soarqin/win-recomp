import tempfile
import unittest
from pathlib import Path

import build
from common.pe32 import bind_breakpoints
from common.tests.pe_parity import category


class PeChecks(unittest.TestCase):
    def test_prepared_requires_actual_read(self):
        with self.assertRaises(AssertionError):
            category("prepared-loss", [br"[file] 564 read SAVES\SANGO01.SAV missing"])
        lines = [br"[file] 564 read SAVES\SANGO01.SAV ok"]
        self.assertEqual(category("prepared-loss", lines), "prepared")
        self.assertEqual(category("normal", lines), "ordinary")
        self.assertEqual(category("prepared-loss", lines + [b"[special] enter 00401000"]), "special")

    def test_bind_only_checked_breakpoints(self):
        with tempfile.TemporaryDirectory(dir=build.WORK) as folder:
            root = Path(folder)
            chunk = root / "recomp_01.c"
            code = "/* int3 breakpoint */ { RECOMP_REGS_OUT(); return; } /* 0x00401001: int3  */"
            for bad in ("", code + code, code.replace("return;", "break;")):
                chunk.write_text(bad, encoding="ascii")
                with self.assertRaises(ValueError):
                    bind_breakpoints(root, b"\x90\xcc", 0x401000, [0x401001])
            chunk.write_text(code, encoding="ascii")
            with self.assertRaises(ValueError):
                bind_breakpoints(root, b"\xcc\x90", 0x401000, [0x401001])
            bind_breakpoints(root, b"\x90\xcc", 0x401000, [0x401001])
            self.assertIn("RECOMP_TRAP(0x80000003u, 0x00401001u)", chunk.read_text(encoding="ascii"))
