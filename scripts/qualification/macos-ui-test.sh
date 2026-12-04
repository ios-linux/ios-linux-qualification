#!/usr/bin/env bash
set -euo pipefail

evidence="$RUNNER_TEMP/xcuitest-evidence"
work=$(mktemp -d "$RUNNER_TEMP/xcuitest.XXXXXX")
mkdir -p "$evidence"
device=''
cleanup() {
  if [[ -n "$device" ]]; then
    xcrun simctl shutdown "$device" || true
    xcrun simctl delete "$device" || true
  fi
  rm -rf "$work"
}
trap cleanup EXIT

{
  printf 'commit=%s\nrun=%s\nattempt=%s\nimage=%s\n' \
    "$GITHUB_SHA" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" "${ImageVersion:-unknown}"
  xcodebuild -version
  xcrun simctl list runtimes
} | tee "$evidence/provenance.txt"

# Use the installed runtime matching the runner's default Xcode.
sdk=$(xcrun --sdk iphonesimulator --show-sdk-version)
runtime="com.apple.CoreSimulator.SimRuntime.iOS-${sdk//./-}"
device=$(xcrun simctl create QualificationUITest com.apple.CoreSimulator.SimDeviceType.iPhone-16 "$runtime")
xcrun simctl boot "$device"
xcrun simctl bootstatus "$device" -b

target=QualificationUITests/QualificationUITests
args=(-project fixtures/swiftui/Qualification.xcodeproj -scheme Qualification
      -destination "platform=iOS Simulator,id=$device" -derivedDataPath "$work/derived"
      -parallel-testing-enabled NO)
xcodebuild "${args[@]}" -resultBundlePath "$work/pass.xcresult" \
  "-only-testing:$target/testNativeAccessibilityAndInteraction" test \
  2>&1 | tee "$evidence/success.log"
grep -F '** TEST SUCCEEDED **' "$evidence/success.log"
xcrun xcresulttool get test-results summary --path "$work/pass.xcresult" > "$evidence/success.json"

set +e
xcodebuild "${args[@]}" -resultBundlePath "$work/fail.xcresult" \
  "-only-testing:$target/testInjectedFailure" test-without-building \
  2>&1 | tee "$evidence/failure.log"
test_rc=${PIPESTATUS[0]}
set -e
[[ "$test_rc" -eq 65 ]]
grep -F 'QUALIFICATION_EXPECTED_FAILURE' "$evidence/failure.log"
xcrun xcresulttool get test-results summary --path "$work/fail.xcresult" > "$evidence/failure.json"
