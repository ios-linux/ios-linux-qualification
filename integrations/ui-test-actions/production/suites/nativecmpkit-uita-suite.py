#!/usr/bin/env python3
"""Source-pinned NativeCmpKit Showcase acceptance draft for GitHub Actions."""
import argparse
import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from qualification_uita import Blocked, Device, UITA_PIN, ci_only, dump, gate_summary, restart_app

APP = "io.github.apdelrahman1911.nativecmpkit.sample"
SOURCE = "8e12f50ca9902290c211dd0908575dfc9bb5ac34"

# A case can prove a behavior, or record initial render while a fixture is needed
# for the acceptance assertion. Fixture cases remain blocked without the profile.
CASES = {}


def case(key, route, steps, fixture=None):
    CASES[key] = (route, steps, fixture)


def rendered(key, route, *labels, fixture):
    case(key, route, [("scroll", label) for label in labels], fixture)


case("home-search-miss", None, [
    ("text", "Search components", "QA_NoComponent_04"),
    ("visible", "~No components match"),
])
case("showcase-counter", "Showcase", [
    ("tap", "Clicked 0"), ("visible", "Clicked 1"),
])
rendered("showcase-buttons-icons-disabled", "Showcase", "Create", "AdaptiveIconButton",
         fixture="Resolve both disabled nodes and accessible icon actions")
rendered("showcase-switches-sliders", "Showcase", "AdaptiveSwitch", "AdaptiveSlider",
         fixture="Bind both switch rows and both sliders, assert callback values")
rendered("showcase-progress", "Showcase", "48dp", "Colored",
         fixture="Compare fixed regions in two frames for animation and size/style")
rendered("showcase-dropdown", "Showcase", "Pickers", fixture="Select Pickers then Copy, Share and Delete")
case("showcase-alert", "Showcase", [
    ("tap", "Overlays"), ("tap", "Show Alert Dialog"), ("visible", "Showcase Dialog"),
    ("scope-tap", "Ok"), ("gone", "Showcase Dialog"),
])
case("showcase-sheet", "Showcase", [
    ("tap", "Overlays"), ("tap", "Show Bottom Sheet"), ("visible", "Example Toggle"),
    ("evidence", "open"), ("tap", "Dismiss"), ("gone", "Example Toggle"),
])
rendered("showcase-date-time", "Showcase", "Pickers", fixture="Select both native picker values")
rendered("showcase-topbar-about-source-share", "Showcase", "Component Showcase",
         fixture="Record overflow About and Source dismissal, native share and back")
case("navigation-pop-resets-button", "Adaptive Buttons", [
    ("tap", "Clicked 0 times"), ("visible", "Clicked 1 times"),
    ("tap", "Back"), ("visible", "#home.search"),
    ("scroll", "#home.entry.Button"), ("tap", "#home.entry.Button"),
    ("visible", "Clicked 0 times"), ("gone", "Clicked 1 times"),
])
case("button-counter", "Adaptive Buttons", [
    ("tap", "Clicked 0 times"), ("visible", "Clicked 1 times"),
])
rendered("button-variants", "Adaptive Buttons", "Buttons with Icons",
         fixture="Plain, bordered, filled, icon, disabled, glass and cross-platform Cupertino variants")
case("click-single-double-hold", "Adaptive Clickable", [
    ("tap", "Tap me"), ("visible", "Clicks: 1 · Long: 0 · Double: 0"),
    ("command", "element.click", {"selector": {"label": "Tap me", "visible": True}, "count": 2}),
    ("visible", "Clicks: 1 · Long: 0 · Double: 1"),
    ("command", "element.click", {"selector": {"label": "Tap me", "visible": True}, "hold_ms": 700}),
    ("visible", "Clicks: 1 · Long: 1 · Double: 1"),
])
case("dialog-single", "Adaptive Alert Dialog", [
    ("tap", "Show Single Button Dialog"), ("visible", "Single Button"),
    ("evidence", "open"), ("scope-tap", "Got it"), ("gone", "Single Button"),
])
case("dialog-standard-cancel", "Adaptive Alert Dialog", [
    ("tap", "Show Alert Dialog"), ("visible", "Alert Dialog"),
    ("scope-tap", "Cancel"), ("gone", "Alert Dialog"),
])
case("dialog-text-input", "Adaptive Alert Dialog", [
    ("tap", "Show Text Field Dialog"), ("visible", "Enter Name"),
    ("text", "Name", "QA Typing 123"), ("visible", {"value": "QA Typing 123"}),
    ("evidence", "typed"), ("scope-tap", "Confirm"), ("gone", "Enter Name"),
])
rendered("dialog-complex-progress-actionsheet", "Adaptive Alert Dialog", "Show Complex Dialog",
         fixture="Confirm complex body, transient progress presentation and destructive/cancel action sheet")
case("sheet-close-callback", "Adaptive Bottom Sheet", [
    ("tap", "Show Bottom Sheet"), ("visible", "Close"), ("evidence", "open"),
    ("tap", "Close"), ("visible", "Sheet dismissals: 1"), ("gone", "Close"),
])
rendered("sheet-detents-nested-alert-gesture", "Adaptive Bottom Sheet", "Large detent only",
         fixture="Exercise medium and large detents, swipe allowed/denied and nested alert")
rendered("progress-sizes-cupertino", "Adaptive Progress Bar", "60dp", "90dp", "Cupertino Activity Indicator",
         fixture="Prove spinner motion and configured styles using frame evidence")
rendered("switch-variants", "Adaptive Switch", "Notifications", "Dark Mode", "Wi-Fi",
         fixture="Bind controls to rows and assert enabled/disabled and callback text")
rendered("slider-variants", "Adaptive Slider", "Volume", "Brightness", "Discrete 0..5 (4 steps)",
         "Custom range 0..100", "Disabled", fixture="Adjust values and prove disabled control is inert")
rendered("dropdown-variants", "Adaptive Drop Down", "Simple drop down menu", "Sectioned drop down menu",
         fixture="Select nested/sectioned actions, check destructive/disabled and dismiss without selection")
for style, name in [("compact", "Compact picker"), ("inline", "Inline picker"),
                    ("range", "Range picker"), ("wheels", "Wheels picker (iOS)")]:
    rendered("date-" + style, "Adaptive Date Picker", name,
             fixture="Record selection and formatted value, rejected limits and weekdays-only")
rendered("time-local-24h", "Adaptive Time Picker", "~24-hour state:",
         fixture="Select distinct values in default and 24-hour controls")
rendered("navigation-tabs-badges", "Adaptive Navigation Bar",
         fixture="Select each destination, assert selected state/badge/alert, back")
rendered("navigation-scaffold", "Adaptive Scaffold",
         fixture="Test top/bottom bars, tab state, scroll and safe-area inset")
rendered("navigation-topbar", "Adaptive Top Bar",
         fixture="Test native back, share and overflow, return to restored scroll position")
rendered("navigation-toolbar", "Adaptive Toolbar",
         fixture="Test Back, Forward, Bookmark and Share callbacks")
rendered("glass-native-fallback", "Liquid Glass",
         fixture="Verify OS-gated glass/fallback, release animation, switch and slider")
rendered("icons-search", "Cupertino Icons", "Search icons...",
         fixture="Exercise the categories, query/clear/reset, and accessible icon name")
case("geo-math", "Geo Maths", [
    ("scroll", "Distance (0,0) to (0,1)"), ("scroll", "~111.19"),
    ("scroll", "Bearing (0,0) to (0,1)"), ("scroll", "90.0 degrees"),
    ("scroll", "Bearing (0,0) to (1,0)"), ("scroll", "0.0 degrees"),
])
case("glass-button", "Liquid Glass", [
    ("tap", "Glass click 0"), ("visible", "Glass click 1"),
    ("scroll", "Glass bordered"), ("scroll", "Glass plain"),
    ("scroll", "Glass disabled"),
])
rendered("limitations", "Known Limitations", fixture="Assert tracked unavailable paths are disclosed")
rendered("files-picker-and-directory", "File Picker", "Pick Files", "File type",
         fixture="Seed Files, test filters, single/multi, cancel, stream and supported directory")
rendered("files-preview", "Native File Preview", "Pick a file", "Preview file",
         fixture="Seed PDF/image, open QuickLook, dismiss, check cancel/unavailable")
rendered("files-save", "File Saver", "Choose Photo", "File name",
         fixture="Seed image, select/crop, export success/cancel and content validation")
rendered("photos-picker", "Image Picker", "Pick Image",
         fixture="Seed Photos; single/multi, selection cap, cancel and thumbnails")
rendered("camera", "Camera Picker", "Open Camera",
         fixture="Assert permission behavior or the explicit simulator camera-unavailable result")
for kind in ("Text", "URL", "File", "Multiple Files"):
    rendered("share-" + kind.lower().replace(" ", "-"), "Content Sharing", "Share " + kind,
             fixture="Use synthetic payload and system target, verify result or cancel")
case("webview-navigation-js", "Web View", [
    ("tap", "Load second HTML page"), ("visible", "Second deterministic page"),
    ("tap", "Evaluate JavaScript title"), ("visible", "~JS: NativeCmpKit Second Page"),
])
rendered("webview-history-reload-stop", "Web View", "Load second HTML page",
         fixture="Use deterministic HTML plus an owned delayed endpoint to test history and cancellation")
rendered("webview-cookie-error", "Web View", "Load invalid URL",
         fixture="Use isolated cookie state and owned HTTPS fixture HTTP/DNS/TLS cases")
rendered("webview-javascript-toggle", "Web View", "~JavaScript:",
         fixture="Set on/off, reload, compare side effects and evaluation status")
case("sample-sms-parser", "Contacts Picker & OTP", [
    ("scroll", "Parsed code: 123456"),
    ("text", "#contacts-otp.sample-sms", "Your one-time code is 045678."),
    ("visible", "Parsed code: 045678"),
    ("text", "#contacts-otp.sample-sms", "The total is 123456 USD."),
    ("visible", "Parsed code: No matching code"),
])
rendered("contacts-otp", "Contacts Picker & OTP", "Pick one contact", "Start OTP retrieval",
         fixture="Seed one contact; cancel, selection, sample parse, and iOS unsupported vs Android retrieval")
for permission in (
    "Camera", "Gallery", "ReadStorage", "WriteStorage", "ReadImage", "ReadVideo",
    "ReadAudio", "FineLocation", "CoarseLocation", "BackgroundLocation", "Notification",
    "RemoteNotification", "RecordAudio", "BluetoothLe", "BluetoothScan", "BluetoothConnect",
    "BluetoothAdvertise", "ReadContacts", "WriteContacts", "ReadCalendar", "WriteCalendar",
    "WifiAccessState", "WifiChangeState", "WifiNearbyDevices",
):
    rendered("permission-" + permission, "Permissions", permission,
             fixture="Drive platform-supported status transitions or assert explicit unsupported status")
rendered("permission-multiple", "Permissions", "Request permissions",
         fixture="Camera plus microphone grant/deny and individual cancellation")
PHYSICAL_CASES = {}
for key, title, fixture in (
    ("camera-capture", "Camera Picker", "Actual device camera capture with permission granted"),
    ("wifi", "Physical Wi-Fi & Local Network", "Two devices and controlled Bonjour on same LAN"),
    ("bluetooth", "Physical Bluetooth Verification", "Real BLE hardware and reset consent"),
    ("apns", "Physical APNs Verification", "Entitled/unentitled device builds and sanitized callbacks"),
    ("wk-camera", "Physical WebView Camera Verification", "Owned trusted HTTPS fixture and an actual camera"),
):
    name = "physical-" + key
    PHYSICAL_CASES[name] = fixture
    rendered(name, title, fixture=fixture)

SOURCE_EXCLUSIONS = {
    "map": "Adaptive Map", "fab": "Adaptive Expandable FAB", "media": "standalone Media",
    "notifications": "standalone Notifications", "swiftui-preview": "Hello World SwiftUI preview",
}
for key, title in SOURCE_EXCLUSIONS.items():
    case(key, title, [], "out-of-scope")


def revision(path):
    return subprocess.check_output(["git", "-C", str(path), "rev-parse", "HEAD"], text=True).strip()


def source_profile(source, platform):
    rows = json.loads((source / "showcase/coverage.json").read_text())["rows"]
    screen_file, = (source / "sample/common/src/commonMain/kotlin").glob("*/navigation/Screen.kt")
    titles = dict(re.findall(r'^    (\w+)\(\s*title = "([^"]+)"', screen_file.read_text(), re.M))
    inventory = {}
    routes = {}
    for row in rows:
        key = row["id"]
        support = row["support"][platform]
        inventory[key] = {"support": support, "route": row["route"], "windowClass": row["windowClass"],
                          "setup": row["setup"],
                          "steps": row["steps"], "expected": row["expected"]}
        if support != "unsupported":
            title = titles[row["route"]]
            routes.setdefault(title, []).append(key)
    # Each limit title and explanation is shipped as a pair of source literals.
    limits = screen_file.parents[1] / "screens/LimitationsScreen.kt"
    disclosures = re.findall(r'    Limit\(\s*"([^"]+)",\s*"([^"]+)",', limits.read_text())
    if not disclosures:
        raise ValueError("Pinned limitations list is empty")
    steps = [["scroll", label] for pair in disclosures for label in pair]
    steps.append(["visible", disclosures[-1][1]])
    cases = {"limitations": {"steps": steps},
             "navigation-pop-resets-button": {"steps": CASES["navigation-pop-resets-button"][1],
                                              "covers": ["NAV-001"]},
             "sample-sms-parser": {"steps": CASES["sample-sms-parser"][1],
                                   "covers": ["PERM-OTP-PARSE-001"]}}
    return {"source": SOURCE, "inventory": inventory, "routes": routes, "cases": cases}


def functional(args, report):
    source = args.source.resolve()
    if revision(source) != SOURCE or revision(args.client_dir) != UITA_PIN:
        raise Blocked("Source-pinned NativeCmpKit and the x86Sim-compatible controller revision are required")
    automation = source / "showcase" / "automation"
    device = args.device or ("iphone-simulator" if args.platform == "ios" else "api35-phone")
    output = args.output.resolve() / "upstream-showcase"
    bridge = Path(__file__).with_name("qualification_uita.py").resolve()
    command = [sys.executable, "-B", str(bridge), str(automation),
               "--client-dir", str(args.client_dir.resolve()),
               "--connection", str(Path(args.connection).resolve()),
               "--token-file", str(Path(args.token_file).resolve()),
               "--platform", args.platform, "--device", device, "--output-root", str(output)]
    if args.access_file:
        command += ["--access-file", str(Path(args.access_file).resolve())]
    if args.flows:
        command += ["--flows", args.flows]
    launch = subprocess.run(command, cwd=source, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            env={**os.environ, "PYTHONPATH": str(args.client_dir.resolve())}, timeout=3600)
    result_path = output / args.platform / f"functional-{device}.json"
    outcomes = json.loads(result_path.read_text())["flows"] if result_path.is_file() else []
    report["functional"] = {"exit_code": launch.returncode, "flow_count": len(outcomes),
                             "report": str(result_path.relative_to(args.output.resolve()))}
    # Read the project's published attribution mapping without mutating the clone.
    recorder = ast.parse((automation / "record_functional.py").read_text())
    mapping = next(ast.literal_eval(node.value) for node in recorder.body
                   if isinstance(node, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == "FLOW_ROWS"
                           for target in node.targets))
    rows = json.loads((source / "showcase" / "coverage.json").read_text())["rows"]
    def evidence_path(value):
        if not value:
            return None
        path = Path(value).resolve()
        if not path.is_relative_to(output) or not path.is_file() or not path.stat().st_size:
            return None
        return str(path.relative_to(args.output.resolve()))

    report["inventory"] = {}
    window_class = "tablet" if device in ("ipad-simulator", "api35-tablet") else "phone"
    for row in rows:
        key = row["id"]
        if key in report["inventory"]:
            raise ValueError("Duplicate Showcase inventory row")
        support = row["support"][args.platform]
        evidence = [{"id": flow["id"], "status": flow["status"],
                     "before": evidence_path(flow.get("before")), "after": evidence_path(flow.get("after"))}
                    for flow in outcomes if key in mapping.get(flow["id"], [])]
        passed = any(flow["status"] == "passed" and flow["before"] and flow["after"]
                     and flow["before"] != flow["after"] for flow in evidence)
        report["inventory"][key] = {"component": row["component"], "variant": row["variant"],
                                    "support": support, "windowClass": row["windowClass"],
                                    "status": "unsupported" if support == "unsupported" else
                                    "requires-other-window-class" if row["windowClass"] != window_class else
                                    "passed" if passed else "unverified" if evidence else "unrun",
                                    "flows": evidence}
    # The upstream recorder can exit successfully when a selected flow is
    # blocked. Preserve selection mode but surface attempted blocked flows.
    return launch.returncode or int(not outcomes or any(
        flow["status"] not in {"passed", "not-applicable"} for flow in outcomes
    ))


def check_inventory(report):
    inventory = report.get("inventory", {})
    outstanding = sorted(key for key, row in inventory.items()
                         if row["status"] not in {"passed", "unsupported"})
    required = sum(row["support"] != "unsupported" for row in inventory.values())
    unsupported = sorted(key for key, row in inventory.items() if row["support"] == "unsupported")
    report["inventory_summary"] = {"required": required, "unsupported_rows": unsupported,
                                   "unverified_rows": outstanding,
                                   "complete": bool(required) and not outstanding}
    return report["inventory_summary"]["complete"]


def behavioral_recording(steps):
    actions = {"tap", "scope-tap", "text"}
    commands = {"element.click", "pointer.click", "pointer.swipe", "text.replace"}
    lifecycle = {"app.background", "app.foreground", "app.launch", "app.terminate"}
    if any(step[0] == "evidence" and step[1] in {"before", "after"} for step in steps):
        raise ValueError("Recording uses a reserved coverage evidence name")
    for index, step in enumerate(steps):
        action = (step[0] in actions or (step[0] == "command" and step[1] in commands)
                  or (step[0] == "lifecycle" and step[1] in lifecycle))
        if action and any(check[0] in {"visible", "gone"} for check in steps[index + 1:]):
            return True
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["functional", "supplemental", "all"], default="functional")
    parser.add_argument("--source", type=Path, default=Path(__file__).with_name("nativecmpkit"))
    parser.add_argument("--client-dir", type=Path, default=Path(os.environ.get(
        "UITA_ROOT", Path(__file__).with_name("ui-test-actions-nativecmpkit"))))
    parser.add_argument("--platform", choices=["ios", "android"], default="ios")
    parser.add_argument("--device", choices=["iphone-simulator", "ipad-simulator",
                                             "api35-phone", "api35-tablet"])
    parser.add_argument("--flows", help="Optional upstream comma-separated flow selection")
    parser.add_argument("--connection", required=True)
    parser.add_argument("--token-file", required=True)
    parser.add_argument("--access-file")
    parser.add_argument("--bundle-id", default=APP)
    parser.add_argument("--profile", type=Path, help="Source-pinned UI fixture/selector recordings")
    parser.add_argument("--case", action="append", choices=CASES)
    parser.add_argument("--strict-all-gates", action="store_true")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    ci_only()
    if args.strict_all_gates and (args.mode != "all" or args.flows or args.case):
        parser.error("Strict simulator acceptance requires the unfiltered suite")
    if revision(args.source) != SOURCE or revision(args.client_dir) != UITA_PIN:
        parser.error("NativeCmpKit source and x86Sim session client must match their pinned revisions")
    profile = json.loads(args.profile.read_text()) if args.profile else {}
    if args.profile and (profile.get("source") != SOURCE
                         or not profile.get("cases") or set(profile["cases"]) - CASES.keys()
                         or set(profile["cases"]) & SOURCE_EXCLUSIONS.keys()
                         or (args.platform == "ios" and set(profile["cases"]) & PHYSICAL_CASES.keys())):
        parser.error("Profile must match the source revision and name applicable supplemental cases")
    args.output.mkdir(parents=True, exist_ok=False)
    report = {"source": SOURCE, "uita": revision(args.client_dir), "bundle": args.bundle_id, "cases": {}}
    defaults = {}
    if args.mode == "all" and args.platform == "ios":
        plan = source_profile(args.source, args.platform)
        dump(args.output / "showcase-profile.json", plan)
        defaults = plan["cases"]
    status = 0
    if args.mode != "supplemental":
        try:
            status = functional(args, report)
        except Blocked as error:
            report["functional"] = {"status": "blocked", "reason": str(error)}
            status = 1
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            report["functional"] = {"status": "failed", "error_type": type(error).__name__}
            status = 1
        dump(args.output / "report.json", report)
        if args.mode == "functional":
            return status
    sys.path.insert(0, str(args.client_dir.resolve()))
    from ui_sdk import LiveUI

    with LiveUI.open(args.connection, args.token_file, args.access_file, timeout=80) as ui:
        device = Device(ui)
        # Observe every supported route once. A route visit earns no functional row credit.
        if args.mode == "all" and args.platform == "ios" and not args.case and not args.flows:
            report["routes"] = {}
            for title, keys in plan["routes"].items():
                result = {"rows": keys}
                report["routes"][title] = result
                try:
                    route_id = plan["inventory"][keys[0]]["route"]
                    restart_app(ui, args.bundle_id)
                    device.wait("#home.search")
                    if title != "Home":
                        device.text("#home.search", title)
                        device.scroll("#home.entry." + route_id)
                        device.tap("#home.entry." + route_id)
                        device.wait("#home.search", absent=True)
                        marker = {"ScaffoldDemo": "Favorites", "NavigationBar": "Profile",
                                  "WebView": "#screen.web-view"}.get(route_id, title)
                        device.wait(marker)
                    errors = device.capture(args.output / ("route-" + route_id))
                    if errors:
                        raise RuntimeError("Missing route capture")
                    result["status"] = "observed"
                except Exception as error:
                    result.update(status="failed", error_type=type(error).__name__)
                dump(args.output / "report.json", report)
        for name in args.case or CASES:
            route, steps, fixture = CASES[name]
            recording = profile.get("cases", {}).get(name, defaults.get(name, {}))
            covers = recording.get("covers", [])
            row = {"status": "running", "route": route}
            report["cases"][name] = row
            if fixture == "out-of-scope":
                row["status"] = "not-shipped-at-pinned-commit"
                continue
            if name in PHYSICAL_CASES and args.platform == "ios":
                row.update(status="physical-device-external", reason=PHYSICAL_CASES[name])
                continue
            directory = args.output / name
            directory.mkdir()
            try:
                ui.heartbeat()
                restart_app(ui, args.bundle_id)
                if route:
                    entry = recording.get("entry", "Component Showcase" if route == "Showcase" else route)
                    device.scroll(entry)
                    device.tap(entry)
                def checkpoint(label):
                    errors = device.capture(directory / label)
                    if errors:
                        row.setdefault("checkpoint_errors", {})[label] = errors

                active_steps = recording.get("steps", steps)
                if name in profile.get("cases", {}) or covers:
                    if not behavioral_recording(active_steps):
                        raise ValueError("Recorded behavior needs an action followed by an assertion")
                if covers and args.mode == "all":
                    if (not isinstance(covers, list)
                            or any(not isinstance(key, str) or key not in report["inventory"] for key in covers)):
                        raise ValueError("Coverage attribution must reference pinned inventory rows")
                    checkpoint("before")
                if recording.get("steps") and not any(
                    isinstance(step, (list, tuple)) and step and step[0] in {"visible", "gone"}
                    for step in active_steps
                ):
                    raise ValueError("Recording override must include at least one visible/gone observable assertion")
                device.steps(active_steps, app=args.bundle_id, checkpoint=checkpoint)
                if fixture and not recording.get("steps"):
                    raise Blocked(fixture)
                row["status"] = "passed"
            except Blocked as error:
                row.update(status="blocked", reason=str(error))
            except Exception as error:
                row.update(status="failed", error_type=type(error).__name__)
            finally:
                row["evidence_errors"] = device.capture(directory)
                if row["status"] == "passed" and (row["evidence_errors"] or row.get("checkpoint_errors")):
                    row["status"] = "failed"
                if row["status"] == "passed" and args.mode == "all":
                    for key in covers:
                        covered = report["inventory"][key]
                        if covered["status"] not in {"unsupported", "requires-other-window-class"}:
                            covered["status"] = "passed"
                            covered.setdefault("supplemental_cases", []).append(name)
                dump(args.output / "report.json", report)
    full = args.mode == "all" and not args.flows and not args.case
    cases = dict(report["cases"])
    source_exclusions = list(SOURCE_EXCLUSIONS)
    if full:
        check_inventory(report)
        if not report["inventory_summary"]["required"]:
            cases["showcase-inventory"] = {"status": "blocked"}
        for key, row in report.get("inventory", {}).items():
            name = "inventory:" + key
            if row["status"] == "unsupported":
                source_exclusions.append(name)
                cases[name] = {"status": "not-shipped-at-pinned-commit"}
            else:
                cases[name] = row
    if args.mode == "all":
        cases["upstream-functional"] = {"status": "failed" if status else "passed"}
        cases.update({f"route:{key}": row for key, row in report.get("routes", {}).items()
                      if row["status"] != "observed"})
    report["summary"] = gate_summary(cases, strict_all_gates=args.strict_all_gates,
                                     physical_device=PHYSICAL_CASES, source_exclusions=source_exclusions)
    report["status"] = report["summary"]["status"]
    dump(args.output / "report.json", report)
    return int(report["status"] == "failed")


if __name__ == "__main__":
    raise SystemExit(main())
