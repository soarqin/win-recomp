import unittest

from games.sango2.generate import noncode


class CompareOperand(unittest.TestCase):
    def test_mid_instruction_target(self):
        base = 0x448CD2
        data = bytearray(0x10010)
        data[:7] = bytes.fromhex("81 7d e8 00 00 01 00")
        data[0x10006:0x1000e] = bytes.fromhex("8b 45 14 a3 74 27 49 00")
        self.assertEqual(noncode(data, base), (0x458CD9,))
        for index in (0, 0x10006):
            changed = data.copy()
            changed[index] = 0x90
            with self.assertRaises(ValueError):
                noncode(changed, base)
