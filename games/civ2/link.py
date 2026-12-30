"""Recognize the checked Borland exception and type records in CIV2 code segments."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / ".work/deps/pcrecomp/tools/ne"))
import ne_link
from gen_image import chain_offsets

decode = ne_link.ne_lift.disassemble_segment


def metadata(ne):
    # The native descent leaves holes between routines. The later recovery pass
    # promotes OFFSET16 and FAR_PTR data references in these holes to functions.
    sites = {}
    for seg in ne.segments:
        for r in seg.relocations:
            if r.flags & 3 or r.src_type not in (3, 5):
                continue
            for pos in chain_offsets(seg, r):
                sites[seg.index, pos] = (r.target_seg, r.target_off, r.src_type)

    holes = {}
    for local, mapped in ne._ida_data.items():
        s = int(local) + ne.seg_base
        seg = ne.seg(s)
        start = 0
        for end, following in mapped["code_ranges"] + [[len(seg.data), 0]]:
            if start < end:
                for pos in range(start, end):
                    holes[s, pos] = s, start, end
            start = following

    # A speculative decode started inside the last of seven adjacent pointer
    # type records. Each has a ten-byte header, a relocated type and a C string.
    s = ne.seg_base + 65
    raw = ne.seg(s).data
    pos = 0x9661
    for _ in range(7):
        if raw[pos : pos + 6] not in (b"\x04\0\x90 \x0a\0", b"\x04\0\x10 \x0a\0") or sites[s, pos + 6][2] != 3:
            raise ValueError("Unexpected pointer type descriptor")
        pos = raw.index(0, pos + 10) + 1
    if pos != 0x9707:
        raise ValueError("Unexpected end of pointer types")
    for p in range(0x9661, pos):
        holes[s, p] = s, 0x9661, pos

    roots = {}
    links = []
    for (a, p), (b, q, kind) in sites.items():
        block = holes.get((b, q))
        if not block:
            continue
        src = holes.get((a, p))
        if src:
            links.append((src, block))
            continue
        data = ne.seg(a).data
        if (
            a == 242
            and kind == 3
            and p in (0x4E4C, 0x4EFA, 0x542A, 0x597B, 0x59F4, 0x5A00, 0x64FE, 0x650A, 0x6516)
        ):
            if ne.seg(b).data[q + 2 : q + 6] != b"\x03\0\x26\0":
                raise ValueError(("Unexpected class descriptor", a, p, b, q))
            roots[block] = "class"
        elif a == b == 91 and q == 0x3642 and p in (0x307D, 0x30E4) and data[p - 3 : p] == b"\x26\xc7\x07":
            roots[block] = "typeinfo"
        elif kind == 5 and data[p - 4] == 0xB8 and data[p - 1] == 0xBB:
            # AX:BX names the exception table passed to one of two registration routines.
            far = sites.get((a, p + 3))
            if (
                data[p + 2] == 0x9A
                and far in ((91, 0, 3), (91, 0x36A9, 3))
                or (
                    a == 91
                    and data[p + 2 : p + 5] == b"\x90\x0e\xe8"
                    and (p + 7 + int.from_bytes(data[p + 5 : p + 7], "little")) & 0xFFFF == 0x36A9
                )
            ):
                roots[block] = "exception"
            else:
                raise ValueError(("Unknown registration", a, p, far))
        else:
            raise ValueError(("Unclassified reference", a, p, b, q, kind))
    while True:
        before = len(roots)
        for src, dst in links:
            if src in roots:
                roots.setdefault(dst, "linked")
        if before == len(roots):
            break
    result = {}
    for s, lo, hi in sorted(roots):
        raw = ne.seg(s).data
        if lo and raw[lo - 1] not in (0xCB, 0xC3) and raw[lo - 2 : lo] not in (b"\xcb\0", b"\xc3\0"):
            raise ValueError(("Fall-through to metadata", s, lo))
        if any(e.segment == s and lo <= e.offset < hi for e in ne.entries):
            raise ValueError(("Export in metadata", s, lo))
        result.setdefault(s, []).append((lo, hi))
    if len(roots) != 286:
        raise ValueError(("Metadata range count", len(roots)))
    return result


def segment(seg, ne):
    ins, functions, reloc = decode(seg, ne)
    if ne.module_name == "CIV2":
        if not hasattr(ne, "civ_tables"):
            ne.civ_tables = metadata(ne)
        spans = ne.civ_tables.get(seg.index, ())
        if spans:

            def code(off):
                return not any(lo <= off < hi for lo, hi in spans)

            ins = [i for i in ins if code(i.offset - seg.file_offset)]
            functions = [f for f in functions if code(f.offset)]
    return ins, functions, reloc


lift_fpu = ne_link.ne_lift.NELifter._lift_fpu


def conversion_control(self, inst, mnemonic, orig):
    # Borland's conversion helpers save the control word, select truncation and restore it.
    op = mnemonic.split()[0]
    if self.ne.module_name == "CIV2" and self.seg.index == 8 and op in ("fstcw", "fldcw"):
        seg, off = self._fpu_mem_expr(inst, mnemonic)
        if seg != "cpu->ss" or "cpu->bp" not in off:
            raise ValueError(orig)
        if op == "fstcw":
            self._emit(f"mem_write16(cpu, {seg}, {off}, cpu->fpu_control);", orig)
        else:
            self._emit(f"cpu->fpu_control = mem_read16(cpu, {seg}, {off});", orig)
        return
    lift_fpu(self, inst, mnemonic, orig)


if __name__ == "__main__":
    ne_link.ne_lift.NELifter._lift_fpu = conversion_control
    ne_link.ne_lift.disassemble_segment = segment
    sys.exit(ne_link.main())
