#!/usr/bin/env bash
set -euo pipefail

app=$1
output=$2
language=${3:-c}
konan_target=${4:-ios_simulator_arm64}
platforms="$app/Contents/Developer/Platforms"
simulator_sdk="$platforms/iPhoneSimulator.platform/Developer/SDKs/iPhoneSimulator27.2.sdk"
device_sdk="$platforms/iPhoneOS.platform/Developer/SDKs/iPhoneOS27.2.sdk"
case "$konan_target" in
  ios_simulator_arm64) sdk="$simulator_sdk" ;;
  ios_arm64) [[ "$language" == c ]]; sdk="$device_sdk" ;;
  *) exit 2 ;;
esac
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
export QUALIFICATION_XCODE_SIMULATOR_SDK="$simulator_sdk"
export QUALIFICATION_XCODE_DEVICE_SDK="$device_sdk"
export QUALIFICATION_DARWIN_LD="$llvm/bin/ld64.lld"
test -x "$QUALIFICATION_DARWIN_LD"
test -x "$konan/bin/cinterop"
test -f "$konan_properties"
overrides=("additionalToolsDir.linux_x64=$llvm")
for target in "${targets[@]}"; do
  target_sdk="$simulator_sdk"
  if [[ "$target" == ios_arm64 && "$konan_target" == ios_arm64 ]]; then
    target_sdk="$device_sdk"
  fi
  overrides+=("targetSysRoot.$target=$target_sdk" "targetToolchain.linux_x64-$target=$llvm")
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
library_directory="$(dirname "$output")"
compiler_options=(-compiler-option "-I$native")
case "$language" in
  c)
    definition="$native/qualification.def"
    sha256sum "$native/qualification.h" "$definition"
    ;;
  objc)
    object="$library_directory/QualificationArithmetic.o"
    archive="$library_directory/libQualificationArithmetic.a"
    definition="$library_directory/qualification-objc.def"
    clang --version
    /usr/bin/time -p timeout 90 clang -target arm64-apple-ios18.0-simulator -isysroot "$sdk" \
      -fobjc-arc -fno-modules -c "$native/QualificationArithmetic.m" -o "$object"
    llvm-readobj-18 --file-headers --macho-version-min "$object"
    llvm-nm-18 "$object" | grep -F '_OBJC_CLASS_$_QualificationArithmetic'
    llvm-ar-18 rcs "$archive" "$object"
    cp "$native/qualification-objc.def" "$definition"
    printf 'libraryPaths = %s\n' "$library_directory" >> "$definition"
    sha256sum "$native/QualificationArithmetic.h" "$native/QualificationArithmetic.m" \
      "$definition" "$archive"
    ;;
  xxhash)
    version=e626a72bc2321cd320e953a0ccf1584cad60f363
    upstream="$library_directory/xxhash"
    mkdir -p "$upstream"
    printf 'xxhash_commit=%s\n' "$version"
    for source in xxhash.c xxhash.h; do
      curl --fail --silent --show-error --retry 2 --max-time 60 --proto '=https' \
        "https://raw.githubusercontent.com/Cyan4973/xxHash/$version/$source" -o "$upstream/$source"
    done
    [[ "$(git hash-object "$upstream/xxhash.c")" == e60cc37f13c27ff0668ec2535937df3f4c097ec2 ]]
    [[ "$(git hash-object "$upstream/xxhash.h")" == 78fc2e8dbf6db809650fbb59762c5566a71677ca ]]
    object="$library_directory/xxhash.o"
    archive="$library_directory/libQualificationXxhash.a"
    definition="$library_directory/qualification-xxhash.def"
    clang --version
    /usr/bin/time -p timeout 90 clang -target arm64-apple-ios15.0-simulator -isysroot "$sdk" \
      -O2 -c "$upstream/xxhash.c" -o "$object"
    llvm-readobj-18 --file-headers --macho-version-min "$object" |
      tee "$library_directory/xxhash-target.txt"
    grep -E '^[[:space:]]+Version: 15\.0([[:space:]]|$)' "$library_directory/xxhash-target.txt"
    llvm-nm-18 "$object" | grep -E ' [Tt] _XXH64$'
    llvm-ar-18 rcs "$archive" "$object"
    cp "$native/qualification-xxhash.def" "$definition"
    printf 'libraryPaths = %s\n' "$library_directory" >> "$definition"
    sha256sum "$upstream/xxhash.c" "$upstream/xxhash.h" "$definition" "$archive"
    compiler_options+=(-compiler-option "-I$upstream")
    ;;
  *) exit 2 ;;
esac
/usr/bin/time -v timeout 150 "$konan/bin/cinterop" -target "$konan_target" \
  -Xoverride-konan-properties "$properties" -def "$definition" \
  "${compiler_options[@]}" -o "$output"
test -s "$output.klib"
sha256sum "$output.klib"
manifest=$(unzip -p "$output.klib" default/manifest)
printf '%s\n' "$manifest"
if [[ "$konan_target" == ios_arm64 ]]; then
  grep -Fx "native_targets=$konan_target" <<<"$manifest"
fi
if [[ "$language" == objc ]]; then
  unzip -Z -1 "$output.klib" | grep -F '/libQualificationArithmetic.a'
elif [[ "$language" == xxhash ]]; then
  unzip -Z -1 "$output.klib" | grep -F '/libQualificationXxhash.a'
fi
