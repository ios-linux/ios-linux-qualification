#!/usr/bin/env bash
set -euo pipefail

sdk=$1
output=$2
konan="$HOME/.konan/kotlin-native-prebuilt-linux-x86_64-2.2.20"
konan_properties="$konan/konan/konan.properties"
llvm=/usr/lib/llvm-18
native="$PWD/shared/src/nativeInterop/cinterop"
targets=(
  macos_x64 macos_arm64 ios_arm64 ios_x64 ios_simulator_arm64
  tvos_arm64 tvos_x64 tvos_simulator_arm64
  watchos_arm32 watchos_arm64 watchos_device_arm64 watchos_x64 watchos_simulator_arm64
)
test -d "$sdk"
test -x "$konan/bin/cinterop"
test -f "$konan_properties"
overrides=("additionalToolsDir.linux_x64=$llvm")
for target in "${targets[@]}"; do
  overrides+=("targetSysRoot.$target=$sdk" "targetToolchain.linux_x64-$target=$llvm")
done
# The CLI creates its first PlatformManager before applying the argument overrides.
backup=$(mktemp "${konan_properties}.qualification.XXXXXX")
cp -p "$konan_properties" "$backup"
trap 'mv -f "$backup" "$konan_properties"' EXIT
printf '\n%s\n' "${overrides[@]}" >> "$konan_properties"
properties=$(IFS=';'; printf '%s' "${overrides[*]}")
sha256sum "$native/qualification.h" "$native/qualification.def"
/usr/bin/time -v timeout 150 "$konan/bin/cinterop" -target ios_simulator_arm64 \
  -Xoverride-konan-properties "$properties" -def "$native/qualification.def" \
  -compiler-option "-I$native" -o "$output"
test -s "$output.klib"
sha256sum "$output.klib"
unzip -p "$output.klib" default/manifest
