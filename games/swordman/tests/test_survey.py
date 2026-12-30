"""Asset-free checks for the serialized unit edits used in the survey."""
import struct
import unittest

from games.swordman.tests.survey import ROSTER, UNIT, change


class PreparedSaveTest(unittest.TestCase):
    def test_change_requires_the_expected_unit_and_old_value(self):
        state = bytearray(ROSTER + 2 * UNIT)
        struct.pack_into("<I", state, 0, 2)
        expected = state.copy()
        struct.pack_into("<HH", expected, ROSTER + UNIT + 158, 20, 77)
        change(state, 1, 158, (0, 0), (20, 77))
        for index in (-1, 1, 2):
            with self.assertRaises(ValueError):
                change(state, index, 158, (0, 0), (19, 67))
        self.assertEqual(state, expected)
