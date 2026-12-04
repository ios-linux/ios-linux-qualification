#!/usr/bin/env bash
set -euo pipefail

device=$1
evidence=$2
input="$RUNNER_TEMP/xctest-input"
plan=$(find "$input/Products" -maxdepth 1 -name '*.xctestrun' -print -quit)
test -n "$plan"
cp "$input/fixture-revision.txt" "$evidence/xcuitest-fixture-revision.txt"
target=QualificationUITests/QualificationUITests
args=("$device" --xctestrun "$plan" --platform "$input/Platforms" --timeout 360)

success=0
failure=0
printf 'interaction_start=%s\n' "$(date -u +%FT%TZ)"
/usr/bin/time -p timeout 540 x86sim test "${args[@]}" \
  --only-testing "$target/testNativeAccessibilityAndInteraction" \
  --out "$input/success" --junit "$evidence/xcuitest-success.xml" \
  2>&1 | tee "$evidence/xcuitest-success.log" || success=$?
printf 'negative_control_start=%s\n' "$(date -u +%FT%TZ)"
/usr/bin/time -p timeout 540 x86sim test "${args[@]}" \
  --only-testing "$target/testInjectedFailure" \
  --out "$input/failure" --junit "$evidence/xcuitest-failure.xml" \
  2>&1 | tee "$evidence/xcuitest-failure.log" || failure=$?
printf 'success_exit=%s\nfailure_exit=%s\n' "$success" "$failure" | tee "$evidence/xcuitest-exit.txt"
[[ "$success" == 0 && "$failure" == 1 ]]
grep -F 'testNativeAccessibilityAndInteraction' "$evidence/xcuitest-success.xml"
grep -F 'QUALIFICATION_EXPECTED_FAILURE' "$evidence/xcuitest-failure.xml"
