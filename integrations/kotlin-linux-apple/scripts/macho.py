"""Verify a thin arm64 image and its LC_BUILD_VERSION directly."""
import struct
import sys
from pathlib import Path
data = Path(sys.argv[1]).read_bytes()
magic, cpu, _, kind, count, _, _, _ = struct.unpack_from("<8I", data)
assert (magic, cpu) == (0xfeedfacf, 0x0100000c)
if len(sys.argv) > 3:
    assert kind == int(sys.argv[3]), kind
offset = 32
versions = []
for _ in range(count):
    cmd, size = struct.unpack_from("<II", data, offset)
    assert size >= 8 and offset + size <= len(data)
    if cmd == 0x32:
        versions.append(struct.unpack_from("<II", data, offset + 8))
    offset += size
assert versions == [(int(sys.argv[2]), 17 << 16)], versions
