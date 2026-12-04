#!/usr/bin/env bash
set -euo pipefail

evidence=$1
work="$RUNNER_TEMP/x86sim-kmp"
fixture="$work/compose"
project="$fixture/iosApp"
mkdir -p "$evidence" "$work"
cp -R fixtures/compose "$fixture"
mkdir -p "$project/Sources/Qualification"
cp "$fixture/ComposeHost.swift" "$project/Sources/Qualification/"
python3 - "$fixture/SwiftHostInfo.plist" "$project/Info.plist" <<'PY'
import plistlib
from pathlib import Path
import sys

source, destination = map(Path, sys.argv[1:])
info = plistlib.loads(source.read_bytes())
info["CADisableMinimumFrameDurationOnPhone"] = True
destination.write_bytes(plistlib.dumps(info))
PY
cat > "$project/xtool.yml" <<'EOF'
version: 1
bundleID: org.ioslinuxqualification.compose
infoPath: Info.plist
EOF
cat > "$project/xtool.env" <<'EOF'
KMP_GRADLE_ROOT=..
KMP_MODULE=:shared
KMP_FRAMEWORK=ComposeProbe
EOF
cat > "$project/Package.swift" <<'EOF'
// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "Qualification",
    platforms: [.iOS(.v17)],
    products: [.library(name: "Qualification", targets: ["Qualification"])],
    targets: [
        .binaryTarget(name: "ComposeProbe", path: "Frameworks/ComposeProbe.xcframework"),
        .target(name: "Qualification", dependencies: ["ComposeProbe"]),
    ]
)
EOF

gradle_version=8.14.3
gradle_archive="$work/gradle.zip"
gradle_digest=bd71102213493060956ec229d946beee57158dbd89d0e62b91bca0fa2c5f3531
curl --fail --silent --show-error --location --retry 3 --max-time 180 \
  "https://services.gradle.org/distributions/gradle-$gradle_version-bin.zip" -o "$gradle_archive"
printf '%s  %s\n' "$gradle_digest" "$gradle_archive" | sha256sum -c | tee "$evidence/gradle-integrity.txt"
unzip -q "$gradle_archive" -d "$work"
rm "$gradle_archive"
export X86SIM_KMP_GRADLE="$work/gradle-$gradle_version/bin/gradle"
export KMP_X64_SUMS="$PWD/manifests/x86sim-kmp-kotlin-2.2.21-linux-x64.sha256"
cp "$KMP_X64_SUMS" "$evidence/kotlin-native-dependencies.sha256"
export JAVA_HOME="$JAVA_HOME_21_X64"
export PATH="$JAVA_HOME/bin:$PATH"
cat > "$fixture/gradlew" <<'EOF'
#!/usr/bin/env bash
exec "$X86SIM_KMP_GRADLE" --no-daemon --max-workers=2 "$@"
EOF
chmod +x "$fixture/gradlew"
{
  printf 'source_revision=%s\ngradle_version=%s\n' "$GITHUB_SHA" "$gradle_version"
  java -version
  sha256sum "$project/Sources/Qualification/ComposeHost.swift" "$fixture/shared/build.gradle.kts"
  find "$fixture/shared/src" -name '*.kt' -type f -print0 | sort -z | xargs -0 sha256sum
} > "$evidence/build-inputs.txt" 2>&1

/usr/bin/time -p x86sim dev build "$project" --platform ios \
  > "$evidence/app-path.txt" 2> >(tee "$evidence/build.log" >&2)
app=$(<"$evidence/app-path.txt")
framework="$project/Frameworks/ComposeProbe.xcframework"
test -d "$app"
test -s "$framework/Info.plist"
cp "$framework/Info.plist" "$evidence/framework-info.plist"
executable=$(python3 -c 'import plistlib,sys; print(plistlib.load(open(sys.argv[1],"rb"))["CFBundleExecutable"])' \
  "$app/Info.plist")
test -s "$app/$executable"
test -s "$app/Frameworks/ComposeProbe.framework/ComposeProbe"
for binary in "$app/$executable" "$app/Frameworks/ComposeProbe.framework/ComposeProbe"; do
  llvm-readobj-18 --file-headers --macho-version-min "$binary" |
    tee "$evidence/${binary##*/}-macho.txt"
  grep -Ei 'Platform: (iossimulator|7)([[:space:]]|$)' "$evidence/${binary##*/}-macho.txt"
done
