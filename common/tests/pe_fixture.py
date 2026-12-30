"""A self-authored PE32 executable with a single arithmetic function."""
import struct


def fixture(path):
    data = bytearray(1024)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 60, 128)
    struct.pack_into("<4sHHIIIHH", data, 128, b"PE\0\0", 0x14C, 1, 0, 0, 0, 224, 0x103)
    opt = 152
    struct.pack_into("<HBBIIIIIIIII", data, opt, 0x10B, 6, 0, 512, 0, 0, 4096, 4096, 0,
                     0x400000, 4096, 512)
    struct.pack_into("<HHHHHHIIIIHHIIIIII", data, opt + 40, 4, 0, 0, 0, 4, 0, 0, 8192, 512,
                     0, 3, 0, 1 << 20, 4096, 1 << 20, 4096, 0, 16)
    # mov eax,[esp+4] / imul eax,eax,7 / add eax,3 / ret
    code = bytes.fromhex("8B 44 24 04 6B C0 07 83 C0 03 C3")
    struct.pack_into("<8sIIIIIIHHI", data, opt + 224, b".text", len(code), 4096, 512, 512,
                     0, 0, 0, 0, 0x60000020)
    data[512:512 + len(code)] = code
    path.write_bytes(data)
