#!/usr/bin/env bash
set -euo pipefail

evidence=$1
shift
[[ "$#" -gt 0 ]]
mkdir -p "$evidence"

positive=0
negative=0
/usr/bin/time -p "$@" '--ktest_filter=*ProbeStateTest.*' 2>&1 \
  | tee "$evidence/positive.log" || positive=$?
QUALIFICATION_KOTLIN_INJECT_FAILURE=1 SIMCTL_CHILD_QUALIFICATION_KOTLIN_INJECT_FAILURE=1 \
  /usr/bin/time -p "$@" '--ktest_filter=*GuestInjectionTest.failurePropagatesInGuest' 2>&1 \
  | tee "$evidence/negative.log" || negative=$?
printf 'positive_exit=%s\nnegative_exit=%s\n' "$positive" "$negative" | tee "$evidence/exit.txt"
[[ "$positive" == 0 && "$negative" == 1 ]]
if grep -Fq 'x86sim spawn: still running after' "$evidence/negative.log"; then
  printf 'The injected assertion did not finish before the guest deadline.\n' >&2
  exit 1
fi
grep -E '^\[ +OK +\].*ProbeStateTest\.initialLabelAndRenderingState' "$evidence/positive.log"
grep -E '^\[ +OK +\].*ProbeStateTest\.incrementChangesTheLabelAndRenderingState' "$evidence/positive.log"
grep -E '^\[  PASSED  \] 2 tests?\.' "$evidence/positive.log"
grep -E '^\[ +FAILED +\].*GuestInjectionTest\.failurePropagatesInGuest' "$evidence/negative.log"
grep -F 'QUALIFICATION_KOTLIN_NEGATIVE' "$evidence/negative.log"
