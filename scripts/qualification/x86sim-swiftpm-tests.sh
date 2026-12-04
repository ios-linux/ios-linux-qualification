#!/usr/bin/env bash
set -euo pipefail

device=$1
evidence=$2
platform=/mnt/qualification/Xcode.app/Contents/Developer/Platforms
fixture="$PWD/fixtures/swift-logic-tests"
selector='QualificationLogicTests/SwiftTestingCounter/injectedFailure()'
work=$(mktemp -d "$RUNNER_TEMP/swiftpm-tests.XXXXXX")
trap 'rm -rf "$work"' EXIT
mkdir -p "$evidence"

{
  sha256sum "$fixture/Package.swift" "$fixture"/Sources/QualificationLogic/*.swift \
    "$fixture"/Tests/QualificationLogicTests/*.swift
  swift --version
} > "$evidence/provenance.log"

args=(dev test --xctest "$fixture" --phone "$device" -- --platform "$platform" --timeout 180)
positive=0
negative=0
/usr/bin/time -p timeout 540 x86sim "${args[@]}" --skip-testing "$selector" \
  --out "$work/positive" --junit "$evidence/positive.xml" \
  --json "$evidence/positive.json" 2>&1 | tee "$evidence/positive.log" || positive=$?
/usr/bin/time -p timeout 360 x86sim "${args[@]}" --only-testing "$selector" \
  --out "$work/negative" --junit "$evidence/negative.xml" \
  --json "$evidence/negative.json" 2>&1 | tee "$evidence/negative.log" || negative=$?
printf 'positive_exit=%s\nnegative_exit=%s\n' "$positive" "$negative" | tee "$evidence/exit.txt"
[[ "$positive" == 0 && "$negative" == 1 ]]

python3 - "$evidence" <<'PY'
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

evidence = Path(sys.argv[1])

def test_cases(name):
    root = ET.parse(evidence / name)
    return {item.attrib["name"].removesuffix("()"): item for item in root.findall(".//testcase")}

positive = test_cases("positive.xml")
for name in ("testCounterAdvancesWithXCTest", "counterAdvancesWithSwiftTesting"):
    assert not list(positive[name]), f"{name} had an unexpected result"
assert positive["disabledCase"].find("skipped") is not None
assert "injectedFailure" not in positive
negative = test_cases("negative.xml")
assert set(negative) == {"injectedFailure"}
failure = negative["injectedFailure"].find("failure")
assert failure is not None and "QUALIFICATION_SWIFT_TESTING_NEGATIVE" in ET.tostring(failure, encoding="unicode")
PY
