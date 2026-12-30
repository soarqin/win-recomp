import unittest

from games.swordman.generate import PATCHES, local_only


class MediaBranches(unittest.TestCase):
    def test_local_branches(self):
        base = 0x412000
        data = bytearray(4096)
        offset = lambda va: va - base
        with self.assertRaises(ValueError):
            local_only(data, offset)
        for address, original, _ in PATCHES:
            at = offset(address)
            pattern = bytes.fromhex(original)
            data[at:at + len(pattern)] = pattern
        local_only(data, offset)
        self.assertEqual(data[0xb67], 0xeb)
        self.assertEqual(0xb69 + data[0xb68], 0xb75)
        self.assertEqual(data[0x881:0x883], b"\x90\xe9")
        self.assertEqual(0x887 + int.from_bytes(data[0x883:0x887], "little"), 0x993)
