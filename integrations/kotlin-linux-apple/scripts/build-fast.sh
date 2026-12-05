#!/usr/bin/env bash
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true ]]
base=$(cd "$(dirname "$0")/.." && pwd)
case "$KOTLIN_VERSION" in
  2.4.10) commit=5687445832cd835b4509b9fbc264cdf1a8201093 ;;
  2.4.20) commit=890ac1d94fdb80eb85f0eeb5be5e4352df987b2f ;;
  2.4.21) commit=9180ce6a7a7d3627f88b424717583f28ddca052d ;;
  *) exit 2 ;;
esac
sources="$XTOOL_WORK/src/native/utils/src/org/jetbrains/kotlin/konan/target"
mkdir -p "$sources"
raw="https://raw.githubusercontent.com/JetBrains/kotlin/$commit/native/utils/src/org/jetbrains/kotlin/konan/target"
curl -fsSL --retry 3 "$raw/Apple.kt" -o "$sources/Apple.kt"
curl -fsSL --retry 3 "$raw/HostManager.kt" -o "$sources/HostManager.kt"
cat <<EOF | sha256sum --check -
79c1fd6f37c9b83cb9dd643a1a30d262532cfebfd143e474f9d47cd62797ed62  $sources/Apple.kt
acc6c767c189f8989ccf24d5623239e051bc670d01772a048958a42fd96192f2  $sources/HostManager.kt
EOF
(cd "$XTOOL_WORK/src" && patch --batch --fuzz=0 -p1 < "$base/kotlin-$KOTLIN_VERSION.patch")
gradle --no-daemon -p "$base/patch-compiler" compilePatch
