"""Game-free invariants for prepared saves, offsets and replay actions."""
import struct
import unittest

from .campaign import CITY, SHIP, checked_seed, deployed, production, ready_ship, sequence


class CampaignTests(unittest.TestCase):
    def test_guarded_wonder_stockpile(self):
        seed = bytearray(70135)
        struct.pack_into("<Hh", seed, 28, 2, -3980)
        struct.pack_into("<HH", seed, CITY, 35, 47)
        seed[CITY+8] = 5
        seed[CITY+57] = 254
        struct.pack_into("<H", seed, CITY+28, 3)
        before = bytes(seed)
        data = production(seed, -39, 197)
        self.assertEqual(bytes(seed), before)
        self.assertEqual([i for i, (a, b) in enumerate(zip(seed, data)) if a != b], [CITY+28, CITY+57])
        self.assertEqual(struct.unpack_from("<b", data, CITY+57), (-39,))
        seed[CITY+8] = 4
        with self.assertRaises(ValueError):
            production(seed, -39, 197)

    def test_ship_size_and_owner(self):
        seed = bytearray(70135)
        struct.pack_into("<HhhH6H", seed, SHIP, 1, -3533, -3960, 0, 1, 0, 0, 0, 0, 0)
        ship = ready_ship(seed)
        self.assertEqual(seed[:SHIP+8], ship[:SHIP+8])
        self.assertEqual(seed[SHIP+20:], ship[SHIP+20:])
        self.assertEqual(struct.unpack_from("<6H", ship, SHIP+8), (39, 8, 8, 4, 4, 4))
        with self.assertRaises(ValueError):
            ready_ship(ship)

    def test_bad_layout_and_foreign_seed(self):
        from pathlib import Path
        with self.assertRaises(ValueError):
            checked_seed(Path(__file__), "later")
        for seed in (bytes(12), bytes(70135)):
            with self.assertRaises(ValueError):
                deployed(seed, 22)
            with self.assertRaises(ValueError):
                production(seed, -39, 197)
            with self.assertRaises(ValueError):
                ready_ship(seed)

    def test_unit_and_tile_views_agree(self):
        seed = bytearray(70019)
        struct.pack_into("<HHHBB", seed, 67766, 35, 47, 512, 0, 5)
        struct.pack_into("<HHH", seed, 0x3586, 100, 80, 4000)
        struct.pack_into("<HH", seed, 67844+84, 56, 22)
        cells = (47*50+17, 22*50+29)
        for i, tile in enumerate(cells):
            pos = 0x3594+7*4000+6*tile
            seed[pos] = 2
            seed[0x3594+4*4000+tile] = seed[pos+1] = 1-i
        result = deployed(seed, 47)
        self.assertEqual(struct.unpack_from("<HHHBB", result, 67766), (58, 22, 512, 47, 5))
        for i, tile in enumerate(cells):
            self.assertEqual(result[0x3594+4*4000+tile], i)
            self.assertEqual(result[0x3594+7*4000+6*tile+1], i)
        with self.assertRaises(ValueError):
            deployed(result, 47)

    def test_action_contract(self):
        script, _ = sequence([(("ctrl", "shift", 56), "events", (576, 414))], 18000, 8000)
        self.assertIn("18200 key 0 56", script)
        self.assertIn("18450 shift 0", script)
        with self.assertRaises(ValueError):
            sequence([(("jump", 0), "bad", (2, 2))], 0, 8000)
