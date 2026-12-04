#!/usr/bin/env bash
set -euo pipefail

device=$1
evidence=$2
platform=/mnt/qualification/Xcode.app/Contents/Developer/Platforms
work=$(mktemp -d "$RUNNER_TEMP/swiftpm-parallel.XXXXXX")
trap 'rm -rf "$work"' EXIT
mkdir -p "$evidence"

export QUALIFICATION_SWIFTPM_PARALLEL=true
status=0
/usr/bin/time -p timeout 660 x86sim dev test --xctest "$PWD/fixtures/swift-logic-tests" --phone "$device" -- \
  --platform "$platform" --timeout 180 --parallel-testing --parallel-workers 2 \
  --only-testing QualificationLogicTests/ParallelCounterA/testFirstWorker \
  --only-testing QualificationLogicTests/ParallelCounterB/testSecondWorker \
  --coverage --result-bundle "$work/Qualification.xcresult" --out "$work/out" \
  --junit "$evidence/parallel.xml" --json "$evidence/parallel.json" \
  2>&1 | tee "$evidence/parallel.log" || status=$?
printf 'engine_exit=%s\n' "$status" | tee "$evidence/exit.txt"
rg --color never --no-heading --no-filename 'QUALIFICATION_WORKER [ab] (start|end) [0-9]+ [0-9]+\.[0-9]+' "$work/out" "$evidence/parallel.log" |
  sed -nE 's/^.*(QUALIFICATION_WORKER [ab] (start|end) [0-9]+ [0-9]+\.[0-9]+).*$/\1/p' |
  sort -u > "$evidence/worker-events.txt" || true
find "$work" -type f -printf '%P\n' | sort > "$evidence/result-files.txt"
test "$status" -eq 0
python3 scripts/qualification/require-junit-execution.py "$evidence/parallel.xml"
python3 - "$evidence" "$work" <<'PY'
import json
import plistlib
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

evidence, work = map(Path, sys.argv[1:])
cases = ET.parse(evidence / "parallel.xml").findall(".//testcase")
assert {case.attrib["name"] for case in cases} == {"testFirstWorker", "testSecondWorker"}
assert len(cases) == 2 and not any(list(case) for case in cases)
workers = {}
for line in (evidence / "worker-events.txt").read_text().splitlines():
    _, worker, phase, pid, seconds = line.split()
    workers.setdefault(worker, {})[phase] = {"pid": int(pid), "seconds": float(seconds)}
assert set(workers) == {"a", "b"}
assert all(events["start"]["pid"] == events["end"]["pid"] for events in workers.values())
assert workers["a"]["start"]["pid"] != workers["b"]["start"]["pid"]
overlap = min(events["end"]["seconds"] for events in workers.values()) - max(
    events["start"]["seconds"] for events in workers.values())
assert overlap > 0, workers

report = work / "out/coverage/report.txt"
assert report.is_file() and "Counter.swift" in report.read_text()
(evidence / "counter-coverage.txt").write_text(
    "\n".join(line for line in report.read_text().splitlines() if "Counter.swift" in line) + "\n")
with (work / "Qualification.xcresult/Info.plist").open("rb") as stream:
    info = plistlib.load(stream)
assert info.get("rootId"), "Missing xcresult root record"
(evidence / "parallel-verification.json").write_text(json.dumps({
    "workers": workers, "overlap_seconds": overlap, "xcresult_root_record": True,
    "coverage_report_contains_original_counter": True,
}, indent=2) + "\n")
PY
