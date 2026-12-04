#!/usr/bin/env bash
set -euo pipefail

evidence="$RUNNER_TEMP/compose-evidence"
mkdir -p "$evidence"
tool_dir=$(mktemp -d "$RUNNER_TEMP/gradle-tool.XXXXXX")
trap 'rm -rf "$tool_dir"' EXIT
frame_check="$tool_dir/compose-frame-check"
if [[ -z "${REFERENCE_EXPORT_DIR:-}" && -z "${REFERENCE_CINTEROP_DIR:-}" ]]; then
  xcrun swiftc scripts/qualification/ComposeFrameCheck.swift -o "$frame_check" 2>&1 | tee "$evidence/frame-check-build.log"
fi
export GRADLE_USER_HOME="$tool_dir/home"
export JAVA_HOME=$(/usr/libexec/java_home -v 17)
export PATH="$JAVA_HOME/bin:$PATH"

version=8.14.3
archive="$tool_dir/gradle.zip"
url="https://services.gradle.org/distributions/gradle-$version-bin.zip"
digest=bd71102213493060956ec229d946beee57158dbd89d0e62b91bca0fa2c5f3531
{
  printf 'gradle_archive=%s\ngradle_sha256=%s\n' "$url" "$digest"
  printf 'commit=%s\nrun=%s\nattempt=%s\nimage=%s\n' \
    "$GITHUB_SHA" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" "${ImageVersion:-unknown}"
  java -version
  xcodebuild -version
  sysctl hw.ncpu hw.memsize
  shasum -a 256 fixtures/compose/shared/build.gradle.kts fixtures/compose/settings.gradle.kts fixtures/compose/gradle.properties \
    fixtures/compose/shared/src/iosMain/kotlin/qualification/ComposeReference.kt
} 2>&1 | tee "$evidence/toolchain.txt"
curl --fail --silent --show-error --location --retry 2 --max-time 180 --output "$archive" "$url"
printf '%s  %s\n' "$digest" "$archive" | shasum -a 256 --check
unzip -q "$archive" -d "$tool_dir"

gradle="$tool_dir/gradle-$version/bin/gradle"
if [[ -n "${REFERENCE_CINTEROP_DIR:-}" ]]; then
  ORG_GRADLE_PROJECT_qualificationCInterop=true /usr/bin/time -lp "$gradle" \
    --project-dir fixtures/compose --no-daemon --max-workers=2 --console=plain \
    :shared:cinteropQualificationNativeIosArm64
  build_dir=fixtures/compose/shared/build
  interop=$(find "$build_dir" -name '*qualificationNative*.klib' -type f -print -quit)
  if [[ -z "$interop" ]]; then
    manifest=$(find "$build_dir" -path '*/cinterop/*qualificationNative*/default/manifest' -print -quit)
    if [[ -n "$manifest" ]]; then
      interop=$(dirname "$(dirname "$manifest")")
    fi
  fi
  if [[ ! -e "$interop" ]]; then
    find "$build_dir" \( -iname '*cinterop*' -o -name manifest \) -print
    exit 1
  fi
  file "$interop"
  mkdir -p "$REFERENCE_CINTEROP_DIR"
  cp -R "$interop" "$tool_dir/qualificationNative.klib"
  tar -czf "$REFERENCE_CINTEROP_DIR/qualificationNative.tar.gz" -C "$tool_dir" qualificationNative.klib
  (cd "$REFERENCE_CINTEROP_DIR" && shasum -a 256 qualificationNative.tar.gz > cinterop.sha256)
  exit 0
fi

if [[ "${COMPOSE_CINTEROP:-false}" == true ]]; then
  export ORG_GRADLE_PROJECT_qualificationCInterop=true
  export REFERENCE_SWIFT_CINTEROP=true
fi

{
  set -x
  /usr/bin/time -lp "$gradle" --project-dir fixtures/compose --no-daemon --max-workers=2 \
    --console=plain --info :shared:linkDebugFrameworkIosSimulatorArm64
} 2>&1 | tee "$evidence/framework-build.log"

framework_dir="$PWD/fixtures/compose/shared/build/bin/iosSimulatorArm64/debugFramework"
framework="$framework_dir/ComposeProbe.framework"
test -s "$framework/ComposeProbe"
test -s "$framework/Headers/ComposeProbe.h"
if [[ "${COMPOSE_CINTEROP:-false}" == true ]]; then
  grep -F 'qualificationCSeed' "$framework/Headers/ComposeProbe.h" | tee "$evidence/cinterop-swift-export.txt"
fi
{
  file "$framework/ComposeProbe"
  xcrun lipo -info "$framework/ComposeProbe"
  shasum -a 256 "$framework/ComposeProbe" "$framework/Headers/ComposeProbe.h"
} | tee "$evidence/framework.txt"

env REFERENCE_SWIFT_SOURCE=fixtures/compose/ComposeHost.swift \
  REFERENCE_MARKER=compose-effect-executed REFERENCE_FRAMEWORK_DIR="$framework_dir" \
  REFERENCE_FRAME_CHECK="$frame_check" \
  bash scripts/qualification/macos-reference.sh
