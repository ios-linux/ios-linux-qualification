#!/usr/bin/env bash
set -euo pipefail

device=$1
evidence=$2
bundle=org.ioslinuxqualification.xtool
app="$PWD/fixtures/xtool-probe/xtool/QualificationProbe.app"

if [[ "${UI_SECURE_FIELD:-false}" == true ]]; then
  export X86SIM_NO_AUTO_AOT=1
fi
TOOL=xtool bash scripts/qualification/hosted-xcode-sdk-build.sh 2>&1 | tee "$evidence/xtool-build.log"
cp "$RUNNER_TEMP/build-products.txt" "$evidence/xtool-macho.txt"
{
  /usr/bin/time -p x86sim --phone "$device" install "$app"
  /usr/bin/time -p x86sim --phone "$device" launch "$bundle"
  x86sim --phone "$device" wait-for 'SwiftUI reference' --timeout 120
  data_root=$(x86sim --phone "$device" get_app_container "$bundle" data)
  if [[ "${UI_SECURE_FIELD:-false}" == true ]]; then
    test ! -e "$data_root/Documents/qualification-secure-seeded.txt"
  else
    x86sim --phone "$device" wait-for 'Count: 0' --timeout 30
    x86sim --phone "$device" snapshot --json > "$evidence/xtool-swiftui-before.json"
    x86sim --phone "$device" screenshot "$evidence/xtool-swiftui-before.png"
    /usr/bin/time -p x86sim --phone "$device" tap 'button:Increment'
    x86sim --phone "$device" wait-for 'Count: 1' --timeout 30
    x86sim --phone "$device" snapshot --json > "$evidence/xtool-swiftui-after.json"
    x86sim --phone "$device" screenshot "$evidence/xtool-swiftui-after.png"
    marker=$(cat "$data_root/Documents/qualification.txt")
    [[ "$marker" == swiftui-view-task-executed ]]
    printf 'marker=%s\n' "$marker"
  fi
} 2>&1 | tee "$evidence/xtool-swiftui.log"
