"""Bind the SQLite3MC diagnostic result to the verified Option A handoff."""

from hashlib import file_digest
import json
from pathlib import Path
import sys

from qualification_uita import dump

raw, output, app_sha, probe, link = sys.argv[1:]
payload = json.loads(Path(raw).read_text())
expected = {
    "engine": "SQLite3MultipleCiphers",
    "cipher": "sqlcipher",
    "legacy": 4,
    "fts5_match": True,
    "correct_key_reads_canary": True,
    "wrong_key_denied": True,
    "no_key_denied": True,
}
if (type(payload) is not dict or payload.keys() != expected.keys() or
        any(type(payload[key]) is not type(value) or payload[key] != value
            for key, value in expected.items())):
    raise SystemExit("Unexpected SQLite3MC guest result")

linkage = json.loads(Path(link).read_text())
if linkage["app_sha256"] != app_sha:
    raise SystemExit("SQLite3MC guest result does not match the app handoff")
with Path(probe).open("rb") as handle:
    probe_sha = file_digest(handle, "sha256").hexdigest()
dump(Path(output), {**payload, "app_sha256": app_sha, "probe_sha256": probe_sha,
                    "archive_sha256": linkage["archive_sha256"], "runtime": "x86sim"})
