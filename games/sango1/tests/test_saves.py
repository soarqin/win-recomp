import unittest

from games.sango1.tests.saves import members


class Ownership(unittest.TestCase):
    def test_empty_faction_and_neutral_officer(self):
        members([1, -1], [0, 0, -1], [-1, 0, -1])

    def test_invalid_chains(self):
        for heads, owners, links in (
            ([0], [0], [0]), ([2], [0], [-1]), ([0, 0], [0], [-1]),
            ([-1], [0], [-1]), ([-1, 0], [0], [-1]), ([0], [-1], [-1])
        ):
            with self.subTest(heads=heads, owners=owners, links=links), self.assertRaises(ValueError):
                members(heads, owners, links)
