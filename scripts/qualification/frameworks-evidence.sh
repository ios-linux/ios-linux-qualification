#!/usr/bin/env bash
set -euo pipefail

backend=$1
device=$2
bundle=$3
evidence=$4
case "$backend" in
  macos)
    launch=(xcrun simctl launch "$device" "$bundle")
    capture=(xcrun simctl io "$device" screenshot)
    data_root=$(xcrun simctl get_app_container "$device" "$bundle" data)
    ;;
  x86sim)
    launch=(timeout 75 x86sim --phone "$device" launch --oslog "$bundle")
    capture=(timeout 20 x86sim --phone "$device" screenshot)
    data_root=$(timeout 30 x86sim --phone "$device" get_app_container "$bundle" data)
    ;;
  *) exit 2 ;;
esac

marker="$data_root/Documents/qualification-frameworks.json"
started=$SECONDS
"${launch[@]}"
for ((attempt = 0; attempt < 85; attempt++)); do
  if [[ -s "$marker" ]] && jq -e '[.clipboard, .audio, .webKit] | all(. != "pending")' "$marker" >/dev/null; then
    break
  fi
  sleep 1
done
printf 'launch_to_observation_wall_seconds=%s\n' "$((SECONDS - started))"
"${capture[@]}" "$evidence/frameworks.png" || true
if [[ "$backend" == x86sim ]]; then
  timeout 15 x86sim --phone "$device" app-state "$bundle" > "$evidence/framework-app-state.txt" 2>&1 || true
  timeout 15 x86sim --phone "$device" logs "$bundle" > "$evidence/framework-app.log" 2>&1 || true
fi
jq . "$marker" | tee "$evidence/framework-results.json"
jq -e '[.clipboard, .audio, .webKit] | all(. == "passed")' "$evidence/framework-results.json" >/dev/null
