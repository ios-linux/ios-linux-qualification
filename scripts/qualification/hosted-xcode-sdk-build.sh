#!/usr/bin/env bash
set -euo pipefail

work=/mnt/qualification
app="$work/Xcode.app"
test -d "$app/Contents/Developer"
printf 'runner=%s image=%s\n' "$RUNNER_OS" "${ImageVersion:-unknown}"
swift --version
export JAVA_HOME="$JAVA_HOME_21_X64"
export PATH="$JAVA_HOME/bin:$PATH"

row=$(awk -F '\t' -v tool="$TOOL" '$1 == tool { print }' manifests/upstreams.tsv)
IFS=$'\t' read -r name repo _ release _ filename digest _ <<< "$row"
test "$name" = "$TOOL"
asset="$work/$filename"
mkdir -p "$work/tool"
curl -fsSL --retry 2 --max-time 150 "https://github.com/$repo/releases/download/$release/$filename" -o "$asset"
printf '%s  %s\n' "$digest" "$asset" | sha256sum --check
case "$TOOL" in
  xtool)
    offset=$(python3 scripts/provenance/appimage-offset.py "$asset")
    unsquashfs -offset "$offset" -d "$work/tool" "$asset"
    xtool="$work/tool/usr/bin/xtool"
    export LD_LIBRARY_PATH="$work/tool/usr/lib"
    "$xtool" --version
    /usr/bin/time -v "$xtool" sdk install --slim "$app"
    "$xtool" sdk status
    cd fixtures/xtool-probe
    /usr/bin/time -v "$xtool" dev build --triple arm64-apple-ios-simulator
    ;;
  xcross)
    python3 -m tarfile --extract "$asset" "$work/tool" --filter data
    xcross="$work/tool/bin/xcross"
    "$xcross" --version
    /usr/bin/time -v "$xcross" setup
    /usr/bin/time -v "$xcross" sdk install "$app"
    cd fixtures/compose
    /usr/bin/time -v "$xcross" compose setup
    /usr/bin/time -v "$xcross" compose build --framework
    ;;
esac
find . -type f \( -name QualificationProbe -o -name ComposeProbe \) -print0 |
  xargs -0 -r file | tee "$RUNNER_TEMP/build-products.txt"
grep -F Mach-O "$RUNNER_TEMP/build-products.txt"
