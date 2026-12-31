"""Identify the inline CP950 string pools in the checked EKD2 image."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / ".work/deps/pcrecomp/tools/ne"))
import ne_link
import win16
from gen_image import chain_offsets

decode = ne_link.ne_lift.disassemble_segment

STRINGS = {
    4: [(0x1948, 0x1A6A), (0x28F8, 0x3994), (0x988C, 0x9A04), (0x9F1E, 0x9F54),
        (0xA382, 0xA390), (0xABA6, 0xABB0), (0xBB84, 0xBB98), (0xC972, 0xCC8C)],
    5: [(0x290, 0x622), (0xA12, 0xC88), (0x1C02, 0x1CB0), (0x3A4C, 0x3A56),
        (0x7A52, 0x7D3C), (0xD622, 0xDDC6)],
    6: [(0x5B66, 0x5CD2), (0x996E, 0x9A5A), (0xD7DC, 0xDAE2)],
    7: [(0x1156, 0x115E), (0x1890, 0x1942), (0x1F3C, 0x1F80), (0x6AF6, 0x6C42)],
}


def code_map(ne, seeds):
    mapping = ne_link.ne_codemap.CodeMap(ne, [(s, o, True) for s, o in seeds])
    for s, spans in STRINGS.items():
        for a, b in spans:
            pool = ne.seg(s).data[a:b]
            pool.decode("cp950")
            if not pool.endswith(b"\0"):
                raise ValueError((s, a, b))
            mapping.segs[s].owner[a:b] = bytes([3]) * (b - a)
    return mapping.build()


def segment(seg, ne):
    instructions, functions, relocations = decode(seg, ne)
    # Arithmetic immediates retain NE chain links after the ordinary mov/push pass.
    values = {}
    for r in seg.relocations:
        if r.flags == 0 and r.src_type == 2:
            for p in chain_offsets(seg, r):
                values[p] = r.target_seg
        if (r.flags == 1 and r.src_type == 5 and r.ordinal in (113, 114)
                and ne.module_names[r.module_idx - 1].upper() == "KERNEL"):
            value = win16.get_value("KERNEL", "__AHINCR" if r.ordinal == 114 else "__AHSHIFT")
            for p in chain_offsets(seg, r):
                values[p] = value
    for inst in instructions:
        p = inst.offset - seg.file_offset + inst.length - 2
        if p in values and inst.mnemonic in ("add", "sub", "adc", "sbb", "cmp", "and", "or"):
            if inst.op2.type != ne_link.ne_lift.OpType.IMM16:
                raise ValueError((seg.index, p))
            inst.op2.disp = values[p]
    return instructions, functions, relocations


if __name__ == "__main__":
    ne_link.ne_lift.disassemble_segment = segment
    ne_link.ne_codemap.build = code_map
    sys.exit(ne_link.main())
