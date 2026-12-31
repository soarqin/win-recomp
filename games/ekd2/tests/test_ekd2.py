"""Asset-free checks for the EKD2 loader adapter."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from games.ekd2 import generate


class LoaderTests(unittest.TestCase):
    def test_foreign_revision(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "EKD2.EXE").write_bytes(b"MZ")
            with self.assertRaisesRegex(ValueError, "Unsupported revision"):
                generate.generate(root, root)

    def test_arithmetic_relocations(self):
        from games.ekd2 import link
        from decode16 import Decoder

        code = bytes.fromhex("81 c2 06 00 81 ea ff ff 81 c1 ff ff")
        decoder = Decoder(code, base_offset=0, use32=False)
        instructions = [decoder.decode_one() for _ in range(3)]
        seg = SimpleNamespace(data=code, file_offset=0, relocations=[
            SimpleNamespace(flags=1, src_type=5, module_idx=1, ordinal=114, additive=False, offset=2),
            SimpleNamespace(flags=0, src_type=2, target_seg=30, additive=False, offset=10),
        ])
        with patch.object(link, "decode", return_value=(instructions, [], {})):
            link.segment(seg, SimpleNamespace(module_names=["KERNEL"]))
        self.assertEqual([i.op2.disp for i in instructions], [1, 1, 30])
        self.assertEqual(seg.data, code)
