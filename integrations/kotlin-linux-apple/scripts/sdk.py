from pathlib import Path
import json
import sys

root, target = sys.argv[1:]
expected = {"ios_arm64": "iphoneos", "ios_simulator_arm64": "iphonesimulator"}[target]
settings = json.loads((Path(root) / "SDKSettings.json").read_text())
version = str(settings["Version"])
canonical = settings["CanonicalName"].lower()
if canonical not in (expected, expected + version) or version != "27.2":
    sys.exit(f"SDK/target mismatch: expected {expected} 27.2")
print(version)
