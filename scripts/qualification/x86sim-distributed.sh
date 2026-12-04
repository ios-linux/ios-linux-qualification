#!/usr/bin/env bash
set -euo pipefail

evidence=$1
work=$(mktemp -d "$RUNNER_TEMP/x86sim-distributed.XXXXXX")
trap 'rm -rf "$work"' EXIT

{
  deadline=$((SECONDS + 540))
  for slot in 1 2; do
    mkdir "$work/$slot"
    while (( SECONDS < deadline )); do
      if timeout 12 gh run download "$GITHUB_RUN_ID" --repo "$GITHUB_REPOSITORY" \
        --name "x86sim-fanout-ready-$slot" --dir "$work/$slot" >"$work/download.log" 2>&1; then
        break
      fi
      sleep 5
    done
    if [[ ! -s "$work/$slot/fanout-ready.json" ]]; then
      cat "$work/download.log"
      printf 'Runner %s did not publish native fixture readiness.\n' "$slot"
      exit 1
    fi
  done

  jq -s -e '
    if map(.slot) == [1, 2] and (map(.runner_hash) | unique | length) == 2
       and (map(.source_hash) | unique | length) == 1
       and all(.[]; .native_fixture_ready == true)
    then .
    else error("Expected distinct assigned runners and the same verified app fixture")
    end
  ' "$work/1/fanout-ready.json" "$work/2/fanout-ready.json" | tee "$evidence/distributed-readiness.json"

  date -u '+both_runners_ready_observed=%Y-%m-%dT%H:%M:%SZ'
} 2>&1 | tee "$evidence/distributed-execution.log"
