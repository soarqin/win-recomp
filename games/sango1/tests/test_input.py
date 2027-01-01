import struct
import unittest

from games.sango1.generate import MESSAGES, extra_noncode, inline_data


class Diagnostics(unittest.TestCase):
    def test_reject_changed_format(self):
        with self.assertRaises(ValueError):
            extra_noncode(bytes(0x8500), 0x440000)

    def test_branch_over_inline_text(self):
        base = 0x446000
        data = bytearray(4096)
        for va in MESSAGES:
            pos = va - base
            pop = 8 if va == 0x446879 else 4
            data[pos - 21:pos] = (struct.pack("<BIBi", 0x68, va, 0xe8, 0x438050 - va + 11)
                                  + bytes([0x83, 0xc4, pop]) + bytes.fromhex("5f5e5a595b58eb10"))
            data[pos:pos + 15] = b"x" * 15
        self.assertEqual(inline_data(data, base), {*MESSAGES, 0x44624D, 0x44680C})
        data[MESSAGES[0] - base - 1] -= 1
        with self.assertRaises(ValueError):
            inline_data(data, base)
