"""Keep verified Borland data records out of the CIV2 instruction stream."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / ".work/deps/pcrecomp/tools/ne"))
import ne_link

decode = ne_link.ne_lift.disassemble_segment


def segment(seg, ne):
    ins, functions, reloc = decode(seg, ne)
    local = seg.index - ne.seg_base
    if ne.module_name != "CIV2" or local not in (28, 55):
        return ins, functions, reloc

    # Each 14-byte record starts with a relocated far pointer. The offsets
    # referring to those records are data references, not call targets.
    if local == 28:
        low, high = 0xD24A, 0xD3A0
        pairs = [(0xD262 + i * 14, 0xD30E + i * 16) for i in range(10)]
    else:
        low, high = 0, 0x1C
        pairs = [(0, 0x1A)]
    fixups = {item.offset: item for item in seg.relocations}
    for address, source in pairs:
        ref = fixups[source]
        if (fixups[address].src_type != 3 or ref.src_type != 5
                or ref.target_seg != seg.index or ref.target_off != address):
            raise ValueError(f"Unexpected table layout in CIV2 segment {local}")
    if high not in {f.offset for f in functions} or any(
            e.segment == seg.index and low <= e.offset < high for e in ne.entries):
        raise ValueError(f"Unexpected entry in CIV2 segment {local}")
    return ([i for i in ins if not low <= i.offset - seg.file_offset < high],
            [f for f in functions if not low <= f.offset < high], reloc)


if __name__ == "__main__":
    ne_link.ne_lift.disassemble_segment = segment
    sys.exit(ne_link.main())
