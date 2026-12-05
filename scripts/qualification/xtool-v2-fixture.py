"""Author and independently inspect the disposable v2 host on the Actions runner."""
import hashlib
import json
from pathlib import Path
import plistlib
import struct
import sys

from PIL import Image


CONTAINER = Path("Probe.xcframework")
APP_ID = "org.example.parity"
FRAMEWORK_ID = "org.example.parity.Probe"


def write_plist(path, values):
    path.write_bytes(plistlib.dumps(values))


def prepare():
    libraries = []
    for simulator in (False, True):
        identifier = "ios-arm64-simulator" if simulator else "ios-arm64"
        framework = CONTAINER / identifier / "Probe.framework"
        binary = (framework / "Probe").read_bytes()
        magic, cpu, _, kind, count, size = struct.unpack_from("<6I", binary)
        assert (magic, cpu, kind) == (0xfeedfacf, 0x0100000c, 6)
        offset = 32
        platforms = []
        for _ in range(count):
            cmd, length = struct.unpack_from("<II", binary, offset)
            assert 8 <= length <= 32 + size - offset
            if cmd == 0x32:
                platforms.append(struct.unpack_from("<I", binary, offset + 8)[0])
            offset += length
        assert offset == 32 + size and platforms == [7 if simulator else 2]
        write_plist(framework / "Info.plist", {
            "CFBundlePackageType": "FMWK", "CFBundleExecutable": "Probe",
            "CFBundleIdentifier": "org.example.input.Probe", "CFBundleVersion": "1",
        })
        entry = dict(LibraryIdentifier=identifier, LibraryPath="Probe.framework",
                     SupportedArchitectures=["arm64"], SupportedPlatform="ios")
        if simulator:
            entry["SupportedPlatformVariant"] = "simulator"
        libraries.append(entry)
    write_plist(CONTAINER / "Info.plist", {
        "CFBundlePackageType": "XFWK", "XCFrameworkFormatVersion": "1.0", "AvailableLibraries": libraries,
    })
    catalog = Path("Assets.xcassets")
    icon = catalog / "AppIcon.appiconset"
    icon.mkdir(parents=True)
    info = {"author": "xcode", "version": 1}
    (catalog / "Contents.json").write_text(json.dumps({"info": info}))
    Image.new("RGB", (1024, 1024), "#267d78").save(icon / "icon.png")
    (icon / "Contents.json").write_text(json.dumps({
        "info": info, "images": [dict(filename="icon.png", idiom="universal", platform="ios", size="1024x1024")],
    }))
    Path("LaunchScreen.storyboard").write_text("""<?xml version="1.0" encoding="UTF-8"?>
<document type="com.apple.InterfaceBuilder3.CocoaTouch.Storyboard.XIB" version="3.0"
 targetRuntime="iOS.CocoaTouch" launchScreen="YES" initialViewController="launch-controller">
 <scenes><scene sceneID="scene"><objects>
  <viewController id="launch-controller" sceneMemberID="viewController">
   <view key="view" id="launch-view"><rect key="frame" x="0" y="0" width="375" height="667"/></view>
  </viewController>
  <placeholder placeholderIdentifier="IBFirstResponder" id="first" sceneMemberID="firstResponder"/>
 </objects></scene></scenes>
</document>
""")
    write_plist(Path("Host.plist"), {"UILaunchStoryboardName": "LaunchScreen"})
    Path("Host.swift").write_text("""import Probe
@main struct Parity {
    static func main() { precondition(probe_value() == 42) }
}
""")
    Path("xtool.yml").write_text(f"""version: 2
product: Parity
bundleID: {APP_ID}
host:
  sources: [Host.swift]
  deploymentTarget: '16.0'
  infoPath: Host.plist
  assetCatalogs: [Assets.xcassets]
  appIcon: AppIcon
  storyboards: [LaunchScreen.storyboard]
frameworks:
  - name: Probe
    producer: prebuilt
    linkage: dynamic
    bundleID: {FRAMEWORK_ID}
    xcframeworkPath: Probe.xcframework
""")


def verify():
    from macho import inspect

    app = Path("xtool/Parity.app")
    framework = app / "Frameworks/Probe.framework"
    loads, rpaths = inspect(app / "Parity", 2, "16.0")
    inspect(framework / "Probe", 6, "16.0")
    assert "@rpath/Probe.framework/Probe" in loads and "@executable_path/Frameworks" in rpaths
    info = plistlib.loads((app / "Info.plist").read_bytes())
    assert info["CFBundleIdentifier"] == APP_ID and info["CFBundleSupportedPlatforms"] == ["iPhoneSimulator"]
    assert plistlib.loads((framework / "Info.plist").read_bytes())["CFBundleIdentifier"] == FRAMEWORK_ID != APP_ID
    assert (app / "Assets.car").read_bytes().startswith(b"BOMStore")
    for key in ("CFBundleIcons", "CFBundleIcons~ipad"):
        primary = info[key]["CFBundlePrimaryIcon"]
        assert primary["CFBundleIconName"] == "AppIcon" and primary["CFBundleIconFiles"]
    assert info["UILaunchStoryboardName"] == "LaunchScreen"
    story = app / "LaunchScreen.storyboardc"
    manifest = plistlib.loads((story / "Info.plist").read_bytes())
    controller = manifest["UIViewControllerIdentifiersToNibNames"]
    nib = controller[manifest["UIStoryboardDesignatedEntryPointIdentifier"]]
    assert (story / (nib + ".nib")).is_file()
    nibs = list(story.glob("*.nib"))
    assert len(nibs) >= 2 and all(p.read_bytes().startswith(b"NIBArchive") for p in nibs)
    seal = plistlib.loads((app / "_CodeSignature/CodeResources").read_bytes())["files2"]
    for resource in [app / "Assets.car", story / "Info.plist", *nibs]:
        entry = seal[resource.relative_to(app).as_posix()]
        assert entry["hash2"] == hashlib.sha256(resource.read_bytes()).digest()


if __name__ == "__main__":
    {"prepare": prepare, "verify": verify}[sys.argv[1]]()
