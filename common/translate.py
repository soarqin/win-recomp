"""Static Win16 lifts, with one selector space per application."""
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from common.tools import PC, WORK, fetch
from common.windows import image_kind

# Wine 10.0 module specifications, parsed by pcrecomp. Cache facts locally.
SPECS = {
    "KEYBOARD": "ca9a9e697e9afe0baf5cff7099ebb442169f36fa05293e78a0bb50fbefaa096d",
    "COMMDLG": "a10df709dc917f83f8ccea6d4ba7719bf0fb442613db149dd89de581872a2395",
    "MMSYSTEM": "31e54179db61fa95a1d90a9a230d2ae5afb6013ba37ae54e78990d1795694a73",
    "USER": "d873fa88079c4f922cbba2fb3a75f40e2ff23b4d56434b0f4326169397539e32",
    "GDI": "3bd84b26a9d4b7aa91a9114d0a46dc13e4d6fcd71290120afdd9b7cfaffe76ab",
    "KERNEL": "8d799b701d1cf16d4e882b5e354dc6e357056d4adcd83e629571dc4b33b02075",
    "WIN87EM": "53714cdd046186bc7b797a25a33c54ee718dafe4474855aa8f9bb1a948db4487",
    "WING": "3326d92748c9ae796691e224b0e377522f44d84d1f7253bcbf2bff536e3f6940",
    "TOOLHELP": "155de04942d5e53200c33698a366ddab5a3d51303e4cd9802e4ed8d4c23f195e",
}


def ordinal_map(libraries):
    import wine_spec_to_json as wine
    from ne_parse import parse_ne

    def specification(module):
        directory = wine.MODULES[module]
        url = wine.URL.replace("/master/", "/wine-10.0/").format(directory)
        path = fetch(WORK / "deps/wine-10.0" / (directory + ".spec"), url, SPECS[module])
        return module, wine.parse(path.read_text(encoding="utf-8"))

    with ThreadPoolExecutor(4) as pool:
        names = dict(pool.map(specification, SPECS))
    # Use the spelling in the lifter's PASCAL table.
    names["WIN87EM"]["1"] = "__FPMATH"
    for path in libraries:
        lib = parse_ne(str(path))
        names[lib.module_name.upper()] = {
            str(n): name.upper() for name, n in lib.resident_names + lib.nonresident_names if n
        }
    return names


def generate_ne(out, modules, shims, *, libraries=(), seeds=None, selector_step=1, driver=None):
    from ne_parse import parse_ne

    owners = {}
    for path in modules:
        if image_kind(path) != "win16":
            raise ValueError(f"Expected Win16 module: {path}")
        ne = parse_ne(str(path))
        if any(s.use32 for s in ne.segments):
            raise ValueError(f"Unsupported USE32 code in {path}")
        base = len(owners)
        for seg in ne.segments:
            owners[base + seg.index] = (ne.module_name, seg.index)

    mapping = out / "win16_imports.json"
    mapping.write_text(json.dumps(ordinal_map(libraries), sort_keys=True), encoding="ascii")
    args = [sys.executable, driver or PC / "tools/ne/ne_link.py", "--work", out,
            "--selector-step", str(selector_step), "--shims", PC / "runtime/win16/host",
            "--shims", shims]
    if seeds:
        seed_file = out / "seeds.json"
        seed_file.write_text(json.dumps(seeds, sort_keys=True), encoding="ascii")
        args.extend(["--seeds", seed_file])
    subprocess.run([*args, *modules], check=True,
                   env=dict(os.environ, PCRECOMP_WIN16_IMPORTS=str(mapping)))
    # Index the actual emitted entry points. Do not count abort stubs or
    # artificial dispatch cases as recovered source functions.
    entries = []
    for file in sorted((out / "src").glob("seg*.c")):
        text = file.read_text(encoding="utf-8")
        for seg, offset in re.findall(r'^\s*TRACE_FN\("seg(\d+)_([0-9A-F]+)"\);', text, re.M):
            module, local = owners[int(seg)]
            entries.append(f"{module} {local:03d}:{offset}")
    if not entries or len(entries) != len(set(entries)):
        raise ValueError("Empty or duplicate NE entry inventory")
    (out / "blocks.txt").write_text("\n".join(entries) + "\n", encoding="ascii")
