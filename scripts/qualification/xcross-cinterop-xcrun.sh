#!/usr/bin/env bash
set -euo pipefail

case "$*" in
  'xcodebuild -version')
    python3 - "$QUALIFICATION_XCODE_INFO_PLIST" <<'PYTHON'
import plistlib
import sys

with open(sys.argv[1], "rb") as plist:
    info = plistlib.load(plist)
print(f"Xcode {info['CFBundleShortVersionString']}")
PYTHON
    ;;
  '--sdk iphonesimulator --show-sdk-path')
    test -d "$QUALIFICATION_XCODE_SIMULATOR_SDK"
    printf '%s\n' "$QUALIFICATION_XCODE_SIMULATOR_SDK"
    ;;
  '--sdk iphoneos --show-sdk-path')
    test -d "$QUALIFICATION_XCODE_DEVICE_SDK"
    printf '%s\n' "$QUALIFICATION_XCODE_DEVICE_SDK"
    ;;
  '-f ld')
    test -x "$QUALIFICATION_DARWIN_LD"
    printf '%s\n' "$QUALIFICATION_DARWIN_LD"
    ;;
  *)
    printf 'The cinterop xcrun adapter does not support: %s\n' "$*" >&2
    exit 64
    ;;
esac
