#!/usr/bin/env bash
set -euo pipefail

app="$X86SIM_CI_DIR/appimage/AppRun"
evidence=$1
mkdir -p "$evidence"
export XCODE_SCHEME=Qualification

/usr/bin/time -p "$app" dev setup swiftbuild 2>&1 | tee "$evidence/toolchain.log"
primary=0
build_log="$evidence/swift-build.log"
/usr/bin/time -p "$app" dev build "$PWD/fixtures/swiftui" 2>&1 | tee "$build_log" || primary=$?
printf 'swift_build_exit=%s\n' "$primary" | tee "$evidence/engine.txt"
if [[ "$primary" != 0 ]]; then
  build_log="$evidence/xcbuild.log"
  XCODEBUILD_ENGINE=xcbuild /usr/bin/time -p "$app" dev build "$PWD/fixtures/swiftui" 2>&1 | tee "$build_log"
fi
product=$(awk '/^\/.*\.app$/ { app=$0 } END { print app }' "$build_log")
test -d "$product"
ls -la "$product" | tee "$evidence/bundle-contents.txt"
test -s "$product/Qualification"
llvm-readobj-18 --file-headers --macho-version-min "$product/Qualification" | tee "$evidence/macho.txt"
grep -Ei 'Platform: (iossimulator|7)([[:space:]]|$)' "$evidence/macho.txt"
printf '%s\n' "$product" > "$evidence/app-path.txt"
