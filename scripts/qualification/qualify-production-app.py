#!/usr/bin/env python3
"""Drive a pinned production app on a dedicated Linux x86Sim runner."""

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
from time import monotonic, sleep


BUNDLES = {
    "parlor": "me.parlor.ios.debug",
    "nativecmpkit": "io.github.apdelrahman1911.nativecmpkit.sample",
}
SYNTHETIC_PLAYER = "Test Avery"
SECOND_PAGE = "NativeCmpKit Second Page · Second deterministic page"
KERNEL_FAULT = re.compile(
    r"(?:mtlvk|llvmpipe|vulkan|x86sim|darling|a64).{0,200}"
    r"(?:segfault|general protection|oom.kill|killed process|device lost)"
    r"|(?:segfault|general protection|oom.kill|killed process).{0,200}"
    r"(?:mtlvk|llvmpipe|vulkan|x86sim|darling|a64)",
    re.IGNORECASE,
)
RENDERER_FAULT = re.compile(
    r"VK_ERROR_DEVICE_LOST|device (?:is )?lost|(?:GPU|renderer) (?:hang|fault)"
    r"|mtlvk gone under a running phone|mtlvk did not start"
    r"|segmentation fault|panicked at|fatal native fault|(?:fatal|unhandled) signal",
    re.IGNORECASE,
)


class QualificationError(RuntimeError):
    """A command or a required observation failed."""


def write_json(path, document):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def elapsed(start):
    return round(monotonic() - start, 3)


def normalized(value):
    return " ".join(value.casefold().split()) if isinstance(value, str) else ""


@dataclass(frozen=True)
class Target:
    labels: tuple[str, ...] = ()
    identifier: str = ""
    roles: tuple[str, ...] = ()
    enabled: bool | None = None

    def match(self, element):
        if self.roles and element.get("role") not in self.roles:
            return 0
        if self.enabled is not None and element.get("enabled", True) is not self.enabled:
            return 0
        if self.identifier and element.get("id") == self.identifier:
            return len(self.labels) + 1
        fields = (element.get("label"), element.get("value"))
        for index, label in enumerate(self.labels):
            if normalized(label) in map(normalized, fields):
                return len(self.labels) - index
        return 0


def control(*labels, identifier="", enabled=True):
    return Target(labels, identifier, ("button", "link", "cell"), enabled)


def field(*labels, identifier=""):
    return Target(labels, identifier, ("textfield", "textview", "searchfield"), True)


class Journey:
    def __init__(self, args):
        self.app = args.app
        self.bundle = BUNDLES[self.app]
        self.phone = args.phone
        self.evidence = args.evidence
        self.evidence.mkdir(parents=True, exist_ok=True)
        self.cli = args.x86sim
        self.env = {**os.environ, "X86SIM_OCR": "0"}
        self.sequence = 0
        self.initial_state = None
        self.boot_attempted = False
        self.launch_attempted = False
        self.executable = args.app_bundle.stem
        self.kernel_before = None
        self.started = monotonic()
        self.summary = {
            "schema": 1,
            "app": self.app,
            "bundle_id": self.bundle,
            "phone": self.phone,
            "status": "running",
            "ocr": False,
            "timings_seconds": {},
            "checkpoints": [],
            "screenshots": [],
            "peak_app_rss_kib": None,
            "peak_app_rss_source": None,
            "crash_fault_check": {},
        }

    def save(self):
        write_json(self.evidence / "summary.json", self.summary)

    def path(self, label, extension):
        self.sequence += 1
        return self.evidence / f"{self.sequence:04d}-{label}.{extension}"

    def command(self, label, *args, timeout=25, device=True, extension="txt"):
        command = [self.cli, "--phone", self.phone] if device else [self.cli]
        output = self.path(label, extension)
        errors = output.with_suffix(".stderr.txt")
        try:
            with output.open("wb") as stdout, errors.open("wb") as stderr:
                result = subprocess.run(
                    [*command, *args], stdout=stdout, stderr=stderr,
                    timeout=timeout, env=self.env, check=False,
                )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise QualificationError(f"{label}: {error} (see {output.name})") from error
        if errors.stat().st_size == 0:
            errors.unlink()
        if result.returncode:
            raise QualificationError(f"{label}: x86Sim exited {result.returncode} (see {output.name})")
        return output

    @contextmanager
    def timed(self, key):
        start = monotonic()
        try:
            yield
        finally:
            self.summary["timings_seconds"][key] = elapsed(start)

    def snapshot(self, label):
        path = self.command(label, "snapshot", "--json", timeout=15, extension="json")
        try:
            tree = json.loads(path.read_text(encoding="utf-8"))
            width, height = tree["screen"]
            if (
                tree["schema"] != 1 or tree.get("platform", "ios") != "ios"
                or not isinstance(tree["front"], list) or not isinstance(tree["elements"], list)
                or not all(type(n) in (int, float) and 1 <= n <= 8192 for n in (width, height))
            ):
                raise ValueError("unsupported AX snapshot schema")
        except (ValueError, KeyError, TypeError) as error:
            raise QualificationError(f"{path.name}: invalid AX snapshot ({error})") from error
        return path, tree

    def find(self, label, matcher, *, timeout=36, scroll=False):
        started = monotonic()
        deadline = started + timeout
        last_error = None
        scrolls = 0
        while monotonic() < deadline:
            try:
                path, tree = self.snapshot(label)
            except QualificationError as error:
                last_error = error
                sleep(0.7)
                continue
            if tree["front"][:1] == [self.bundle]:
                matches = []
                for node in tree["elements"]:
                    if node.get("app") != self.bundle or node.get("ocr") or not node.get("ref"):
                        continue
                    if node.get("covered") or node.get("offscreen"):
                        continue
                    score = matcher(node)
                    if score:
                        matches.append((score, node))
                if matches:
                    best = max(score for score, _ in matches)
                    nodes = {node["ref"]: node for score, node in matches if score == best}
                    if len(nodes) == 1:
                        return next(iter(nodes.values())), path
                    last_error = f"ambiguous AX targets {', '.join(nodes)} in {path.name}"
                elif scroll and scrolls < 5 and monotonic() - started >= 2:
                    # Let a freshly navigated screen settle before moving its scroll viewport.
                    sleep(0.5)
                    self.command(label + "-scroll", "scroll", "down")
                    scrolls += 1
            sleep(0.7)
        detail = f" ({last_error})" if last_error else ""
        raise QualificationError(f"{label}: expected foreground AX target never resolved uniquely{detail}")

    def screenshot(self, label, *, require_nonblank=True):
        from PIL import Image

        path = self.path(label, "png")
        self.command(label + "-screenshot", "screenshot", str(path), timeout=20)
        try:
            with Image.open(path, formats=["PNG"]) as image:
                width, height = image.size
                # Ignore the system status and home indicator when checking app content.
                content = image.convert("L").crop((width // 12, height // 10, width * 11 // 12, height * 9 // 10))
                histogram = content.histogram()
                count = sum(histogram)
                darkest = next((i for i, n in enumerate(histogram) if n), 0)
                lightest = next((i for i in range(255, -1, -1) if histogram[i]), 0)
                outliers = count - max(histogram)
                nonblank = width >= 100 and height >= 100 and lightest - darkest >= 16 and outliers >= count * 0.005
        except (OSError, ValueError) as error:
            raise QualificationError(f"{path.name}: invalid PNG ({error})") from error
        self.summary["screenshots"].append({
            "file": path.name,
            "width": width,
            "height": height,
            "nonblank": nonblank,
            "content_luma_range": [darkest, lightest],
        })
        if require_nonblank and not nonblank:
            raise QualificationError(f"{path.name}: screenshot is blank or nearly uniform")
        return path

    def check(self, label, target, *, scroll=False, launch_started=None):
        with self.timed(label):
            matcher = target.match if isinstance(target, Target) else target
            node, ax = self.find(label, matcher, scroll=scroll)
            if launch_started is not None:
                self.summary["timings_seconds"]["launch_to_ax"] = elapsed(launch_started)
            png = self.screenshot(label)
            self.summary["checkpoints"].append({
                "name": label, "ax": ax.name, "png": png.name,
                "ref": node["ref"], "id": node.get("id"), "label": node.get("label"),
                "value": node.get("value"), "enabled": node.get("enabled", True),
            })
        self.save()
        return node

    def tap(self, label, target, *, scroll=False):
        with self.timed(label):
            node, _ = self.find(label, target.match, scroll=scroll)
            self.command(label + "-tap", "tap", "@" + node["ref"], "--after", "none")

    def type_into(self, label, target, text):
        with self.timed(label):
            node, _ = self.find(label, target.match)
            self.command(label + "-type", "type", "--into", "@" + node["ref"], "--clear", text)

    def app_state(self, label):
        path = self.command(label, "app-state", self.bundle, "--json", timeout=20, extension="json")
        response = json.loads(path.read_text(encoding="utf-8"))
        state, = response["apps"]
        if response["schema"] != 1 or response["phone"] != self.phone or state["bundle_id"] != self.bundle:
            raise QualificationError(f"{path.name}: app-state identity mismatch")
        processes = state.get("processes", [])
        if not state["installed"] or state["running"] != bool(processes):
            raise QualificationError(f"{path.name}: inconsistent app-state")
        high_water_marks = []
        samples = []
        for process in processes:
            if type(process["host_pid"]) is not int or process["host_pid"] <= 0:
                raise QualificationError(f"{path.name}: invalid Linux PID in app-state")
            try:
                proc_status = Path(f"/proc/{process['host_pid']}/status").read_text(encoding="ascii", errors="replace")
            except OSError:
                proc_status = ""
            resident_peak = re.search(r"^VmHWM:\s+(\d+)\s+kB$", proc_status, re.MULTILINE)
            if resident_peak:
                high_water_marks.append(int(resident_peak[1]))
            if type(process.get("memory_mb")) in (int, float) and math.isfinite(process["memory_mb"]):
                samples.append(round(process["memory_mb"] * 1024))
        peak = self.summary["peak_app_rss_kib"]
        if high_water_marks:
            self.summary["peak_app_rss_kib"] = max(max(high_water_marks), peak or 0)
            self.summary["peak_app_rss_source"] = "Linux VmHWM, largest app process"
        if samples:
            self.summary["max_sampled_app_rss_kib"] = max(
                max(samples), self.summary.get("max_sampled_app_rss_kib", 0),
            )
        return state

    def read_kernel(self, name):
        output = self.evidence / name
        try:
            result = subprocess.run(
                ["sudo", "-n", "dmesg"], capture_output=True, check=True, text=True,
                encoding="utf-8", errors="replace", timeout=10,
            )
        except (OSError, subprocess.SubprocessError) as error:
            output.write_text(str(error) + "\n", encoding="utf-8")
            return None
        matches = [line for line in result.stdout.splitlines() if KERNEL_FAULT.search(line)]
        output.write_text("".join(line + "\n" for line in matches), encoding="utf-8")
        return matches

    def collect_diagnostics(self):
        check = self.summary["crash_fault_check"]
        kernel_after = self.read_kernel("kernel-faults-after.txt")
        faults = [line for line in kernel_after or [] if line not in (self.kernel_before or [])]
        check["kernel_checked"] = kernel_after is not None and self.kernel_before is not None
        check["new_kernel_fault_lines"] = len(faults) if check["kernel_checked"] else None

        logs = set()
        device_reports = set()
        for variable in ("X86SIM_DATA", "X86SIM_CACHE", "X86SIM_CI_DIR", "XDG_RUNTIME_DIR"):
            value = self.env.get(variable)
            if value:
                root = Path(value)
                for area in (root, root / "var", root / "appimage" / "usr" / "share" / "x86sim" / "var"):
                    logs.update(area.glob("mtlvk*.log"))
                    logs.update(area.glob("run-a64*/mtlvk*.log"))
                    device = area / f"device-a64-{self.phone}" / "data" / "Library" / "Logs"
                    for directory in ("DiagnosticReports", "CrashReporter"):
                        for suffix in (".ips", ".crash"):
                            device_reports.update((device / directory).glob(f"{self.executable}*{suffix}"))

        renderer_faults = []
        copied_logs = []
        for log in sorted(logs):
            if not log.is_file():
                continue
            output = self.path("renderer", "log")
            with log.open("rb") as source:
                source.seek(max(0, log.stat().st_size - (4 << 20)))
                output.write_bytes(source.read(4 << 20))
            copied_logs.append(output.name)
            text = output.read_text(encoding="utf-8", errors="replace")
            renderer_faults.extend(f"{output.name}: {line}" for line in text.splitlines() if RENDERER_FAULT.search(line))
        check["renderer_logs"] = copied_logs
        check["renderer_log_available"] = bool(copied_logs)
        check["renderer_fault_lines"] = len(renderer_faults)
        (self.evidence / "renderer-and-kernel-faults.txt").write_text(
            "".join(line + "\n" for line in faults + renderer_faults), encoding="utf-8",
        )

        check["crash_reports"] = []
        for report in sorted(device_reports):
            if report.is_file():
                output = self.path("app-crash", report.suffix.lstrip("."))
                shutil.copyfile(report, output)
                check["crash_reports"].append(output.name)

        check["app_running"] = None
        check["app_process_unchanged"] = None
        failure = None
        if self.launch_attempted:
            try:
                final_state = self.app_state("app-state-final")
                check["app_running"] = final_state["running"]
                check["app_last_exit"] = final_state.get("last_exit")
                if self.initial_state:
                    initial_pids = {(p["pid"], p["host_pid"]) for p in self.initial_state["processes"]}
                    final_pids = {(p["pid"], p["host_pid"]) for p in final_state.get("processes", [])}
                    check["app_process_unchanged"] = initial_pids == final_pids
                if not final_state["running"] or final_state.get("last_exit") or check["app_process_unchanged"] is False:
                    failure = "the app exited or changed process during the journey"
            except (QualificationError, OSError, ValueError, KeyError, TypeError) as error:
                failure = f"final app state unavailable: {error}"

        if renderer_faults or check["new_kernel_fault_lines"] or check["crash_reports"]:
            failure = "app crash or simulator renderer/kernel fault observed"
        if failure:
            check["status"] = "failed"
            raise QualificationError(failure)
        check["status"] = "passed" if self.initial_state and check["kernel_checked"] else "incomplete"

    def run(self, args):
        self.save()
        try:
            with (args.app_bundle / "Info.plist").open("rb") as info:
                plist = plistlib.load(info)
            if plist["CFBundleIdentifier"] != self.bundle:
                raise QualificationError("The supplied simulator app has the wrong bundle identifier")
            self.executable = plist["CFBundleExecutable"]
            if not re.fullmatch(r"[A-Za-z0-9_. -]+", self.executable):
                raise QualificationError("The app executable has an unsupported name")
            receipt = self.evidence / "build-receipt.json"
            if receipt.is_file():
                self.summary["timings_seconds"]["build"] = json.loads(receipt.read_text(encoding="utf-8"))["build_seconds"]

            self.kernel_before = self.read_kernel("kernel-faults-before.txt")
            if args.fresh_boot:
                self.boot_attempted = True
                self.command("device-create", "device", "create", "--model", "iPhone 17 Pro", self.phone,
                             device=False, timeout=60)
                self.command("device-fidelity", "fidelity", self.phone, "fast", device=False)
                with self.timed("boot"):
                    self.command("device-start", "start", self.phone, "--wait", "120", device=False, timeout=300)
                    self.command("device-home", "wait", "home", "600", timeout=620)

            with self.timed("install"):
                self.command("install", "install", str(args.app_bundle), timeout=180)
            apps = self.command("listapps", "listapps", "--json", timeout=35, extension="json")
            if self.bundle not in json.loads(apps.read_text(encoding="utf-8")):
                raise QualificationError("The pinned bundle ID is missing from listapps")

            launch_started = monotonic()
            self.launch_attempted = True
            with self.timed("launch_command"):
                self.command("launch", "launch", self.bundle, timeout=40)
            marker = Target(identifier="parlor-home-brand") if self.app == "parlor" else field(
                "Search components", identifier="home.search",
            )
            self.check("launch-ready", marker, launch_started=launch_started)
            self.initial_state = self.app_state("app-state-ready")
            if not self.initial_state["running"]:
                raise QualificationError("The app exited after producing its initial AX tree")

            with self.timed("interactions"):
                if self.app == "parlor":
                    self.parlor()
                else:
                    self.nativecmpkit()
            self.summary["status"] = "passed"
        except (QualificationError, OSError, ValueError, KeyError, TypeError, ImportError) as error:
            self.summary["status"] = "failed"
            self.summary["error"] = str(error)
        finally:
            if self.summary["status"] != "passed" and (self.boot_attempted or self.launch_attempted):
                for capture in (
                    lambda: self.snapshot("failure"),
                    lambda: self.screenshot("failure", require_nonblank=False),
                ):
                    try:
                        capture()
                    except (QualificationError, OSError, ValueError, ImportError) as error:
                        self.summary.setdefault("evidence_errors", []).append(str(error))
            try:
                self.collect_diagnostics()
            except (QualificationError, OSError, ValueError, KeyError, TypeError) as error:
                self.summary["status"] = "failed"
                self.summary["diagnostics_error"] = str(error)
            self.summary["timings_seconds"]["total"] = elapsed(self.started)
            self.save()
        if self.summary["status"] != "passed":
            print(self.summary.get("error", self.summary.get("diagnostics_error", "Qualification failed")))
            return 1
        print(f"{self.app}: qualification passed ({self.evidence / 'summary.json'})")
        return 0

    def parlor(self):
        self.tap("open-last-light", control(
            "Play Last Light", "Open Last Light and choose local or nearby play", "Last Light",
        ), scroll=True)
        self.check("last-light-mode-picker", Target((
            "Pass and Play", "Start a pass-and-play session on this device.",
        )), scroll=True)
        self.tap("choose-pass-and-play", control("Start a pass-and-play session on this device.", "Pass and Play"), scroll=True)
        self.check("pass-and-play-setup", Target(("Gather around one device",)))
        self.tap("add-player", control("Add a player"), scroll=True)
        player = field("Player 3")
        self.check("third-player-added", player)
        self.type_into("type-player-name", player, SYNTHETIC_PLAYER)
        self.check("player-name-entered", lambda node: (
            node.get("role") in player.roles and node.get("value") == SYNTHETIC_PLAYER
        ))
        self.command("dismiss-player-keyboard", "key", "return")
        self.tap("back-to-games", control("Back to games"), scroll=True)

        self.tap("open-whodunit", control(
            "Open Whodunit", "Open Whodunit and pick how you want to play.", "Whodunit",
        ), scroll=True)
        self.tap("join-whodunit", control("Enter the host's room code to join their table.", "Join a Room"), scroll=True)

        # Whodunit gates the room form behind a local-network explainer and a seat name.
        # The journey ends at the empty room form before making a discovery request.
        gate = control("Continue", "Continue and retry the real local-network operation.")
        name = field("Your name")
        node, _ = self.find("join-entry", lambda item: gate.match(item) or name.match(item))
        if gate.match(node):
            self.tap("continue-to-join-name", gate)
        self.type_into("type-join-seat-name", name, SYNTHETIC_PLAYER)
        self.check("join-seat-name-entered", lambda item: (
            item.get("role") in name.roles and item.get("value") == SYNTHETIC_PLAYER
        ))
        self.tap("continue-to-room-code", control(
            "Continue to Code", "Save your name and continue to enter a room code.",
        ), scroll=True)

        room = field("Room code")
        self.check("empty-room-code", lambda item: room.match(item) if item.get("value") in (None, "", "Room code") else 0)
        self.check("find-room-disabled", control(
            "Find the room", "Connect to the host using the entered room code.", enabled=False,
        ))

    def nativecmpkit(self):
        search = field("Search components", identifier="home.search")
        self.type_into("search-for-bottom-sheet", search, "Adaptive Bottom Sheet")
        self.tap("open-bottom-sheet-demo", Target(("Adaptive Bottom Sheet",), "home.entry.BottomSheet"))
        self.check("bottom-sheet-initial-count", Target(("Sheet dismissals: 0",)))
        self.tap("show-bottom-sheet", control("Show Bottom Sheet"))
        self.check("bottom-sheet-presented", control("Close"))
        self.tap("close-bottom-sheet", control("Close"))
        self.check("bottom-sheet-dismissed-once", Target(("Sheet dismissals: 1",)))

        self.tap("back-to-components", control("Back"))
        self.type_into("search-for-web-view", search, "Web View")
        self.tap("open-web-view", Target(("Web View",), "home.entry.WebView"))
        self.tap("load-second-page", control("Load second HTML page"))
        self.check("second-page-loaded", Target(("Second deterministic page",)))
        self.tap("evaluate-javascript-title", control("Evaluate JavaScript title"))
        self.check("javascript-title-and-visible-heading", Target((
            f"JS: {SECOND_PAGE}", f'JS: "{SECOND_PAGE}"', SECOND_PAGE,
        )))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", choices=BUNDLES)
    parser.add_argument("--phone", required=True)
    parser.add_argument("--fresh-boot", action="store_true", help="Create and boot a fresh iPhone 17 Pro")
    parser.add_argument("--app-bundle", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--x86sim", default="x86sim")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", args.phone):
        parser.error("--phone must be a device name")
    args.app_bundle = args.app_bundle.resolve()
    args.evidence = args.evidence.resolve()
    return Journey(args).run(args)


if __name__ == "__main__":
    raise SystemExit(main())
