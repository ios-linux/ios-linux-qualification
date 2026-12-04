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
/usr/bin/time -p x86sim tool xcodebuild -project "$PWD/fixtures/swiftui/Qualification.xcodeproj" \
  -scheme Qualification -sdk iphonesimulator -destination 'generic/platform=iOS Simulator' \
  -derivedDataPath "$derived" ARCHS=arm64 build-for-testing 2>&1 | tee "$evidence/xcuitest-build-for-testing.log"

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
