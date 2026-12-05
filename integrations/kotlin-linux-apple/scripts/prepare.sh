#!/usr/bin/env bash
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true && $(uname -sm) == "Linux x86_64" ]]
base=$(cd "$(dirname "$0")/.." && pwd)
cd "$XTOOL_WORK"
case "$KOTLIN_VERSION" in
  2.4.10) linux=c9e356e8518144f275f1514cfe38b07db949f93e47e054832b8974fff1fd33e0; mac=55ded039bb56a69aec9df354a92b42df9e916104e3c53d8d9852d9cc6617ed9d ;;
  2.4.20) linux=32d33c15c4da668a8d47a0ce2aea95be2c2cf8f5d1d65f6f4ed3697e4686dc7f; mac=b70d4fd2855fdb054fc9604beaa7de83c18d786454ae948de72a226e81f07dc8 ;;
  2.4.21) linux=4935d8c8da90a2d2a8ff51da7d2c264c0d6026e1d35a8f169e218d9209965678; mac=bf4edb526d91e17d0862102f69250525d788e79011f86c2c64362749adf260ae ;;
  *) exit 2 ;;
esac
sdk_version=$(python3 "$base/scripts/sdk.py" "$SDKROOT" "$XTOOL_KONAN_TARGET")
for dir in "$LLVM_HOME" "$SDKROOT" "$APPLE_TOOLCHAIN"; do
  [[ -d "$dir" && "$dir" =~ ^/[a-zA-Z0-9_./+-]+$ ]]
done
for tool in ld libtool strip dsymutil; do test -x "$APPLE_TOOLCHAIN/bin/$tool"; done
test -f "$("$LLVM_HOME/bin/clang" -print-resource-dir)/include/stddef.h"
target=$XTOOL_KONAN_TARGET
for host in linux-x86_64 macos-aarch64; do
  name=kotlin-native-prebuilt-$KOTLIN_VERSION-$host
  curl -fsSL --retry 3 "https://github.com/JetBrains/kotlin/releases/download/v$KOTLIN_VERSION/$name.tar.gz" -o "$name.tar.gz"
  digest=$mac
  if [[ $host == linux-x86_64 ]]; then digest=$linux; fi
  echo "$digest  $name.tar.gz" | sha256sum -c -
  tar xf "$name.tar.gz"
done
mv "kotlin-native-prebuilt-linux-x86_64-$KOTLIN_VERSION" kn
darwin=kotlin-native-prebuilt-macos-aarch64-$KOTLIN_VERSION
for rel in "konan/targets/$target" "klib/platform/$target" "klib/common/stdlib/default/targets/$target"; do
  if [[ $rel == klib/common/* && ! -d $darwin/$rel ]]; then continue; fi
  mkdir -p "kn/$rel"
  cp -a "$darwin/$rel/." "kn/$rel/"
done
jars=()
for component in kotlin-native-utils kotlin-compiler-embeddable; do
  module="org/jetbrains/kotlin/$component/$KOTLIN_VERSION"
  artifact=$component-$KOTLIN_VERSION
  mkdir -p "maven/$module"
  for ext in pom jar; do
    curl -fsSL --retry 3 "https://repo.maven.apache.org/maven2/$module/$artifact.$ext" -o "maven/$module/$artifact.$ext"
  done
  (cd "maven/$module" && grep -F "  $artifact." "$base/release-maven.sha256" | sha256sum -c -)
  jars+=("maven/$module/$artifact.jar")
done
python3 "$base/scripts/overlay.py" patched-utils.jar kn "${jars[@]}"
cat >> kn/konan/konan.properties <<PROPERTIES

# Keep JetBrains' bundled llvmHome.linux_x64 / llvmVersion.linux_x64 (LLVM 21.1 / libclang.so.21.1)
# intact so prebuilt libclangstubs.so loads cleanly during cinterop.
targetSysRoot.$target=$SDKROOT
targetToolchain.linux_x64-$target=$APPLE_TOOLCHAIN
additionalToolsDir.linux_x64=$APPLE_TOOLCHAIN
osVersionMin.$target=${IOS_MIN:-17.0}
sdkVersion.$target=$sdk_version
PROPERTIES
