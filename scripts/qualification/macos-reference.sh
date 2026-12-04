#!/usr/bin/env bash
set -euo pipefail

evidence="$RUNNER_TEMP/reference-evidence"
mkdir -p "$evidence"
workspace=$(mktemp -d "$RUNNER_TEMP/reference-build.XXXXXX")
app="$workspace/Qualification.app"
mkdir "$app"
device=''
cleanup() {
  if [[ -n "$device" ]]; then
    xcrun simctl shutdown "$device" || true
    xcrun simctl delete "$device" || true
  fi
  rm -rf "$workspace"
}
trap cleanup EXIT

{
  printf 'commit=%s\nrun_id=%s\nattempt=%s\nimage=%s\n' \
    "$GITHUB_SHA" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" "${ImageVersion:-unknown}"
  uname -sm
  xcodebuild -version
  xcrun swiftc --version
  xcrun --sdk iphonesimulator --show-sdk-version
  xcrun --sdk iphonesimulator --show-sdk-build-version
  shasum -a 256 fixtures/swiftui/QualificationApp.swift fixtures/swiftui/Info.plist
} | tee "$evidence/provenance.txt"

cp fixtures/swiftui/Info.plist "$app/"
sdk=$(xcrun --sdk iphonesimulator --show-sdk-path)
swift_compiler=$(xcrun --sdk iphonesimulator --find swiftc)
{
  set -x
  /usr/bin/time -lp "$swift_compiler" -sdk "$sdk" -target arm64-apple-ios17.0-simulator \
    -parse-as-library fixtures/swiftui/QualificationApp.swift -o "$app/Qualification"
  set +x
} 2>&1 | tee "$evidence/build.log"

{
  file "$app/Qualification"
  xcrun vtool -show-build "$app/Qualification"
  xcrun otool -L "$app/Qualification"
  shasum -a 256 "$app/Qualification" "$app/Info.plist"
} | tee "$evidence/binary.txt"

xcrun simctl list --json > "$workspace/simctl.json"
selection=$(python3 - "$workspace/simctl.json" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as source:
    inventory = json.load(source)
runtimes = sorted(
    (runtime for runtime in inventory["runtimes"]
     if runtime["isAvailable"] and ".iOS-" in runtime["identifier"]),
    key=lambda runtime: tuple(map(int, runtime["version"].split("."))),
    reverse=True,
)
for runtime in runtimes:
    for device in inventory["devices"].get(runtime["identifier"], []):
        device_type = device.get("deviceTypeIdentifier", "")
        if device["isAvailable"] and ".iPhone-" in device_type:
            print(device_type, runtime["identifier"], runtime["buildversion"])
            sys.exit()
sys.exit("No preinstalled, available iPhone runtime and device pairing")
PY
)
read -r device_type runtime runtime_build <<< "$selection"
printf 'device_type=%s\nruntime=%s\nruntime_build=%s\n' \
  "$device_type" "$runtime" "$runtime_build" | tee "$evidence/runtime.txt"

device=$(xcrun simctl create QualificationReference "$device_type" "$runtime")
{
  start=$SECONDS
  xcrun simctl boot "$device"
  xcrun simctl bootstatus "$device" -b
  printf 'boot_wall_seconds=%s\n' "$((SECONDS - start))"
  start=$SECONDS
  xcrun simctl install "$device" "$app"
  printf 'install_wall_seconds=%s\n' "$((SECONDS - start))"
  start=$SECONDS
  bundle_id=org.ioslinuxqualification.reference
  xcrun simctl launch "$device" "$bundle_id"
  data_root=$(xcrun simctl get_app_container "$device" "$bundle_id" data)
  for (( attempt=1; attempt<=30; attempt++ )); do
    if [[ -s "$data_root/Documents/qualification.txt" ]]; then
      break
    fi
    sleep 1
  done
  marker=$(cat "$data_root/Documents/qualification.txt")
  [[ "$marker" == swiftui-view-task-executed ]]
  printf 'marker=%s\nlaunch_to_marker_wall_seconds=%s\n' "$marker" "$((SECONDS - start))"
} | tee "$evidence/execution.txt"
xcrun simctl io "$device" screenshot "$evidence/fixture.png"
