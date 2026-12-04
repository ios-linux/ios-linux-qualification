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
  if [[ "${XCODE_NETWORK:-false}" == true ]]; then
    bash scripts/qualification/https-evidence.sh x86sim "$device" "$bundle" "$evidence"
    exit 0
  fi
  if [[ "${XCODE_SHARE_EXTENSION:-false}" == true ]]; then
    trap 'timeout 15 "${sim[@]}" snapshot --json > "$evidence/share-final-tree.json" || true
          timeout 15 "${sim[@]}" screenshot "$evidence/share-final.png" || true' EXIT
    installed=$("${sim[@]}" get_app_container "$bundle" app)
    bash scripts/qualification/check-share-extension-package.sh "$installed" "$evidence/installed"
    timeout 45 "${sim[@]}" launch --oslog "$bundle" | tee "$evidence/share-host-launch.txt"
    "${sim[@]}" wait-for 'Share fixture ready' --timeout 75 | tee "$evidence/share-host-ready.txt"
    "${sim[@]}" tap 'button:Share synthetic sample'
    "${sim[@]}" wait-for 'Qualification Share' --timeout 45 | tee "$evidence/share-entry.txt"
    "${sim[@]}" tap 'Qualification Share'
    "${sim[@]}" wait-for 'Extension received synthetic text' --timeout 60 | tee "$evidence/share-extension-result.txt"
    exit 0
  fi
  launch_env=(--env "QUALIFICATION_NONCE=$nonce")
  if [[ "${XCODE_ASSET_CATALOG:-false}" == true ]]; then
    launch_env+=(--env QUALIFICATION_ASSET_CATALOG=1)
    installed=$("${sim[@]}" get_app_container "$bundle" app)
    test -s "$installed/Assets.car"
    cmp "$product/Assets.car" "$installed/Assets.car"
    shasum -a 256 "$installed/Assets.car" > "$evidence/installed-asset-output.txt"
  fi
  /usr/bin/time -p "${sim[@]}" launch --oslog "${launch_env[@]}" "$bundle"
  if ! "${sim[@]}" wait-for 'SwiftUI reference' --timeout 120; then
    timeout 15 "${sim[@]}" app-state "$bundle" > "$evidence/initial-app-state.txt" 2>&1 || true
    timeout 15 "${sim[@]}" logs "$bundle" > "$evidence/initial-app.log" 2>&1 || true
    timeout 15 "${sim[@]}" screenshot "$evidence/initial-launch-failure.png" || true
    [[ "${XCODE_ASSET_CATALOG:-false}" == true ]]
    timeout 45 "${sim[@]}" launch --terminate-running-process --oslog "${launch_env[@]}" "$bundle"
    "${sim[@]}" wait-for 'SwiftUI reference' --timeout 75
  fi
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
