#!/usr/bin/env bash
set -euo pipefail

work=/mnt/qualification
app="$work/Xcode.app"
if [[ ! -d "$app/Contents/Developer" ]]; then
  printf 'The staged Xcode Developer directory is missing from %s.\n' "$app" >&2
  exit 1
fi
state=$(mktemp -d "$work/sdk-install.XXXXXX")
trap 'rm -rf -- "$state"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
export XDG_CONFIG_HOME="$state/config" XDG_CACHE_HOME="$state/cache" XDG_DATA_HOME="$state/data" TMPDIR="$state/tmp"
mkdir -p "$XDG_CONFIG_HOME" "$XDG_CACHE_HOME" "$XDG_DATA_HOME" "$TMPDIR"
printf 'runner=%s arch=%s image=%s\n' "$RUNNER_OS" "$RUNNER_ARCH" "${ImageVersion:-unknown}"
swift --version

asset_column=6
if [[ "$RUNNER_ARCH" == ARM64 ]]; then
  asset_column=8
fi
row=$(awk -F '\t' -v OFS='\t' -v tool="$TOOL" -v asset="$asset_column" \
  '$1 == tool { print $1, $2, $4, $asset, $(asset + 1) }' manifests/upstreams.tsv)
IFS=$'\t' read -r name repo release filename digest <<< "$row"
test "$name" = "$TOOL"
test -n "$filename"
test -n "$digest"
asset="$work/$filename"
mkdir -p "$work/tool"
if [[ "$TOOL" != xcross || -z "${XCROSS_SOURCE_BINARY:-}" ]]; then
  curl -fsSL --retry 2 --max-time 150 "https://github.com/$repo/releases/download/$release/$filename" -o "$asset"
  printf '%s  %s\n' "$digest" "$asset" | sha256sum --check
fi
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
    export JAVA_HOME="$JAVA_HOME_21_X64"
    export PATH="$JAVA_HOME/bin:$PATH"
    xcross=${XCROSS_SOURCE_BINARY:-}
    if [[ -z "$xcross" ]]; then
      python3 -m tarfile --extract "$asset" "$work/tool" --filter data
      xcross="$work/tool/bin/xcross"
    fi
    "$xcross" --version
    /usr/bin/time -v timeout 180 "$xcross" sdk install "$app"
    if [[ "${COMPOSE_RESOURCE_TEST:-false}" == true ]]; then
      bash scripts/qualification/prepare-compose-resources.sh
      export ORG_GRADLE_PROJECT_qualificationResources=true
    fi
    if [[ "${COMPOSE_SHEET_TEST:-false}" == true ]]; then
      [[ "$XCROSS_TARGET" == simulator && "${XCROSS_SWIFT_HOST:-false}" == true ]]
      export ORG_GRADLE_PROJECT_qualificationComposeSheet=true QUALIFICATION_COMPOSE_SHEET_RUNTIME=1
    fi
    cd fixtures/compose
    if [[ "${XCROSS_SWIFT_HOST:-false}" == true ]]; then
      [[ "$XCROSS_PRODUCT" == app ]]
      case "$XCROSS_TARGET" in
        iphone) host_sources=iosArm64Main ;;
        simulator) host_sources=iosSimulatorArm64Main ;;
        *) exit 2 ;;
      esac
      mkdir -p iosApp/QualificationHost "shared/src/$host_sources/kotlin/qualification"
      host=ComposeHost.swift
      if [[ "${COMPOSE_RESOURCE_TEST:-false}" == true ]]; then
        host=ComposeResourceHost.swift
      fi
      cp "$host" iosApp/QualificationHost/
      cp SwiftHostInfo.plist iosApp/Info.plist
      # v2.1.3 prefers Kotlin sources discovered under iosMain when both hosts are present.
      mv shared/src/iosMain/kotlin/qualification/ComposeReference.kt \
        "shared/src/$host_sources/kotlin/qualification/"
      printf 'xcross_host=SwiftUI from %s\n' "$host"
    fi
    if [[ "${XCROSS_CINTEROP:-false}" == true && "${XCROSS_LOCAL_IPHONE_CINTEROP:-false}" != true ]]; then
      test "$XCROSS_PRODUCT" = framework
      if [[ -n "${XCROSS_CINTEROP_KLIB:-}" ]]; then
        export ORG_GRADLE_PROJECT_qualificationCInteropKlib="$XCROSS_CINTEROP_KLIB"
      else
        export ORG_GRADLE_PROJECT_qualificationCInterop=true
      fi
    fi
    /usr/bin/time -v timeout 480 "$xcross" compose setup --verbose
    if [[ "${XCROSS_LOCAL_IPHONE_CINTEROP:-false}" == true ]]; then
      [[ "$XCROSS_TARGET" == iphone && "$XCROSS_PRODUCT" == framework ]]
      binding="$work/qualificationNative"
      bash "$GITHUB_WORKSPACE/scripts/qualification/xcross-simulator-cinterop.sh" "$app" "$binding" c ios_arm64
      export XCROSS_CINTEROP=true XCROSS_CINTEROP_KLIB="$binding.klib"
      export ORG_GRADLE_PROJECT_qualificationCInteropKlib="$XCROSS_CINTEROP_KLIB"
      export ORG_GRADLE_PROJECT_qualificationCInteropSourceSet=iosArm64Main
    fi
    if [[ "${XCROSS_LOCAL_SIMULATOR_CINTEROP:-false}" == true ]]; then
      [[ "$XCROSS_TARGET" == simulator ]]
      binding="$RUNNER_TEMP/qualificationNative"
      language="${XCROSS_LOCAL_SIMULATOR_INTEROP_LANGUAGE:-c}"
      bash "$GITHUB_WORKSPACE/scripts/qualification/xcross-simulator-cinterop.sh" "$app" "$binding" "$language"
      export XCROSS_CINTEROP=true XCROSS_CINTEROP_KLIB="$binding.klib"
      export ORG_GRADLE_PROJECT_qualificationCInteropKlib="$XCROSS_CINTEROP_KLIB"
      export ORG_GRADLE_PROJECT_qualificationCInteropSourceSet=iosSimulatorArm64Main
      if [[ "$language" == objc ]]; then
        export ORG_GRADLE_PROJECT_qualificationObjcInterop=true
      elif [[ "$language" == xxhash ]]; then
        export ORG_GRADLE_PROJECT_qualificationThirdPartyInterop=true
      fi
    fi
    if [[ "$XCROSS_PRODUCT" == app ]]; then
      if [[ "${XCROSS_LOCAL_SIMULATOR_CINTEROP:-false}" == true ]]; then
        if [[ "$language" == objc ]]; then
          export QUALIFICATION_OBJC_INTEROP_RUNTIME=1
        elif [[ "$language" == xxhash ]]; then
          export QUALIFICATION_XXHASH_RUNTIME=1
        else
          export QUALIFICATION_CINTEROP_RUNTIME=1
        fi
      fi
      if [[ "$XCROSS_TARGET" == simulator ]]; then
        [[ "${XCROSS_SWIFT_HOST:-false}" == true && "${XCROSS_SIMULATOR_LINKER_SIGNING:-0}" == 1 ]]
      fi
      product_args=(--app-name ComposeQualification --bundle-id org.ioslinuxqualification.compose)
    else
      product_args=(--framework)
    fi
    build_log="$RUNNER_TEMP/xcross-compose-attempt.log"
    for attempt in 1 2; do
      printf 'xcross_build_attempt=%s\n' "$attempt"
      status=0
      /usr/bin/time -v timeout 1200 "$xcross" compose build "${product_args[@]}" \
        --target-platform "$XCROSS_TARGET" --verbose 2>&1 | tee "$build_log" || status=$?
      if (( status == 0 )); then
        break
      fi
      if (( attempt == 2 )) || ! grep -Fq 'Received status code 429 from server' "$build_log"; then
        exit "$status"
      fi
      printf '%s\n' 'Gradle was rate limited during dependency resolution. Retrying in 60 seconds.'
      sleep 60
    done
    ;;
esac
if [[ "$TOOL" == xtool ]]; then
  product=xtool/QualificationProbe.app/QualificationProbe
  test -s "$product"
  file "$product"
  llvm-readobj-18 --file-headers --macho-version-min "$product" |
    tee "$RUNNER_TEMP/build-products.txt"
elif [[ "$XCROSS_PRODUCT" == app ]]; then
  product=$(find build -type d -name 'ComposeQualification.app' -print -quit)
  test -n "$product"
  executable=$(python3 - "$product/Info.plist" <<'PYTHON'
import plistlib
import sys
with open(sys.argv[1], "rb") as stream:
    info = plistlib.load(stream)
assert info["CFBundleIdentifier"] == "org.ioslinuxqualification.compose", info
print(info["CFBundleExecutable"])
PYTHON
  )
  test -s "$product/$executable"
  if [[ "${COMPOSE_RESOURCE_TEST:-false}" == true ]]; then
    resources="$product/compose-resources/composeResources/qualification.resources"
    test -s "$resources/drawable/qualification_badge.xml"
    test -s "$resources/font/qualification_marker.ttf"
    test -s "$resources/files/qualification.txt"
    find "$resources" -type f -exec shasum -a 256 {} + | tee "$RUNNER_TEMP/compose-resource-hashes.txt"
  fi
  file "$product/$executable"
  llvm-readobj-18 --file-headers --macho-version-min "$product/$executable" |
    tee "$RUNNER_TEMP/build-products.txt"
  if [[ "$XCROSS_TARGET" == simulator ]]; then
    load_commands="$RUNNER_TEMP/xcross-simulator-load-commands.txt"
    llvm-objdump-18 --macho --private-headers "$product/$executable" > "$load_commands"
    grep -F LC_CODE_SIGNATURE "$load_commands"
    if grep -Fq '@rpath/ComposeProbe.framework/ComposeProbe' "$load_commands"; then
      echo 'The original Compose fixture must link ComposeProbe statically.' >&2
      exit 1
    fi
  fi
else
  framework=$(find . -type f -path '*/ComposeProbe.framework/ComposeProbe' -print -quit)
  test -n "$framework"
  file "$framework"
  llvm-readobj-18 --file-headers --macho-version-min "$framework" |
    tee "$RUNNER_TEMP/build-products.txt" >/dev/null
  awk '/Platform:/ && !seen[$0]++' "$RUNNER_TEMP/build-products.txt"
  if [[ "${XCROSS_CINTEROP:-false}" == true ]]; then
    header="$(dirname "$framework")/Headers/ComposeProbe.h"
    grep -F qualificationCSeed "$header"
    interop=${XCROSS_CINTEROP_KLIB:-}
    if [[ -z "$interop" ]]; then
      interop=$(find shared/build -name '*qualificationNative*.klib' -print -quit)
    fi
    test -n "$interop"
    file "$interop"
  fi
fi
platform='iossimulator|7'
if [[ "$TOOL" == xcross && "$XCROSS_TARGET" == iphone ]]; then
  platform='ios|2'
fi
grep -Ei "Platform: ($platform)([[:space:]]|$)" "$RUNNER_TEMP/build-products.txt" >/dev/null
