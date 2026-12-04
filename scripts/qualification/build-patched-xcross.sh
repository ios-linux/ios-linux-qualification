#!/usr/bin/env bash
set -euo pipefail

evidence=$1
mkdir -p "$evidence"
patches=("$GITHUB_WORKSPACE/integrations/xcross/defer-simulator-signing.patch")
if [[ "${USE_STOCK_KLIB_COMPILER:-false}" == true ]]; then
  patches+=("$GITHUB_WORKSPACE/integrations/xcross/stock-gradle-simulator-compiler.patch")
fi
if [[ "${USE_SIMULATOR_OVERLAY:-false}" == true ]]; then
  patches+=("$GITHUB_WORKSPACE/integrations/xcross/install-simulator-kotlin-overlay.patch")
  patches+=("$GITHUB_WORKSPACE/integrations/xcross/use-jetbrains-release-archives.patch")
fi
if [[ "${USE_SIMULATOR_LINKER_SIGNING:-false}" == true ]]; then
  patches+=("$GITHUB_WORKSPACE/integrations/xcross/simulator-swift-linker-signing.patch")
fi
git -C .deps/xcross rev-parse HEAD > "$evidence/xcross-source-commit.txt"
sha256sum "${patches[@]}" > "$evidence/xcross-patch-sha256.txt"
git -C .deps/xcross apply "${patches[@]}"
dart --version > "$evidence/dart.txt" 2>&1
(
  cd .deps/xcross
  dart pub get --enforce-lockfile
  cd packages/xcross
  dart run '-DXCROSS_VERSION=2.1.3' tool/build_xcross.dart
) 2>&1 | tee "$evidence/xcross-source-build.log"
executable=$(find "$PWD/.deps/xcross/packages/xcross/build/cli" -type f -path '*/bundle/bin/xcross' -print -quit)
test -x "$executable"
echo "XCROSS_SOURCE_BINARY=$executable" >> "$GITHUB_ENV"
