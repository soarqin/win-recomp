"""One PE32 module, with a portable dispatch table for a port's own host."""
import subprocess
import sys
from common.tools import PC
from common.windows import image_kind


def generate_pe(out, image, *, seeds=(), noncode=()):
    import re
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", image.name):
        raise ValueError("Use an ASCII module name without spaces in the staging area")
    if image_kind(image) != "win32":
        raise ValueError(f"Expected an i386 PE32 image: {image}")
    from drive32 import lift_image
    from pe_analyze import analyze_pe

    catalog = out / "functions.json"
    subprocess.run([sys.executable, PC / "tools/disasm/disasm32.py", image, "-o", catalog],
                   check=True)
    if noncode:
        import json
        data = json.loads(catalog.read_text(encoding="ascii"))
        invalid = set(noncode)
        if invalid.difference(f["address"] for f in data["functions"]):
            raise ValueError("PE discovery changed, recheck the non-code matches")
        data["functions"] = [f for f in data["functions"] if f["address"] not in invalid]
        data["stats"]["functions"] = len(data["functions"])
        catalog.write_text(json.dumps(data, indent=1), encoding="ascii")
    src = out / "src"
    stats, entries = lift_image(str(image), str(catalog), str(src), seeds=seeds)
    if set(noncode).intersection(entries):
        raise ValueError("A control transfer targets an address classified as non-code")
    if not entries or stats["errors"] or stats["unimplemented"]:
        raise ValueError(f"Incomplete PE lift: {stats}")
    info = analyze_pe(str(image))
    entry = info.image_base + info.entry_point_rva
    if entry not in entries:
        raise ValueError(f"Missing PE entry point {entry:#x}")
    (src / "recomp_funcs.h").write_text(
        "#pragma once\n" + "".join(f"void sub_{va:08X}(void);\n" for va in entries),
        encoding="ascii")
    (src / "table.c").write_text(
        '#include "recomp_types.h"\n#include "recomp_funcs.h"\n'
        'const recomp_dispatch_entry_t recomp_dispatch_table[] = {\n'
        + "".join(f"    {{0x{va:08X}u, sub_{va:08X}}},\n" for va in entries)
        + f"}};\nconst uint32_t recomp_dispatch_count = {len(entries)};\n"
        + f"void winport_entry(void) {{ sub_{entry:08X}(); }}\n", encoding="ascii")
    (out / "blocks.txt").write_text(
        "".join(f"{image.name} {va:08X}\n" for va in entries), encoding="ascii")
    with (src / "table.c").open("a", encoding="ascii") as stream:
        stream.write(f"""
#ifdef RECOMP_TRACE
void recomp_trace_enter(uint32_t va) {{
    static unsigned char seen[{len(entries)}];
    /* An alias jumps inside its owner just after RECOMP_ENTER. */
    if (g_alias_entry) va = g_alias_entry;
    unsigned lo = 0, hi = recomp_dispatch_count;
    while (lo < hi) {{
        unsigned mid = lo + (hi - lo) / 2;
        if (recomp_dispatch_table[mid].address < va) lo = mid + 1;
        else hi = mid;
    }}
    if (lo == recomp_dispatch_count || recomp_dispatch_table[lo].address != va) exit(41);
    if (!seen[lo]) {{
        seen[lo] = 1;
        fprintf(stderr, "[hit] {image.name} %08X\\n", va);
    }}
}}
#endif
""")
    return entries
