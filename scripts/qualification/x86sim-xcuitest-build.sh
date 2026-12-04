#!/usr/bin/env bash
set -euo pipefail

evidence=$1
sdk_source=/mnt/qualification/Xcode.app/Contents/Developer/Platforms
agent_path=iPhoneSimulator.platform/Developer/Library/Xcode/Agents/XCTRunner.app
darwin_sdk="$HOME/.config/swiftpm/swift-sdks/darwin.artifactbundle"
template="$darwin_sdk/Developer/Platforms/$agent_path"
derived="$RUNNER_TEMP/xcuitest-development/derived"
input="$RUNNER_TEMP/xctest-input"
mkdir -p "$evidence"
test -d "$sdk_source/$agent_path"
test -d "$darwin_sdk"
if [[ -d "$template" ]]; then
  echo 'xctrunner=retained-by-sdk-setup' > "$evidence/xcuitest-template-provenance.txt"
else
  mkdir -p "$(dirname "$template")"
  cp -a "$sdk_source/$agent_path" "$template"
  echo 'xctrunner=copied-from-authorized-xcode-sdk' > "$evidence/xcuitest-template-provenance.txt"
fi

/usr/bin/time -p x86sim dev setup swiftbuild 2>&1 | tee "$evidence/xcuitest-swiftbuild-setup.log"
export X86SIM_XCODEBUILD_NOTES="$evidence/xcuitest-xcodebuild-notes.txt"
git ls-files -z fixtures/swiftui | xargs -0 sha256sum > "$evidence/xcuitest-source.sha256"
build_args=(-verbose -project "$PWD/fixtures/swiftui/Qualification.xcodeproj"
  -scheme Qualification -sdk iphonesimulator -destination 'generic/platform=iOS Simulator' \
  -derivedDataPath "$derived" ARCHS=arm64 build-for-testing)
build_exit=0
/usr/bin/time -p x86sim tool xcodebuild "${build_args[@]}" \
  2>&1 | tee "$evidence/xcuitest-build-for-testing.log" || build_exit=$?
printf 'initial_build_exit=%s\n' "$build_exit" > "$evidence/xcuitest-build-exit.txt"
if (( build_exit != 0 )) && grep -Fxq CreateBuildOperation "$evidence/xcuitest-build-for-testing.log"; then
  sweetpad_root="$HOME/.local/share/omarchy-apple-dev/swiftbuild/sweetpad-0.1.29"
  sweetpad=$(find "$sweetpad_root" \( -type f -o -type l \) -name sweetpad -print -quit)
  if [[ -n "$sweetpad" && -x "$sweetpad" ]]; then
    raw="$RUNNER_TEMP/xcuitest-development"
    mkdir -p "$raw"
    sha256sum "$sweetpad" > "$evidence/xcuitest-sweetpad-checksum.txt"
    mv "$sweetpad" "$sweetpad.qualification-original"
    trap 'mv -f "$sweetpad.qualification-original" "$sweetpad"' EXIT
    cat > "$sweetpad" <<'SWEETPAD_DIAGNOSTICS'
#!/usr/bin/env bash
set -o pipefail
"$0.qualification-original" "$@" 2>&1 | tee -a "$QUALIFICATION_SWEETPAD_CAPTURE"
SWEETPAD_DIAGNOSTICS
    chmod 755 "$sweetpad"
    build_exit=0
    QUALIFICATION_SWEETPAD_CAPTURE="$raw/sweetpad.ndjson" \
      XCODEBUILD_SWBUILD_EVENTS="$raw/swbuild.ndjson" \
      timeout 480 x86sim tool xcodebuild "${build_args[@]}" \
      2>&1 | tee "$evidence/xcuitest-diagnostic-retry.log" || build_exit=$?
    mv -f "$sweetpad.qualification-original" "$sweetpad"
    trap - EXIT
    if [[ -s "$raw/sweetpad.ndjson" ]]; then
      jq -Rc 'fromjson? | select(.event == "result" or .event == "diagnostic") |
        {event, ok, severity, message, error}' "$raw/sweetpad.ndjson" > "$evidence/xcuitest-sweetpad-results.ndjson"
    fi
    if [[ -s "$raw/swbuild.ndjson" ]]; then
      jq -Rc 'fromjson? | select((.kind // .event // "" | tostring | ascii_downcase | contains("diagnostic")))' \
        "$raw/swbuild.ndjson" > "$evidence/xcuitest-swbuild-diagnostics.ndjson"
    fi
    printf 'diagnostic_retry_exit=%s\n' "$build_exit" >> "$evidence/xcuitest-build-exit.txt"
  fi
fi
test "$build_exit" -eq 0 || exit "$build_exit"

products="$derived/Build/Products"
plan=$(find "$products" -maxdepth 1 -name '*.xctestrun' -type f -print -quit)
test -s "$plan"
app=$(find "$products" -type d -name Qualification.app -print -quit)
runner=$(find "$products" -type d -name QualificationUITests-Runner.app -print -quit)
test -d "$app"
test -d "$runner/PlugIns/QualificationUITests.xctest"
sha256sum "$plan" "$app/Qualification" "$runner/PlugIns/QualificationUITests.xctest/QualificationUITests" \
  > "$evidence/xcuitest-products.sha256"
for binary in "$app/Qualification" "$runner/PlugIns/QualificationUITests.xctest/QualificationUITests"; do
  llvm-readobj-18 --file-headers --macho-version-min "$binary" | tee -a "$evidence/xcuitest-product-macho.txt" |
    grep -Ei 'Arch: aarch64|Platform: (iossimulator|7)([[:space:]]|$)'
done
test "$(grep -c '^Arch: aarch64$' "$evidence/xcuitest-product-macho.txt")" -eq 2
test "$(grep -Eic 'Platform: (iossimulator|7)([[:space:]]|$)' "$evidence/xcuitest-product-macho.txt")" -eq 2

mkdir -m 700 "$input"
mv "$products" "$input/Products"
ln -s "$sdk_source" "$input/Platforms"
git rev-parse HEAD > "$input/fixture-revision.txt"
cp "$evidence/xcuitest-source.sha256" "$input/xcuitest-source.sha256"
printf 'compilation_host=ubuntu-24.04-x86-64\ncompiler=x86sim-swift-build\n' > "$evidence/xcuitest-compilation.txt"
