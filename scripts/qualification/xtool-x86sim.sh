#!/usr/bin/env bash
set -euo pipefail

device=$1
evidence=$2
bundle=org.ioslinuxqualification.xtool
app="$PWD/fixtures/xtool-probe/xtool/QualificationProbe.app"

TOOL=xtool bash scripts/qualification/hosted-xcode-sdk-build.sh 2>&1 | tee "$evidence/xtool-build.log"
cp "$RUNNER_TEMP/build-products.txt" "$evidence/xtool-macho.txt"
{
  /usr/bin/time -p x86sim --phone "$device" install "$app"
  /usr/bin/time -p x86sim --phone "$device" launch "$bundle"
  x86sim --phone "$device" wait-for 'SwiftUI reference' --timeout 120
  x86sim --phone "$device" wait-for 'Count: 0' --timeout 30
  x86sim --phone "$device" snapshot --json > "$evidence/xtool-swiftui-before.json"
  x86sim --phone "$device" screenshot "$evidence/xtool-swiftui-before.png"
  /usr/bin/time -p x86sim --phone "$device" tap 'button:Increment'
  x86sim --phone "$device" wait-for 'Count: 1' --timeout 30
  x86sim --phone "$device" snapshot --json > "$evidence/xtool-swiftui-after.json"
  x86sim --phone "$device" screenshot "$evidence/xtool-swiftui-after.png"
  data_root=$(x86sim --phone "$device" get_app_container "$bundle" data)
  marker=$(cat "$data_root/Documents/qualification.txt")
  [[ "$marker" == swiftui-view-task-executed ]]
  printf 'marker=%s\n' "$marker"
} 2>&1 | tee "$evidence/xtool-swiftui.log"
