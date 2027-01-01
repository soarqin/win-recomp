"""Static PE32 ports with a guest IAT and a separate private memory image."""
import struct

import pefile

from common.translate32 import generate_pe
from common.windows import image_kind


def bind_breakpoints(src, memory, base, sites):
    remaining = set(sites)
    for va in remaining:
        if va < base or memory[va-base:va-base+1] != b"\xcc":
            raise ValueError(f"Expected INT3 at {va:#x}")
    for path in src.glob("recomp_0*.c"):
        body = path.read_text(encoding="ascii")
        before = body
        for va in sites:
            marker = f"/* 0x{va:08X}: int3  */"
            if marker not in body:
                continue
            old = "/* int3 breakpoint */ { RECOMP_REGS_OUT(); return; } " + marker
            if va not in remaining or body.count(old) != 1:
                raise ValueError(f"Unexpected breakpoint lift at {va:#x}")
            body = body.replace(old, f"RECOMP_TRAP(0x80000003u, 0x{va:08X}u); return; " + marker)
            remaining.remove(va)
        if body != before:
            path.write_text(body, encoding="ascii")
    if remaining:
        raise ValueError(f"Missing INT3 sites {sorted(remaining)}")


def lift(image, out, *, noncode=(), seeds=(), breakpoints=()):
    if image_kind(image) != "win32":
        raise ValueError(f"Expected PE32: {image}")
    generate_pe(out, image, seeds=seeds, noncode=noncode)
    with pefile.PE(str(image)) as pe:
        base = pe.OPTIONAL_HEADER.ImageBase
        size = pe.OPTIONAL_HEADER.SizeOfImage
        memory = bytearray(size)
        data = pe.get_memory_mapped_image()
        memory[:len(data)] = data
        imports = []
        for dll in pe.DIRECTORY_ENTRY_IMPORT:
            for imp in dll.imports:
                name = imp.name.decode("ascii") if imp.name else f"{dll.dll.decode('ascii').split('.')[0]}_{imp.ordinal}"
                imports.append(f'IMPORT({name}, 0x{imp.address:08X})\n')
                struct.pack_into("<I", memory, imp.address - base, imp.address)
        src = out / "src"
        if breakpoints:
            bind_breakpoints(src, memory, base, breakpoints)
        (src / "imports.h").write_text("".join(imports), encoding="ascii")
        (src / "image.h").write_text(f"#define IMAGE_BASE {base:#x}\n#define IMAGE_SIZE {size:#x}\n",
                                     encoding="ascii")
        (out / "mem_image.bin").write_bytes(memory)
