"""Reject unsupported originals, mismatched revisions and unsafe outputs."""
import hashlib
import importlib.util
import struct
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import build
from common.assets import stage_binary
from common.tests.pe_fixture import fixture
from common.windows import checked_file, image_kind


class Inputs(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=build.WORK)
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.file = self.base / "original.exe"
        fixture(self.file)

    def test_builder_refuses_overlapping_game_and_output(self):
        from contextlib import redirect_stderr
        from io import StringIO
        from unittest.mock import patch
        with patch.object(build, "WORK", self.base), patch("sys.argv",
                ["build.py", "civ2", "--game", str(self.base)]):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as result:
                build.arguments()
            self.assertEqual(result.exception.code, 2)

    def test_packaging_preserves_smoke_module(self):
        from unittest.mock import Mock, patch
        args = SimpleNamespace(port="fixture", game=self.base, package_assets=True,
                               generate_only=False, test=True, verify=False, coverage=False,
                               reference=False, install=False)
        port, smoke = Mock(), Mock()
        with (patch("sys.argv", ["build.py", "fixture", "--package-assets", "--test"]),
              patch.object(build, "arguments", return_value=args),
              patch.object(build, "prepare"), patch.object(build, "generate"),
              patch.object(build, "compile_game", return_value=self.file),
              patch("common.assets.package") as stage,
              patch.object(build.importlib, "import_module", side_effect=[port, smoke]) as load):
            build.main()
        stage.assert_called_once_with(port, self.base, build.WORK / "fixture")
        load.assert_called_with("games.fixture.tests.smoke")
        smoke.check.assert_called_once_with(self.file, self.base, build.WORK / "fixture")

    def test_pe_machine_and_magic(self):
        self.assertEqual(image_kind(self.file), "win32")
        for machine, magic in ((0x8664, 0x20B), (0x14C, 0x20B), (0x1C4, 0x10B)):
            data = bytearray(self.file.read_bytes())
            struct.pack_into("<H", data, 132, machine)
            struct.pack_into("<H", data, 152, magic)
            self.file.write_bytes(data)
            with self.assertRaises(ValueError):
                image_kind(self.file)

    def test_ne_windows_only(self):
        data = bytearray(self.file.read_bytes())
        data[128:130] = b"NE"
        data[182] = 2
        self.file.write_bytes(data)
        self.assertEqual(image_kind(self.file), "win16")
        for bad in (b"MZ", b"", data[:135], data[:182] + b"\x01" + data[183:]):
            self.file.write_bytes(bad)
            with self.assertRaises(ValueError):
                image_kind(self.file)

    def test_exact_revision_and_case(self):
        digest = hashlib.sha256(self.file.read_bytes()).hexdigest()
        self.assertEqual(checked_file(self.base, "ORIGINAL.EXE", digest), self.file)
        for name in ("ORIGINAL.EXE", "missing.dll"):
            with self.assertRaises(ValueError):
                checked_file(self.base, name, "0" * 64)

    def test_staging_failure_preserves_old_sources(self):
        output = self.base / "generated"
        output.mkdir()
        (output / "keep").write_text("safe")
        def fail(game, stage):
            (stage / "keep").write_text("wrong")
            raise ValueError("bad input")
        with self.assertRaisesRegex(ValueError, "bad input"):
            build.generate(SimpleNamespace(generate=fail), self.base, self.base)
        self.assertEqual((output / "keep").read_text(), "safe")

    def test_install_collision_preflight(self):
        (self.base / "NOTICES.txt").write_text("test")
        dest = self.base / "player"
        dest.mkdir()
        (dest / "NOTICES.txt").write_text("original")
        with self.assertRaises(FileExistsError):
            stage_binary(self.file, dest)
        self.assertFalse((dest / self.file.name).exists())

    def test_release_rejects_lifts_and_binaries(self):
        spec = importlib.util.spec_from_file_location("packaging_check", build.ROOT / ".github/package.py")
        pkg = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pkg)
        for name, contents in [
            ("src/game.c", b"MZ..."), ("src/seg001.c", b"// sample"),
            ("src/game.h", b"\x00"), ("src/host.c", b"void sub_00400000(void) {"),
        ]:
            with self.assertRaises(ValueError):
                pkg.validate(name, contents, 0)
        with self.assertRaises(ValueError):
            pkg.validate("common/port.cmake", b"link", 0o120000 << 16)
