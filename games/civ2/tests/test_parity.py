"""A stable union alone cannot establish identical execution."""
from pathlib import Path
import tempfile
import unittest

from games.civ2.tests.parity import verify


class CoverageParity(unittest.TestCase):
    def test_independent_masks(self):
        with tempfile.TemporaryDirectory() as temp:
            left, right = [Path(temp) / key for key in ("before", "after")]
            for folder in (left, right):
                folder.mkdir()
                for name in ("blocks.txt", "summary.csv", "contributions.csv"):
                    (folder / name).write_bytes(b"A\nB\n")
                for name, data in (("run-a", b"\0\1"), ("run-b", b"\1\0")):
                    (folder / name).mkdir()
                    (folder / name / "input.txt").write_bytes(b"end")
                    (folder / (name + ".events")).write_bytes(b"end")
                    (folder / (name + ".bin")).write_bytes(data)

            def check():
                verify(left, right, [left / "run-a", left / "run-b"], [right / "run-a", right / "run-b"])

            check()
            (right / "run-a.bin").write_bytes(b"\1\0")
            (right / "run-b.bin").write_bytes(b"\0\1")
            with self.assertRaisesRegex(ValueError, "Changed bitmap"):
                check()
            (right / "run-a.bin").rename(right / "special-run-a.bin")
            with self.assertRaisesRegex(ValueError, "Changed category"):
                check()
            (right / "run-a.events").write_bytes(b"other")
            with self.assertRaisesRegex(ValueError, "event file"):
                check()
            (right / "blocks.txt").write_bytes(b"B\nA\n")
            with self.assertRaisesRegex(ValueError, "Changed blocks"):
                check()
