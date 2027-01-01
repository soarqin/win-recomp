"""Check software interrupt paths. This static inspection never awards coverage."""
import csv
from pathlib import Path

import capstone


def inspect(generated, out, module, expected):
    image = (generated / "mem_image.bin").read_bytes()
    inventory = set((generated / "blocks.txt").read_text(encoding="ascii").splitlines())
    decoder = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    decoder.detail = True
    rows = []
    for entry, (target, trap) in sorted(expected.items()):
        if f"{module} {entry:08X}" not in inventory:
            raise AssertionError(f"Trap entry changed at {entry:08X}")
        address = entry
        path = []
        for _ in range(16):
            offset = address - 0x400000
            ins = next(decoder.disasm(image[offset:offset + 15], address, count=1))
            path.append(f"{address:08X}")
            if address == target:
                if bytes(ins.bytes) != trap:
                    raise AssertionError(f"Changed interrupt at {target:08X}")
                rows.append((module, f"{entry:08X}", " ".join(path), trap.hex()))
                break
            if ins.mnemonic == "jmp" and ins.operands[0].type == capstone.x86.X86_OP_IMM:
                address = ins.operands[0].imm
            elif ins.mnemonic in ("add", "pop", "mov"):
                address += ins.size
            else:
                raise AssertionError(f"Unexpected instruction at {address:08X}")
        else:
            raise AssertionError(f"No trap reached from {entry:08X}")
    report = Path(out) / "traps.tsv"
    with report.open("x", encoding="ascii", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t")
        writer.writerow(("module", "entry", "instruction_path", "interrupt"))
        writer.writerows(rows)
    print(f"Static interrupt paths: {len(rows)} {report}", flush=True)
