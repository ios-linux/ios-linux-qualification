"""Verify the XML entitlement slot in the qualification app's Mach-O signature."""

import json
import plistlib
import struct
import sys
from pathlib import Path


binary = Path(sys.argv[1]).read_bytes()
expected = plistlib.loads(Path(sys.argv[2]).read_bytes())
magic, _, _, _, command_count, _, _, _ = struct.unpack_from("<8I", binary)
if magic != 0xFEEDFACF:
    raise SystemExit("Expected a thin 64-bit little-endian Mach-O")

offset = 32
for _ in range(command_count):
    command, command_size = struct.unpack_from("<2I", binary, offset)
    if command == 0x1D:  # LC_CODE_SIGNATURE
        signature_offset, signature_size = struct.unpack_from("<2I", binary, offset + 8)
        signature = binary[signature_offset:signature_offset + signature_size]
        break
    offset += command_size
else:
    raise SystemExit("Code signature load command is absent")

magic, total_size, slot_count = struct.unpack_from(">3I", signature)
if magic != 0xFADE0CC0 or total_size > len(signature):
    raise SystemExit("Expected an embedded signature superblob")
for index in range(slot_count):
    slot, start = struct.unpack_from(">2I", signature, 12 + index * 8)
    if slot == 5:  # CSSLOT_ENTITLEMENTS
        magic, size = struct.unpack_from(">2I", signature, start)
        if magic != 0xFADE7171 or not 8 < size <= total_size - start:
            raise SystemExit("Malformed XML entitlement slot")
        entitlements = plistlib.loads(signature[start + 8:start + size])
        print(json.dumps(entitlements, indent=2, sort_keys=True))
        if any(entitlements.get(key) != value for key, value in expected.items()):
            raise SystemExit("Embedded fixture entitlements do not match the requested app identity and group")
        break
else:
    raise SystemExit("XML entitlements are absent from the code signature")
