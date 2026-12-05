"""Native Option A resource lowering for the four reviewed application pins."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import plistlib
import subprocess
from tempfile import TemporaryDirectory


def verify_inputs(app, root):
    expected = json.loads(Path(__file__).with_name("catalog-inputs.json").read_bytes())[app]
    inputs = []
    for path in root.rglob("*"):
        if not (path.suffix in {".storyboard", ".xcassets"} or
                any(parent.suffix == ".xcassets" for parent in path.parents)):
            continue
        if path.is_symlink():
            raise ValueError(f"Symlink in resource input: {path}")
        if path.is_file():
            inputs.append(path)
        elif not path.is_dir() or not any(path.iterdir()):
            raise ValueError(f"Unexpected resource entry: {path}")
    actual = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    if actual != expected:
        changed = sorted(k for k in actual.keys() | expected.keys() if actual.get(k) != expected.get(k))
        raise ValueError(f"{app}: resource files differ from the reviewed pin: {changed}")


def merge_plist(info, additions):
    for k in additions:
        if k in info and info[k] != additions[k]:
            raise ValueError(f"Conflicting app metadata: {k}")
    return {**info, **additions}


def publish(source, dest):
    fd = os.open(dest, os.O_RDONLY | os.O_DIRECTORY)
    moved = []
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        occupied = {p.name.casefold() for p in dest.iterdir()}
        entries = sorted(source.iterdir())
        for entry in entries:
            if entry.name.casefold() in occupied:
                raise ValueError(f"Resource destination collision: {entry.name}")
            occupied.add(entry.name.casefold())
        for entry in entries:
            entry.rename(dest / entry.name)
            moved.append(entry)
    except BaseException:
        for entry in reversed(moved):
            (dest / entry.name).rename(entry)
        raise
    finally:
        os.close(fd)


def compile_resources(app, src, resources, info):
    verify_inputs(app, src)
    if app == "nativecmpkit":
        # At this pin both catalog slots lack values and the preview catalog is empty.
        return merge_plist(info, {"UILaunchScreen": {}})
    platform = os.environ.get("XTOOL_RESOURCE_PLATFORM", "iphonesimulator")
    if platform not in {"iphonesimulator", "iphoneos"}:
        raise ValueError(f"Unsupported platform {platform}")
    flags = ["--minimum-deployment-target", os.environ["IOS_MIN"],
             "--target-device", "iphone", "--target-device", "ipad"]
    catalogs = sorted(src.rglob("*.xcassets"))
    with TemporaryDirectory(dir=resources.parent) as scratch:
        tmp = Path(scratch)
        stage = tmp / "bundle"
        stage.mkdir()
        partial = tmp / "partial.plist"
        accent = ["--accent-color", "AccentColor"] if app == "parlor" else []
        subprocess.run([os.environ["ACTOOL"], "--platform", platform, *flags, "--app-icon", "AppIcon",
                        "--compile", stage, "--output-partial-info-plist", partial,
                        *accent, *catalogs], check=True)
        icons = plistlib.loads(partial.read_bytes())
        expected_icons = {}
        for key, names in [("CFBundleIcons", ["AppIcon60x60"]),
                           ("CFBundleIcons~ipad", ["AppIcon60x60", "AppIcon76x76"])]:
            expected_icons[key] = {"CFBundlePrimaryIcon": {"CFBundleIconName": "AppIcon",
                                                          "CFBundleIconFiles": names}}
        if icons != expected_icons:
            raise ValueError(f"{app}: unexpected icon or accent metadata: {icons}")
        result = merge_plist(info, icons)
        expected = {"Assets.car", "AppIcon60x60@2x.png", "AppIcon76x76@2x~ipad.png"}
        if {p.name for p in stage.iterdir()} != expected:
            raise ValueError(f"{app}: missing or unexpected catalog outputs")
        with (stage / "Assets.car").open("rb") as f:
            if f.read(8) != b"BOMStore":
                raise ValueError("Missing CAR container")
        if app == "passvault":
            name = "PassVaultLaunchScreen"
            if info.get("UILaunchStoryboardName") != name or "UILaunchScreen" in info:
                raise ValueError("Unexpected PassVault launch configuration")
            subprocess.run([os.environ["X86SIM"], "tool", "ibtool", *flags,
                            "--compilation-directory", stage, src / (name + ".storyboard")],
                           env={**os.environ, "X86SIM_IBTOOL_STRICT": "1"}, check=True)
            story = stage / (name + ".storyboardc")
            manifest = plistlib.loads((story / "Info.plist").read_bytes())
            entry = manifest["UIStoryboardDesignatedEntryPointIdentifier"]
            controller = manifest["UIViewControllerIdentifiersToNibNames"][entry]
            expected_nibs = {"UIViewController-launch-controller.nib", "launch-controller-view-launch-view.nib"}
            if controller != "UIViewController-launch-controller" or (
                    {p.name for p in story.iterdir()} != expected_nibs | {"Info.plist"}):
                raise ValueError("Unexpected launch scene layout")
            for nib in expected_nibs:
                with (story / nib).open("rb") as f:
                    if f.read(10) != b"NIBArchive":
                        raise ValueError(f"Missing NIBArchive: {nib}")
        publish(stage, resources)
    return result
