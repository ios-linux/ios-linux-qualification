#!/usr/bin/env bash
set -euo pipefail

app=$1
sdk="$app/Contents/Developer/Platforms/iPhoneSimulator.platform/Developer/SDKs/iPhoneSimulator27.2.sdk"
output=$2
konan="$HOME/.konan/kotlin-native-prebuilt-linux-x86_64-2.2.20"
konan_properties="$konan/konan/konan.properties"
llvm=/usr/lib/llvm-20
native="$PWD/shared/src/nativeInterop/cinterop"
targets=(
  macos_x64 macos_arm64 ios_arm64 ios_x64 ios_simulator_arm64
  tvos_arm64 tvos_x64 tvos_simulator_arm64
  watchos_arm32 watchos_arm64 watchos_device_arm64 watchos_x64 watchos_simulator_arm64
)
test "${GITHUB_ACTIONS:-false}" = true
test ! -e /usr/bin/xcrun && test ! -L /usr/bin/xcrun
test -d "$sdk"
export QUALIFICATION_XCODE_INFO_PLIST="$app/Contents/Info.plist"
export QUALIFICATION_XCODE_SIMULATOR_SDK="$sdk"
export QUALIFICATION_DARWIN_LD="$llvm/bin/ld64.lld"
test -x "$QUALIFICATION_DARWIN_LD"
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
sudo install -m 755 "$GITHUB_WORKSPACE/scripts/qualification/xcross-cinterop-xcrun.sh" /usr/bin/xcrun
cleanup() {
  sudo rm -f /usr/bin/xcrun
  mv -f "$backup" "$konan_properties"
}
trap cleanup EXIT
printf '\n%s\n' "${overrides[@]}" >> "$konan_properties"
properties=$(IFS=';'; printf '%s' "${overrides[*]}")
sha256sum "$native/qualification.h" "$native/qualification.def"
/usr/bin/time -v timeout 150 "$konan/bin/cinterop" -target ios_simulator_arm64 \
  -Xoverride-konan-properties "$properties" -def "$native/qualification.def" \
  -compiler-option "-I$native" -o "$output"
test -s "$output.klib"
sha256sum "$output.klib"
unzip -p "$output.klib" default/manifest
