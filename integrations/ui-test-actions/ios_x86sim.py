"""ui-test-actions driver for a local, prebooted x86Sim iOS device."""

from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from contract import CommandError

CAPABILITIES = frozenset((
    "device.info", "tree.snapshot", "pointer.click", "pointer.double_tap", "pointer.swipe",
    "pointer.long_press", "pointer.drag", "pointer.pinch", "keyboard.press", "text.insert",
    "app.launch", "app.terminate", "app.status",
))
ANCESTOR_ID = re.compile(r"(?:^|\s)#([A-Za-z0-9_.:-]{1,128})$")


def _native_metadata(element):
    more = element.get("more")
    if not isinstance(more, dict):
        return {}
    traits = more.get("traits_all")
    path = more.get("path")
    metadata = {}
    if isinstance(traits, list):
        metadata["traits"] = [trait[:64] for trait in traits[:64] if isinstance(trait, str)]
    if isinstance(path, list):
        ancestors = []
        for entry in path[:12]:
            if not isinstance(entry, str) or not entry.strip():
                continue
            # SIMAX provides a class, an optional quoted label, and an optional identifier.
            # Preserve structural metadata without copying free-form ancestor labels.
            ancestor = {"class": entry.split(maxsplit=1)[0][:128]}
            identifier = ANCESTOR_ID.search(entry)
            if identifier:
                ancestor["accessibility_id"] = identifier[1]
            ancestors.append(ancestor)
        metadata["ancestor_path"] = ancestors
    return metadata


class X86Sim:
    def __init__(self, executable, device, app_ids):
        path = shutil.which(executable)
        if path is None:
            raise ValueError("UI_TEST_IOS_X86SIM must identify an executable x86sim CLI.")
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}", device):
            raise ValueError("UI_TEST_DEVICE must identify a prebooted x86Sim phone.")
        self.command = (path, "--phone", device)
        self.device = device
        self.app_ids = frozenset(item.strip() for item in app_ids.split(",") if item.strip())
        if not all(re.fullmatch(r"[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+", app) for app in self.app_ids):
            raise ValueError("UI_TEST_APP_IDS must contain valid iOS bundle identifiers.")
        text_mode = os.environ.get("UI_TEST_IOS_X86SIM_TEXT_MODE", "hardware")
        if text_mode not in ("hardware", "software", "software-targeted"):
            raise ValueError("UI_TEST_IOS_X86SIM_TEXT_MODE must be hardware, software, or software-targeted.")
        self.text_command = "text" if text_mode == "hardware" else "type"
        self.target_text = text_mode == "software-targeted"
        secure_ids = os.environ.get("UI_TEST_IOS_SECURE_FIELD_IDS", "")
        self.secure_field_ids = frozenset(item.strip() for item in secure_ids.split(",") if item.strip())
        self.native_secure_focus = os.environ.get("UI_TEST_IOS_X86SIM_SECURE_FOCUS") == "1"
        self.native_details = os.environ.get("UI_TEST_IOS_X86SIM_NATIVE_DETAILS") == "1"
        self.switch_drag = os.environ.get("UI_TEST_IOS_X86SIM_SWITCH_DRAG") == "1"
        self.disable_ocr = os.environ.get("UI_TEST_IOS_X86SIM_OCR", "0") != "1"
        self.direct_tap = os.environ.get("UI_TEST_IOS_X86SIM_DIRECT_TAP") == "1"
        self.viewport = None
        self.capture_size = None

    def capabilities(self):
        return CAPABILITIES

    def _run(self, *args, timeout=30):
        env = None
        if self.disable_ocr:
            env = {**os.environ, "X86SIM_OCR": "0"}
        try:
            result = subprocess.run(
                [*self.command, *args], check=True, capture_output=True, text=True, timeout=timeout, env=env,
            )
        except (OSError, subprocess.SubprocessError) as error:
            # Guest data and sensitive text may occur in CLI output. Keep it out of HTTP errors.
            failure = type(error).__name__
            details = {"operation": args[0], "failure": failure}
            if args[0] == "type" and isinstance(error, subprocess.CalledProcessError):
                diagnostic = error.stderr or ""
                if "no focused text field" in diagnostic or "no text field took the focus" in diagnostic:
                    details["backend_reason"] = "no_text_responder"
                elif ("the text would land there" in diagnostic
                      or "the focus moved from" in diagnostic
                      or "but the focus moved to" in diagnostic):
                    details["backend_reason"] = "wrong_text_responder"
            raise CommandError("backend_failed", f"x86Sim {args[0]} failed ({failure}).", 503,
                               details=details) from None
        return result.stdout

    def _snapshot(self, *, native_details=False):
        try:
            command = "ax-inspect" if native_details else "snapshot"
            data = json.loads(self._run(command, "--json"))
            width, height = data["screen"]
            if (data["schema"] != 1 or data.get("platform", "ios") != "ios"
                    or not isinstance(data["elements"], list)
                    or not all(type(n) in (float, int) and 1 <= n <= 8192 for n in (width, height))):
                raise ValueError("unsupported x86Sim observation")
        except (ValueError, KeyError, TypeError):
            raise CommandError("backend_failed", "x86Sim returned an invalid native observation.", 503) from None
        self.viewport = (round(width), round(height))
        return data

    def capture(self):
        from PIL import Image

        with TemporaryDirectory(prefix="x86sim-capture-") as directory:
            path = Path(directory) / "frame.png"
            self._run("screenshot", str(path))
            try:
                with Image.open(path, formats=["PNG"]) as image:
                    self._snapshot()
                    width, height = self.viewport
                    if abs(image.width / width - image.height / height) > 0.04:
                        raise ValueError("different frame and accessibility geometry")
                    self.capture_size = image.size
                    output = BytesIO()
                    image.resize(self.viewport, Image.Resampling.BILINEAR).save(output, "PNG")
                    return output.getvalue()
            except (OSError, ValueError):
                raise CommandError("backend_failed", "x86Sim frame and accessibility viewport are unavailable or misaligned.", 503) from None

    def _native_secure_field(self, snapshot):
        front = snapshot.get("front", [])
        if not self.native_secure_focus or not front or front[0] not in self.app_ids:
            return None
        fields = [
            item for item in snapshot["elements"]
            if item.get("app") == front[0] and item.get("focused")
            and item.get("role") in ("textfield", "textview", "searchfield")
            and item.get("id") not in self.secure_field_ids
            and not any(item.get(flag) for flag in ("ocr", "covered", "offscreen"))
        ]
        if not fields:
            return None
        stage = "focused-element"
        try:
            field, = fields
            pid, oid = field["pid"], field["oid"]
            if snapshot["phone"] != self.device or type(pid) is not int or pid <= 0 or not oid:
                raise ValueError("invalid focused element")
            stage = "device-profile"
            device_id = f"device-a64-{self.device}"
            config = Path(os.environ["X86SIM_DATA"]) / "var" / device_id / "sim.env"
            settings = dict(line.split("=", 1) for line in config.read_text().splitlines() if "=" in line)
            udid = settings["SIMULATOR_UDID"]
            if not re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", udid):
                raise ValueError("invalid device UDID")
            runtime = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
            endpoint = runtime / f"x86sim-ax-{udid}-{pid}.sock"
            stage = "native-endpoint"
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
                connection.settimeout(3)
                connection.connect(str(endpoint))
                with connection.makefile("rb") as response:
                    stage = "native-app-identity"
                    connection.sendall(b'{"op":"info"}\n')
                    identity = json.loads(response.readline(65536))
                    if (identity.get("pid") != pid or identity.get("bundle") != front[0]
                            or identity.get("error")):
                        raise ValueError("SIMAX identity mismatch")
                    stage = "native-focus-identity"
                    connection.sendall(b'{"op":"focus"}\n')
                    focus = json.loads(response.readline(65536))
            kind = focus.get("kind")
            if (focus.get("focused") is not True or focus.get("text_input") is not True
                    or focus.get("oid") != oid or focus.get("error")
                    or kind not in ("securefield", "textfield", "textview", "searchfield")):
                raise ValueError("native first responder does not match the focused element")
        except (AttributeError, KeyError, OSError, TypeError, ValueError):
            # A refresh can settle a focus transition. Do not return the unverified field.
            raise CommandError("backend_failed", "x86Sim could not verify native text focus.", 503,
                               details={"operation": "native_focus", "stage": stage}) from None
        return field["ref"] if kind == "securefield" else None

    def _tree(self, params):
        started = monotonic()
        snapshot = self._snapshot(native_details=self.native_details)
        after_snapshot = monotonic()
        cli_and_parse_ms = round((after_snapshot - started) * 1000, 2)
        native_secure_ref = self._native_secure_field(snapshot)
        after_secure = monotonic()
        native_secure_check_ms = round((after_secure - after_snapshot) * 1000, 2)
        nodes = []
        excluded_ocr_nodes = 0
        front = snapshot.get("front", [])
        for element in snapshot["elements"]:
            if element.get("ocr"):
                excluded_ocr_nodes += 1
                continue
            role = element["role"]
            application = element.get("app", "")
            secure = role == "securefield" or element["ref"] == native_secure_ref or (
                application in self.app_ids and element.get("id") in self.secure_field_ids
            )
            visible = not (element.get("covered") or element.get("offscreen"))
            if (not params.get("include_hidden", True) and not visible) or (
                params.get("scope") == "active" and front
                and element.get("app") != front[0]
                and element.get("layer") not in ("system", "status")
            ):
                continue
            node = {
                "id": element["ref"],
                "role": {"securefield": "textfield"}.get(role, role),
                "label": "Secure field" if secure else element.get("label", ""),
                "value": "" if secure else element.get("value", ""),
                "password": secure,
                "bounds": dict(zip(("x", "y", "width", "height"), (round(v) for v in element["frame"]))),
                "visible": visible,
                "enabled": element.get("enabled", True),
                "focused": element.get("focused", False),
                "selected": element.get("selected", False),
                "owner_app": application,
                "accessibility_id": "" if secure else element.get("id", ""),
            }
            if not secure and role == "switch" and node["value"] in ("0", "1"):
                node["properties"] = {"checked": node["value"] == "1"}
            if self.native_details and application in self.app_ids and not secure:
                metadata = _native_metadata(element)
                if metadata:
                    node["native"] = metadata
            nodes.append(node)
        limit = params.get("limit", 2500)
        node_build_ms = round((monotonic() - after_secure) * 1000, 2)
        ocr_info = snapshot.get("ocr") if isinstance(snapshot.get("ocr"), dict) else {}
        return {
            "nodes": nodes[:limit],
            "truncated": len(nodes) > limit,
            "foreground_app": front[0] if front else "",
            "performance": {
                "engine": "x86sim_ax_inspect" if self.native_details else "x86sim_ax",
                "ocr_disabled": self.disable_ocr,
                "excluded_ocr_nodes": excluded_ocr_nodes,
                "x86sim_cli_and_parse_ms": cli_and_parse_ms,
                "x86sim_reported_ms": snapshot.get("ms"),
                "x86sim_ocr_ms": ocr_info.get("ms"),
                "x86sim_ocr_cached": ocr_info.get("cached"),
                "x86sim_busy_count": len(snapshot.get("busy") or []),
                "native_secure_check_ms": native_secure_check_ms,
                "node_build_ms": node_build_ms,
            },
        }

    def _validate_point(self, x, y):
        if self.viewport is None or self.capture_size is None:
            raise CommandError("backend_failed", "x86Sim display geometry is unavailable.", 503)
        width, height = self.viewport
        if not (0 <= x < width and 0 <= y < height):
            raise CommandError("invalid_arguments", "The touch lies outside the x86Sim viewport.")

    def _app_status(self, app_id):
        try:
            response = json.loads(self._run("app-state", app_id, "--json", timeout=15))
            if response["schema"] != 1 or response["phone"] != self.device:
                raise ValueError("unsupported x86Sim application state envelope")
            status, = response["apps"]
            installed, running = status["installed"], status["running"]
            pids = [process["pid"] for process in status.get("processes", [])]
            if (status["bundle_id"] != app_id or type(installed) is not bool or type(running) is not bool
                    or any(type(pid) is not int or pid <= 0 for pid in pids) or running != bool(pids)):
                raise ValueError("unsupported x86Sim application state")
        except (ValueError, KeyError, TypeError):
            raise CommandError("backend_failed", "x86Sim returned an invalid application state.", 503,
                               details={"operation": "app-state", "backend_reason": "invalid_app_state"}) from None
        return {"id": app_id, "installed": installed, "running": running, "process_ids": pids}

    def _pixels(self, x, y):
        self._validate_point(x, y)
        width, height = self.viewport
        return str(int(x * self.capture_size[0] / width)), str(int(y * self.capture_size[1] / height))

    def _focused_plain_text(self):
        snapshot = self._snapshot()
        if self._native_secure_field(snapshot) is not None:
            raise CommandError("element_not_actionable", "Focus a visible non-secure field in an allowed app.", 422)
        front = snapshot.get("front", [])
        if front and front[0] in self.app_ids:
            for element in snapshot["elements"]:
                if (element.get("app") == front[0] and element["role"] in ("textfield", "textview")
                        and element.get("focused") and not element.get("ocr")
                        and not element.get("covered") and not element.get("offscreen")
                        and element.get("id") not in self.secure_field_ids):
                    return element
        raise CommandError("element_not_actionable", "Focus a visible non-secure field in an allowed app.", 422)

    def try_semantic_toggle(self, node, snapshot):
        application = node.get("owner_app")
        identifier = node.get("accessibility_id")
        value = node.get("value")
        if (not self.switch_drag or node.get("role") != "switch" or not identifier or value not in ("0", "1")
                or application not in self.app_ids or snapshot.get("foreground_app") != application
                or not node.get("visible") or not node.get("enabled") or snapshot.get("truncated")):
            return None
        matches = [item["id"] for item in snapshot["nodes"] if item.get("owner_app") == application
                   and item.get("accessibility_id") == identifier and item.get("visible")]
        if matches != [node["id"]]:
            return None
        bounds = node["bounds"]
        width = bounds["width"]
        if width < 20 or bounds["height"] < 12:
            return None
        left = bounds["x"] + width // 5
        right = bounds["x"] + 4 * width // 5
        y = bounds["y"] + bounds["height"] // 2
        start_x, end_x = (left, right) if value == "0" else (right, left)
        self.execute("pointer.drag", {"x": start_x, "y": y, "end_x": end_x, "end_y": y,
                                      "hold_ms": 110, "duration_ms": 450})
        expected = "1" if value == "0" else "0"
        deadline = monotonic() + 12
        while monotonic() < deadline:
            current = self._snapshot()
            if current.get("phone") != self.device or current.get("front", [])[:1] != [application]:
                raise CommandError("element_not_actionable", "The original switch app left the foreground.", 422)
            switches = [item for item in current["elements"] if item.get("app") == application
                        and item.get("id") == identifier and item.get("role") == "switch"
                        and not any(item.get(flag) for flag in ("ocr", "covered", "offscreen"))]
            if len(switches) == 1 and switches[0].get("value") == expected:
                return {"ok": True, "source": "x86sim-switch-drag"}
            sleep(0.15)
        raise CommandError("element_not_actionable", "The native switch did not reach the requested state.", 422)

    def try_semantic_click(self, node, snapshot, *, force=False):
        application = node.get("owner_app")
        identifier = node.get("accessibility_id")
        reference = node.get("id")
        if (application not in self.app_ids or not identifier or snapshot.get("truncated")
                or not isinstance(reference, str) or not re.fullmatch(r"e[0-9]+", reference)):
            return None
        if snapshot.get("foreground_app") != application:
            raise CommandError("element_not_actionable", "The target app is no longer in the foreground.", 422)
        matches = [
            candidate["id"] for candidate in snapshot["nodes"]
            if candidate.get("owner_app") == application and candidate.get("accessibility_id") == identifier
            and candidate.get("visible") and candidate.get("enabled", True)
        ]
        if matches != [reference]:
            return None
        started = monotonic()
        if self.direct_tap and self.viewport is not None and self.capture_size is not None:
            bounds = node.get("bounds") or {}
            cx = round(bounds.get("x", 0) + bounds.get("width", 0) / 2)
            cy = round(bounds.get("y", 0) + bounds.get("height", 0) / 2)
            px, py = self._pixels(cx, cy)
            # Two numeric pixel arguments route directly to ctl simtouch without a duplicate AX snapshot.
            self._run("tap", px, py)
            return {
                "ok": True,
                "source": "x86sim-direct-pixel-tap",
                "dispatch_ms": round((monotonic() - started) * 1000, 2),
            }
        # The action resolver just captured this tree. The CLI checks the same reference on the live screen.
        self._run("tap", f"@{reference}", "--after", "none")
        return {
            "ok": True,
            "source": "x86sim-native-element",
            "dispatch_ms": round((monotonic() - started) * 1000, 2),
        }

    def execute(self, command, params):
        if command == "device.info":
            width, height = self.viewport or (0, 0)
            return {"platform": "ios", "device_id": self.device, "form_factor_hardware": "simulator",
                    "driver": {"name": "ios_x86sim"}, "viewport": {"width": width, "height": height},
                    "capabilities": sorted(CAPABILITIES)}
        if command == "tree.snapshot":
            return self._tree(params)
        if command in ("pointer.click", "pointer.double_tap"):
            count = 2 if command == "pointer.double_tap" else params.get("count", 1)
            if params.get("button", "left") != "left" or count not in (1, 2) or params.get("hold_ms", 0):
                raise CommandError("invalid_arguments", "x86Sim supports one or two taps without custom holds.")
            x, y = params["x"], params["y"]
            self._validate_point(x, y)
            started = monotonic()
            if self.direct_tap:
                px, py = self._pixels(x, y)
                self._run("tap", px, py)
                if count == 2:
                    sleep(params.get("interval_ms", 60) / 1000)
                    self._run("tap", px, py)
            else:
                # One argument selects the CLI's AX point route and uses the active app's window geometry.
                point = f"{x} {y}"
                self._run("tap", point, "--after", "none")
                if count == 2:
                    sleep(params.get("interval_ms", 60) / 1000)
                    self._run("tap", point, "--after", "none")
            return {"ok": True, "x": x, "y": y, "dispatch_ms": round((monotonic() - started) * 1000, 2)}
        if command == "pointer.swipe":
            if "steps" in params:
                raise CommandError("invalid_arguments", "x86Sim controls the swipe interpolation.")
            start = self._pixels(params["x"], params["y"])
            end = self._pixels(params["end_x"], params["end_y"])
            self._run("swipe", *start, *end, str(params.get("duration_ms", 400)))
            return {"ok": True}
        if command == "pointer.pinch":
            x, y, end_x, end_y = (params[name] for name in ("x", "y", "end_x", "end_y"))
            start_px, _ = self._pixels(x, y)
            end_px, _ = self._pixels(end_x, end_y)
            center_x = self.viewport[0] // 2
            if y != end_y or (x - center_x) * (end_x - center_x) <= 0 or x == end_x:
                raise CommandError("invalid_arguments", "x86Sim pinch requires a horizontal movement on one side of the screen center.")
            center_px, center_y_px = self._pixels(center_x, y)
            start_radius = str(abs(int(start_px) - int(center_px)))
            end_radius = str(abs(int(end_px) - int(center_px)))
            self._run("pinch", center_px, center_y_px, start_radius, end_radius,
                      str(max(100, params.get("duration_ms", 500))))
            return {"ok": True}
        if command == "pointer.drag":
            if (params.get("button", "left") != "left" or params.get("end_hold_ms", 0)
                    or "steps" in params or "points" in params):
                raise CommandError("invalid_arguments", "This x86Sim route supports a straight touch drag.")
            x, y, end_x, end_y = (params[name] for name in ("x", "y", "end_x", "end_y"))
            self._validate_point(x, y)
            self._validate_point(end_x, end_y)
            self._run("drag", f"{x},{y}", f"{end_x},{end_y}",
                      "--hold", str(params.get("hold_ms", 160)),
                      "--ms", str(params.get("duration_ms", 650)), "--after", "none")
            return {"ok": True}
        if command == "pointer.long_press":
            x, y = params["x"], params["y"]
            self._validate_point(x, y)
            self._run("long-press", f"{x} {y}", "--ms", str(params.get("duration_ms", 800)), "--after", "none")
            return {"ok": True}
        if command == "text.insert":
            entry = params["text"]
            if (params.get("_sensitive") or params.get("replace") or params.get("verify_text")
                    or params.get("method", "auto") == "clipboard"
                    or not 1 <= len(entry) <= 256 or not entry.isprintable() or entry.startswith("-")
                    or (not self.target_text and not entry.isascii())):
                raise CommandError("invalid_arguments", "This x86Sim route supports appending non-sensitive printable text.")
            field = self._focused_plain_text()
            if self.target_text:
                reference = field.get("ref", "")
                if not isinstance(reference, str) or not re.fullmatch(r"e[0-9]+", reference):
                    raise CommandError("element_not_actionable", "The focused field has no native reference.", 422)
                self._run("type", "--into", f"@{reference}", entry)
            else:
                self._run(self.text_command, entry)
            return {"ok": True}
        if command == "keyboard.press":
            if params["keys"] not in (["return"], ["enter"]):
                raise CommandError("invalid_arguments", "This x86Sim route supports the Return key.")
            self._focused_plain_text()
            self._run("key", "40")  # USB HID keyboard usage for Return.
            return {"ok": True}
        if command in ("app.launch", "app.terminate", "app.status"):
            app_id = params["id"]
            if app_id not in self.app_ids:
                raise CommandError("app_not_allowed", "The app is outside UI_TEST_APP_IDS.", 403)
            if command == "app.status":
                return self._app_status(app_id)
            if params.get("wait_ready"):
                raise CommandError("invalid_arguments", "Use a separate native observation to verify app readiness.")
            timeout = 55 if command == "app.terminate" else params.get("timeout_ms", 30000) / 1000
            self._run(command.split(".")[1], app_id, timeout=timeout)
            return {"ok": True, "id": app_id}
        raise CommandError("unsupported_command", "This command is unavailable on the x86Sim backend.")

    def pointer(self, kind, points, duration):
        x, y = points[0]
        if kind == "click":
            return self.execute("pointer.click", {"x": x, "y": y})
        if kind == "swipe":
            end_x, end_y = points[1]
            return self.execute("pointer.swipe", {
                "x": x, "y": y, "end_x": end_x, "end_y": end_y, "duration_ms": round(duration * 1000),
            })
        raise CommandError("unsupported_command", "Use a supported x86Sim touch operation.")

    def type_text(self, entry):
        return self.execute("text.insert", {"text": entry})
