#!/usr/bin/env bash
set -euo pipefail

# GitHub Actions entry point. The workflow installs tools and builds pinned xcross
# with the existing Linux simulator patches after configuring the graphics host.
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_OS:-}" == Linux ]]
[[ "${RUNNER_ARCH:-}" == X64 ]]
root=${GITHUB_WORKSPACE:?}
cd "$root"
graphics=${COMPOSE_GRAPHICS_TEST:-true}
cinterop=${COMPOSE_CINTEROP:-false}

if [[ "${1:-}" == --configure-xcross ]]; then
  # The existing xcross patches supply simulator linking and signing. Add
  # the graphics define, ObjC archive loading and the Apple export's iOS floor.
  checkout="$root/.deps/xcross"
  [[ "$(git -C "$checkout" rev-parse HEAD)" == d618293e1ac349a82a0002ad67f31392f2980817 ]]
  python3 - "$checkout/packages/xcross/lib/src/shared/compose" "$graphics" <<'PYTHON'
from pathlib import Path
import sys

directory = Path(sys.argv[1])
constants = directory / "compose_ios_constants.dart"
runner = directory / "build/swift_runner_builder.dart"
graphics = sys.argv[2] == "true"
for path, old, new in (
    (constants, "const composeMinimumIosVersion = '15.0';",
     "const composeMinimumIosVersion = '17.0';"),
    (runner, "      '-parse-as-library',\n",
     "      '-parse-as-library',\n"
     + ("      '-D',\n      'QUALIFICATION_GRAPHICS_RUNTIME',\n" if graphics else "")
     + "      '-Xlinker',\n"
     "      '-ObjC',\n"),
):
    text = path.read_text()
    if text.count(old) != 1:
        raise SystemExit(f"Unexpected pinned xcross source in {path.name}")
    path.write_text(text.replace(old, new))
PYTHON
  exit 0
fi

output=$(realpath -m "${1:?specify fixture output directory}")
xcross=${XCROSS_SOURCE_BINARY:?build the patched xcross first}
test -x "$xcross"
umask 077
work=$(mktemp -d "$RUNNER_TEMP/compose-graphics-build.XXXXXX")
trap 'rm -rf -- "$work"' EXIT
start=$SECONDS

# Capture private-input command output in ephemeral storage. Publish only
# timing and synthetic fixture evidence.
run_private() {
  local stage=$1
  shift
  local started=$SECONDS status=0
  "$@" > "$work/$stage.log" 2>&1 || status=$?
  printf '%s_seconds=%d\n' "$stage" "$((SECONDS - started))"
  if (( status != 0 )); then
    printf '::error::%s failed (exit %d).\n' "$stage" "$status" >&2
    if [[ -s "$work/$stage.log" ]]; then
      echo "--- sanitized tail of $stage.log (last 60 lines) ---" >&2
      tail -n 60 "$work/$stage.log" \
        | sed -E "s|$work|<work>|g; s|${RUNNER_TEMP:-/tmp}|<runner_temp>|g; s|Xcode\.app[^[:space:]]*|<sdk>|g" >&2 || true
    fi
    return "$status"
  fi
}

mkdir -m 700 "$work/input" "$work/Xcode.app" "$work/home" "$work/tmp"
(
  export PACKAGE_REGISTRY_REF=${QUALIFICATION_COMPONENT_REGISTRY_REF:?configure the digest-pinned component store}
  export PACKAGE_AGE_IDENTITY=${QUALIFICATION_COMPONENT_AGE_IDENTITY:?configure the component store age identity}
  unset QUALIFICATION_COMPONENT_REGISTRY_REF QUALIFICATION_COMPONENT_AGE_IDENTITY
  run_private store_receive bash scripts/setup/receive-xcode-registry.sh "$work/input"
)
unset QUALIFICATION_COMPONENT_REGISTRY_REF QUALIFICATION_COMPONENT_AGE_IDENTITY GH_TOKEN

(
  cd "$work/input"
  unzip -q artifact.zip xcode-sdk-input.tar.zst sdk.sha256 manifest.json
  sha256sum --check --status sdk.sha256
  sdk_hash=$(sha256sum xcode-sdk-input.tar.zst | cut -d ' ' -f 1)
  jq -e --arg hash "$sdk_hash" '
    .xcode_version == "27.2" and .xcode_build == "27B52" and
    .host_arch == "arm64" and .sdk_sha256 == $hash
  ' manifest.json > /dev/null
  run_private sdk_extract tar --warning=no-unknown-keyword --no-same-owner \
    --zstd -xf xcode-sdk-input.tar.zst -C "$work/Xcode.app"
)
rm -rf -- "$work/input"

cp -R fixtures/compose "$work/project"
project="$work/project"
mkdir -p "$project/iosApp/QualificationHost" "$project/shared/src/iosSimulatorArm64Main/kotlin/qualification"
cp "$project/ComposeHost.swift" "$project/iosApp/QualificationHost/"
if [[ "$graphics" == true ]]; then
  cp "$project/GraphicsDashboard.swift" "$project/iosApp/QualificationHost/"
fi
cp "$project/SwiftHostInfo.plist" "$project/iosApp/Info.plist"
# Mirror hosted-xcode-sdk-build.sh's Swift host discovery for xcross 2.1.3.
mv "$project/shared/src/iosMain/kotlin/qualification/ComposeReference.kt" \
  "$project/shared/src/iosSimulatorArm64Main/kotlin/qualification/"

# Scope the installed SDK, Kotlin state, and Swift module caches to the job's
# temporary working directory. Nothing here enters a GitHub Actions cache.
export HOME="$work/home" TMPDIR="$work/tmp"
export XDG_CACHE_HOME="$HOME/.cache" XDG_CONFIG_HOME="$HOME/.config" XDG_DATA_HOME="$HOME/.local/share"
export GRADLE_USER_HOME="$HOME/.gradle" GRADLE_OPTS='-Dorg.gradle.daemon=false'
export PATH="${JAVA_HOME:?configure Java in the workflow}/bin:$PATH"
export ORG_GRADLE_PROJECT_qualificationComposeSheet="$graphics" XCROSS_SIMULATOR_LINKER_SIGNING=1
(
  cd "$project"
  run_private sdk_install timeout 180 "$xcross" sdk install "$work/Xcode.app"
  run_private compose_setup timeout 480 "$xcross" compose setup
  if [[ "$cinterop" == true ]]; then
    # This helper restores its temporary xcrun and Konan overrides before Gradle runs.
    run_private cinterop bash "$root/scripts/qualification/xcross-simulator-cinterop.sh" \
      "$work/Xcode.app" "$work/qualificationNative"
    export ORG_GRADLE_PROJECT_qualificationCInteropKlib="$work/qualificationNative.klib"
    export ORG_GRADLE_PROJECT_qualificationCInteropSourceSet=iosSimulatorArm64Main
    export QUALIFICATION_CINTEROP_RUNTIME=1
  fi
  run_private compose_build timeout 1800 "$xcross" compose build \
    --configuration debug --app-name ComposeQualification \
    --bundle-id org.ioslinuxqualification.compose \
    --target-platform simulator
)

framework="$project/shared/build/bin/iosSimulatorArm64/debugFramework/ComposeProbe.framework"
test -s "$framework/ComposeProbe"
if [[ "$graphics" == true ]]; then
  grep -Fq makeGraphicsController "$framework/Headers/ComposeProbe.h"
fi
if [[ "$cinterop" == true ]]; then
  grep -Fq qualificationCSeed "$framework/Headers/ComposeProbe.h"
fi
llvm-ar t "$framework/ComposeProbe" > "$work/framework-members.txt"
test -s "$work/framework-members.txt"
runner="$project/build/xcross-ios-simulator/swift-runner/Runner"
test -x "$runner"
llvm-readobj --file-headers --macho-version-min "$runner" > "$work/macho.txt"
grep -Eq '^Format: Mach-O arm64[[:space:]]*$' "$work/macho.txt"
grep -Eiq '^[[:space:]]*Platform:[[:space:]]*(iossimulator|ios simulator|7)[[:space:]]*$' "$work/macho.txt"
grep -Eq '^[[:space:]]*Version:[[:space:]]*17\.0(\.0)?[[:space:]]*$' "$work/macho.txt"
llvm-objdump --macho --private-headers "$runner" > "$work/load-commands.txt"
grep -Fq LC_CODE_SIGNATURE "$work/load-commands.txt"
if grep -Fq 'ComposeProbe.framework/ComposeProbe' "$work/load-commands.txt"; then
  printf '::error::ComposeProbe must be linked statically.\n' >&2
  exit 1
fi
if [[ "$graphics" == true ]]; then
  strings "$runner" > "$work/app-strings.txt"
  grep -Fxq graphics-display-link.csv "$work/app-strings.txt"
fi

# Keep the original exporter contract. The tarball name reflects the fixture,
# and its two members use the paths consumed by the qualification harnesses.
payload="$work/export"
mkdir -p "$payload/Qualification.app"
install -m 755 "$runner" "$payload/Qualification.app/Qualification"
python3 - fixtures/swiftui/Info.plist "$payload/Qualification.app/Info.plist" "$graphics" <<'PYTHON'
import plistlib
import sys

with open(sys.argv[1], "rb") as source:
    plist = plistlib.load(source)
plist["CFBundleIdentifier"] = "org.ioslinuxqualification.compose"
plist["CADisableMinimumFrameDurationOnPhone"] = True
if sys.argv[3] == "true":
    plist["UISupportedInterfaceOrientations"] = [
        "UIInterfaceOrientationPortrait",
        "UIInterfaceOrientationLandscapeRight",
        "UIInterfaceOrientationLandscapeLeft",
    ]
with open(sys.argv[2], "wb") as destination:
    plistlib.dump(plist, destination)
PYTHON

mkdir -p "$output"
tar -cf "$output/ComposeQualification.tar" -C "$payload" \
  Qualification.app/Info.plist Qualification.app/Qualification
(cd "$output" && sha256sum ComposeQualification.tar > app.sha256)
{
  printf 'build_platform=ubuntu\ncommit=%s\nrun_id=%s\nattempt=%s\nimage=%s\n' \
    "$GITHUB_SHA" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" "${ImageVersion:-unknown}"
  printf 'xcode_sdk=27.2-27B52-arm64\nxcross_source=d618293e1ac349a82a0002ad67f31392f2980817\n'
  printf 'qualificationComposeSheet=%s\ncompose_cinterop=%s\nfixture_build_seconds=%d\n' \
    "$graphics" "$cinterop" "$((SECONDS - start))"
  if [[ "$graphics" == true ]]; then
    printf 'swift_define=QUALIFICATION_GRAPHICS_RUNTIME\n'
  fi
  swift --version
  git ls-files -z fixtures/compose | xargs -0 sha256sum
  (
    cd "$payload"
    sha256sum Qualification.app/Info.plist Qualification.app/Qualification
  )
  cat "$work/macho.txt"
} > "$output/graphics-build-provenance.txt"
