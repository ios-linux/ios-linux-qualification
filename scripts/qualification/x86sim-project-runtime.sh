#!/usr/bin/env bash
set -euo pipefail

device=$1
evidence=$2
bundle=org.ioslinuxqualification.reference
product=$(<"$evidence/app-path.txt")
nonce="x86sim-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
sim=(x86sim --phone "$device")

{
  /usr/bin/time -p env X86SIM_APP_AOT=0 "${sim[@]}" install "$product"
  launch_env=(--env "QUALIFICATION_NONCE=$nonce")
  if [[ "${XCODE_ASSET_CATALOG:-false}" == true ]]; then
    launch_env+=(--env QUALIFICATION_ASSET_CATALOG=1)
  fi
  /usr/bin/time -p "${sim[@]}" launch "${launch_env[@]}" "$bundle"
  "${sim[@]}" wait-for 'SwiftUI reference' --timeout 120
  "${sim[@]}" wait-for 'Count: 0' --timeout 30
  container=$("${sim[@]}" get_app_container "$bundle" data)
  grep -Fx "swiftui-view-task-executed:$nonce" "$container/Documents/qualification.txt" |
    tee "$evidence/launch-marker.txt"
  if [[ "${XCODE_ASSET_CATALOG:-false}" == true ]]; then
    jq -e 'select(. == [32, 128, 224, 255])' "$container/Documents/qualification-asset-rgba.json" |
      tee "$evidence/asset-runtime-rgba.json"
  fi
  "${sim[@]}" snapshot --json > "$evidence/before.json"
  jq -e --arg bundle "$bundle" 'any(.elements[]; .app == $bundle and .label == "Count: 0" and .id == "reference-count")' "$evidence/before.json"
  "${sim[@]}" screenshot "$evidence/before.png"
  /usr/bin/time -p "${sim[@]}" tap 'button:Increment'
  "${sim[@]}" wait-for 'Count: 1' --timeout 45
  "${sim[@]}" snapshot --json > "$evidence/after.json"
  jq -e --arg bundle "$bundle" 'any(.elements[]; .app == $bundle and .label == "Count: 1" and .id == "reference-count")' "$evidence/after.json"
  "${sim[@]}" screenshot "$evidence/after.png"
} 2>&1 | tee "$evidence/runtime.log"
