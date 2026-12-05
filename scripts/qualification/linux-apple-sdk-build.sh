#!/usr/bin/env bash
set -euo pipefail

work=/mnt/qualification
trap 'sudo -n rm -rf --one-file-system -- "$work"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
evidence="$RUNNER_TEMP/apple-build-evidence"
exec > >(tee "$evidence/build.log") 2>&1
export HOME="$work/home"
export XDG_CONFIG_HOME="$HOME/.config"
export TMPDIR="$work/tmp"
export XDG_DATA_HOME="$HOME/.local/share"
export XDG_CACHE_HOME="$HOME/.cache"
export JAVA_HOME="$JAVA_HOME_21_X64"
export PATH="$JAVA_HOME/bin:$PATH"
mkdir -p "$HOME" "$work/tool" "$TMPDIR"
archive="$work/Xcode.xip"
printf 'commit=%s\nimage=%s\n' "$GITHUB_SHA" "${ImageVersion:-unknown}"
swift --version
java -version

row=$(awk -F '\t' -v tool="$TOOL" '$1 == tool { print }' manifests/upstreams.tsv)
IFS=$'\t' read -r name repo research release release_commit filename digest _ <<< "$row"
test "$name" = "$TOOL"
asset="$work/$filename"
curl -fsSL --retry 2 --max-time 150 "https://github.com/$repo/releases/download/$release/$filename" -o "$asset"
printf '%s  %s\n' "$digest" "$asset" | sha256sum -c
case "$TOOL" in
  xtool)
    offset=$(python3 scripts/provenance/appimage-offset.py "$asset")
    unsquashfs -offset "$offset" -d "$work/tool" "$asset"
    xtool="$work/tool/usr/bin/xtool"
    export LD_LIBRARY_PATH="$work/tool/usr/lib"
    "$xtool" --version
    /usr/bin/time -v "$xtool" sdk install "$archive"
    rm -f "$archive"
    cd fixtures/xtool-probe
    /usr/bin/time -v "$xtool" dev build --triple arm64-apple-ios-simulator
    ;;
  xcross)
    python3 -m tarfile --extract "$asset" "$work/tool" --filter data
    xcross="$work/tool/bin/xcross"
    "$xcross" --version
    /usr/bin/time -v "$xcross" setup
    /usr/bin/time -v "$xcross" sdk install "$archive"
    rm -f "$archive"
    cd fixtures/compose
    /usr/bin/time -v "$xcross" compose setup
    /usr/bin/time -v "$xcross" compose build --framework
    ;;
  *)
    exit 1
    ;;
esac
find . -type f \( -name QualificationProbe -o -name ComposeProbe \) -print0 |
  xargs -0 -r file | tee "$evidence/build-products.txt"
test -s "$evidence/build-products.txt"
grep -F Mach-O "$evidence/build-products.txt"
