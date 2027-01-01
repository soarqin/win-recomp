"""Regression inputs with no game or player files."""
import os
from pathlib import Path
import tempfile
import unittest

from common.tests.pe_entries import BASE, RETURN, SP, Reference
from games.lde3.generate import NONCODE
from games.lde3.import_save import profile_for_world, SECTION
from games.lde3.tests.entries import MMX, NONFINITE, TRAPS, fixtures
from games.lde3.tests.survey import BATTLE, ENTER, LOAD, PURCHASE, RESTORE, RETIRE, SHOPS


class Cases(unittest.TestCase):
    def test_offline_status(self):
        profile = SECTION + b'\r\n"UserID"="0000000000000000"\r\n'
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "world"
            path.write_bytes(b"test")
            os.utime(path, (1700000000, 1700000000))
            first = profile_for_world(profile, path)
            self.assertEqual(profile_for_world(first, path), first)
            self.assertEqual(first.count(b'"Ayumi"'), 1)
            os.utime(path, (1700000001, 1700000001))
            self.assertNotEqual(profile_for_world(first, path), first)
            self.assertEqual(path.read_bytes(), b"test")
            for invalid in (SECTION + b"\n", profile * 2, b""):
                with self.assertRaises(ValueError):
                    profile_for_world(invalid, path)

    def test_fixture_groups(self):
        states, tops = fixtures()
        self.assertEqual(len(states), 860)
        self.assertFalse(set(states).intersection(NONCODE))
        self.assertTrue((MMX | NONFINITE | TRAPS.keys() | tops.keys()) <= states.keys())
        self.assertEqual({d for _, _, d, _ in states.values()}, set(range(9)))
        self.assertTrue(all(states[va][2] == 0 for va in MMX))
        self.assertEqual(set(tops.values()), {1, 2})

    def test_explicit_interrupt_only(self):
        state = [0, 0, 0, 0, SP, 0, 0, 0], 0x202, 0, {SP: RETURN}
        code = b"\x90\xcd\x06"
        body = {BASE, BASE + 1}
        ref = Reference(code, BASE + 4096, breakpoints={BASE: BASE + 1})
        self.assertIsNone(ref.execute(BASE, body, state))
        self.assertEqual((ref.count, ref.end, ref.stop), (2, "int6", BASE + 1))
        self.assertIsNotNone(ref.execute(BASE + 1, body, state))
        wrong = Reference(b"\x90\xc3", BASE + 4096, breakpoints={BASE: BASE + 1})
        self.assertEqual(wrong.execute(BASE, body, state), "missing breakpoint")

    def test_full_fpu_stack_and_large_image(self):
        ref = Reference(b"\xc3" + bytes(0x200000), BASE + 0x200000)
        words = {SP: RETURN, BASE + 0x200000: 7}
        state = [0, 0, 0, 0, SP, 0, 0, 0], 0x202, 8, words
        self.assertIsNone(ref.execute(BASE, {BASE}, state))
        self.assertEqual(ref.st, [1.] * 8)
        self.assertIsNone(ref.execute(BASE, {BASE}, (*state[:2], 0, {SP: RETURN})))
        self.assertEqual(ref.st, [])
        self.assertEqual(ref.cpu.mem_read(BASE + 0x200000, 4), bytes(4))

    def test_shutdown(self):
        for case in (BATTLE, ENTER, LOAD, PURCHASE, RESTORE, RETIRE, SHOPS):
            events = case.events.strip().splitlines()
            times = [int(row.split()[0]) for row in events]
            self.assertEqual(times, sorted(set(times)))
            self.assertEqual(events[-1], case.last_event)
            self.assertFalse(any(row.endswith(" end") for row in events))
            self.assertEqual(case.menu_load, any(row.endswith(" restore") for row in events))
