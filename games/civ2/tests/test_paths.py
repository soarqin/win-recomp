"""Exercise the Borland control-word adapter without a game image."""
import unittest
from types import SimpleNamespace


class ConversionControl(unittest.TestCase):
    def test_control_word(self):
        from decode16 import Decoder
        from ne_decode import _fpu_fixup

        from games.civ2 import link

        decoder = Decoder(bytes.fromhex("9b d9 7e fe 9b d9 6e fc"), base_offset=0, use32=False)
        instructions = [decoder.decode_one(), decoder.decode_one()]
        _fpu_fixup(instructions)
        output = []
        lifter = SimpleNamespace(
            ne=SimpleNamespace(module_name="CIV2"), seg=SimpleNamespace(index=8),
            _emit=lambda text, _: output.append(text),
            _fpu_mem_expr=lambda ins, op: link.ne_link.ne_lift.NELifter._fpu_mem_expr(None, ins, op),
        )
        for ins in instructions:
            link.conversion_control(lifter, ins, ins.mnemonic, repr(ins))
        self.assertEqual(output, [
            "mem_write16(cpu, cpu->ss, (uint16_t)(cpu->bp - 0x2), cpu->fpu_control);",
            "cpu->fpu_control = mem_read16(cpu, cpu->ss, (uint16_t)(cpu->bp - 0x4));",
        ])
