"""Exercise replay isolation without an installation."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from games.civ2.tests.private import Snapshot


class Isolation(unittest.TestCase):
    def test_no_writable_profile_or_original_is_shared(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            exe = root / "sample.exe"
            exe.write_bytes(b"fake executable")
            (root / "NOTICES.txt").write_text("test")
            game = root / "original"
            scenario = Path("SCENARIO/X/NESTED")
            (game / scenario).mkdir(parents=True)
            (game / scenario / "EVENTS.TXT").write_text("original")
            (game / scenario / "old.sav").write_bytes(b"prior")
            (game / "image.gif").write_bytes(b"test")
            for name in ("tutorial.sav", "old.sav", "WIN.INI", "HALLFAME.DAT"):
                (game / name).write_text("prior")
            snap = Snapshot(exe, game, root)
            a, b, c = [root / name for name in "abc"]
            for path in (a, b, c):
                path.mkdir()
            event = "1 open SCENARIO/X/NESTED/world.scn"
            snap.stage(a, event)
            with patch("games.civ2.tests.private.os.link", side_effect=OSError):
                snap.stage(b, event)
            snap.stage(c, "1 end")
            self.assertFalse((c / "game" / scenario).exists())
            self.assertFalse((a / exe.name).samefile(exe))
            self.assertFalse((a / "game/image.gif").samefile(game / "image.gif"))
            (a / "game" / scenario / "EVENTS.TXT").write_text("special")
            for folder in (game, b / "game"):
                self.assertEqual((folder / scenario / "EVENTS.TXT").read_text(), "original")
            for folder in (a / "game", b / "game"):
                self.assertTrue((folder / "tutorial.sav").is_file())
                for name in ("old.sav", scenario / "old.sav", "HALLFAME.DAT", "WIN.INI"):
                    self.assertFalse((folder / name).exists())
            snap.check()
            (snap.folder / "game/image.gif").write_bytes(b"changed")
            with self.assertRaisesRegex(AssertionError, "immutable"):
                snap.check()
            self.assertEqual((game / "image.gif").read_bytes(), b"test")
