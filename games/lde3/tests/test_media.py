import unittest

from games.lde3.generate import PATCHES, local_only


class Media(unittest.TestCase):
    def test_checked_targets(self):
        data = bytearray(0x60000)
        for start, expected, target, end in PATCHES:
            for address, pattern in ((start, expected), (target, end)):
                part = bytes.fromhex(pattern)
                i = address - 0x500000
                data[i:i + len(part)] = part
        offset = lambda va: va - 0x500000
        bad = data.copy()
        bad[offset(PATCHES[-1][2])] ^= 1
        with self.assertRaises(ValueError):
            local_only(bad, offset)
        local_only(data, offset)
        for start, _, target, _ in PATCHES:
            pos = offset(start)
            self.assertEqual(data[pos], 0xE9)
            self.assertEqual(start + 5 + int.from_bytes(data[pos + 1:pos + 5], 'little'), target)
