"""Prepare copies of the two games' original SSAV council saves."""
import struct

from common import replay
from common.tests.pe_suite import check_save


def members(heads, owners, links):
    """Reject dangling links, shared tails, cycles and orphaned owned records."""
    seen = set()
    for ruler, node in enumerate(heads):
        while node != -1:
            if not 0 <= node < len(owners) or node in seen or owners[node] != ruler:
                raise ValueError("Invalid SSAV ownership chain")
            seen.add(node)
            node = links[node]
    if seen != {i for i, owner in enumerate(owners) if owner != -1}:
        raise ValueError("Unlinked SSAV record")


def prepare(work, source, size, digest, revision, layout, variant):
    buf = bytearray(check_save(source, size, digest).read_bytes())

    def read(at):
        return struct.unpack_from("<i", buf, at)[0]

    def write(at, value):
        struct.pack_into("<i", buf, at, value)

    if (buf[:8] != b"SSAV" + revision or buf[23:26] != b"01 " or buf[30:33] != b"008"
            or buf[38:41] != b"190" or struct.unpack_from("<iii", buf, 80) != (0, 18, 190)):
        raise ValueError("Expected Cao Cao's opening council")

    def table(index, spec):
        base, size, count = spec
        rows = [base + i * size for i in range(count)]
        if (read(index), read(index + 8)) != (base, count) or any(read(row) != size for row in rows):
            raise ValueError("Unexpected SSAV record layout")
        return rows

    rulers, towns, officers = [table(i, spec) for i, spec in zip((108, 128, 424), layout)]
    rs, ts, gs = [spec[1] for spec in layout]

    def transfer(rows, owner, link, head, claim=False):
        def validate():
            members([read(r + head) for r in rulers], [read(r + owner) for r in rows],
                    [read(r + link) for r in rows])

        validate()
        if variant == "loss":
            target, donors = 1, [0]
        else:
            target, donors = 0, range({"win": 1, "one": 2, "two": 3}[variant], 18)
        dest = rulers[target] + head
        for ruler in donors:
            pos = rulers[ruler] + head
            node = read(pos)
            write(pos, -1)
            while node != -1:
                row = rows[node]
                write(row + owner, target)
                nxt = read(row + link)
                write(row + link, read(dest))
                write(dest, node)
                node = nxt
        if claim and target == 0:
            for node, row in enumerate(rows):
                if read(row + owner) == -1 and read(row + ts - 12) != 1:
                    if read(row + link) != -1:
                        raise ValueError("Linked neutral city")
                    write(row + link, read(dest))
                    write(dest, node)
                    write(row + owner, target)
        validate()
        return sum(read(row + owner) == 0 for row in rows)

    if variant in (279, 280, 281):
        write(88, variant)
        buf[38:41] = str(variant).encode("ascii")
    else:
        cities = transfer(towns, 20, ts - 8, rs - 22, claim=True)
        generals = transfer(officers, gs - 44, gs - 28, 28)
        buf[23:25] = f"{cities:02}".encode("ascii")
        buf[30:33] = f"{generals:03}".encode("ascii")

    dest = replay.directory(work, f"save-{variant}-") / source.name
    dest.write_bytes(buf)
    return dest
