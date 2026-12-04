#!/usr/bin/env bash
set -euo pipefail

evidence="$RUNNER_TEMP/multi-device-evidence"
mkdir -p "$evidence"
pids=()
start=$SECONDS
for index in 1 2; do
  env REFERENCE_EVIDENCE="$evidence/device-$index" REFERENCE_NONCE="host-local-$index" \
    REFERENCE_MARKER="swiftui-view-task-executed:host-local-$index" \
    bash scripts/qualification/macos-reference.sh > "$evidence/job-$index.log" 2>&1 &
  pids+=("$!")
done
result=0
for pid in "${pids[@]}"; do
  if ! wait "$pid"; then
    result=1
  fi
done
if [[ "$result" != 0 ]]; then
  printf '%s\n' 'At least one simulator did not reach its expected app state.'
  exit "$result"
fi

first=$(awk -F= '$1 == "data_container_id_sha256" {print $2}' "$evidence/device-1/execution.txt")
second=$(awk -F= '$1 == "data_container_id_sha256" {print $2}' "$evidence/device-2/execution.txt")
[[ -n "$first" && -n "$second" && "$first" != "$second" ]]
printf 'devices=2\ndistinct_data_containers=true\nwall_seconds=%s\n' "$((SECONDS - start))" \
  | tee "$evidence/isolation.txt"
