"""Unit tests for Investigation 11 fixes in ios_x86sim.py and nativecmpkit-uita-suite.py."""

import importlib.util
from io import BytesIO
from pathlib import Path
import sys
import types
import unittest
from unittest import mock


def _load_module(name, path, stubs):
    saved = {}
    for k, v in stubs.items():
        saved[k] = sys.modules.get(k)
        sys.modules[k] = v
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        for k, prev in saved.items():
            if prev is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = prev


class TestIosX86SimHoldClickAndMultiFocus(unittest.TestCase):
    def _load_driver(self):
        class FakeCommandError(Exception):
            def __init__(self, code, message, status=400, details=None):
                super().__init__(message)
                self.code = code
                self.status = status
                self.details = details

        contract = types.ModuleType("contract")
        contract.CommandError = FakeCommandError
        path = Path(__file__).parent / "ios_x86sim.py"
        return _load_module("ios_x86sim_inv11_test", path, {"contract": contract}), FakeCommandError

    def test_pointer_click_with_hold_ms_routes_to_long_press(self):
        mod, cmd_err = self._load_driver()
        driver = object.__new__(mod.X86Sim)
        driver.viewport = (402, 874)
        driver.capture_size = (402, 874)
        driver.direct_tap = False
        calls = []
        driver._run = lambda *args, **kw: calls.append(args) or ""

        res = driver.execute("pointer.click", {"x": 120, "y": 240, "hold_ms": 700})
        self.assertTrue(res["ok"])
        self.assertEqual(calls, [("long-press", "120 240", "--ms", "700", "--after", "none")])

        with self.assertRaises(cmd_err) as ctx:
            driver.execute("pointer.click", {"x": 120, "y": 240, "count": 2, "hold_ms": 700})
        self.assertEqual(ctx.exception.code, "invalid_arguments")
        self.assertEqual(ctx.exception.status, 400)

    def test_native_secure_field_multi_focus_attaches_sanitized_details(self):
        mod, cmd_err = self._load_driver()
        driver = object.__new__(mod.X86Sim)
        driver.native_secure_focus = True
        driver.app_ids = frozenset({"com.example.app"})
        driver.secure_field_ids = frozenset()
        snapshot = {
            "front": ["com.example.app"],
            "elements": [
                {"ref": "e1", "role": "textfield", "focused": True, "app": "com.example.app"},
                {"ref": "e2", "role": "textfield", "focused": True, "app": "com.example.app"},
            ],
        }
        with self.assertRaises(cmd_err) as ctx:
            driver._native_secure_field(snapshot)
        self.assertEqual(ctx.exception.status, 503)
        self.assertEqual(ctx.exception.code, "backend_failed")
        self.assertEqual(
            ctx.exception.details,
            {
                "operation": "native_secure_field",
                "stage": "multiple-focused-fields",
                "backend_reason": "focused_count_2",
            },
        )

    def test_inputui_in_front_zero_does_not_hide_app_or_disable_secure_redaction(self):
        mod, _ = self._load_driver()
        driver = object.__new__(mod.X86Sim)
        driver.device = "qualification"
        driver.app_ids = frozenset({"com.passvault.ios.debug"})
        driver.secure_field_ids = frozenset()
        driver.native_secure_focus = True
        driver.native_details = False
        driver.disable_ocr = True
        driver._native_focus = lambda snap, field, allow_unfocused=False: {"privacy": "secure", "kind": "securefield"}
        driver._snapshot = lambda native_details=False, timeout=30: {
            "phone": "qualification",
            "front": ["com.apple.InputUI", "com.passvault.ios.debug"],
            "elements": [
                {"ref": "e1", "role": "key", "label": "a", "frame": [10, 620, 32, 42],
                 "enabled": True, "focused": False, "app": "com.apple.InputUI", "layer": "app"},
                {"ref": "e2", "role": "textfield", "id": "onboard.confirmPassword", "label": "Confirm",
                 "value": "secret", "frame": [20, 200, 350, 48], "enabled": True, "focused": True,
                 "app": "com.passvault.ios.debug", "layer": "app"},
            ],
        }
        tree = driver._tree({"scope": "active"})
        self.assertEqual(tree["foreground_app"], "com.passvault.ios.debug")
        self.assertEqual(len(tree["nodes"]), 1)
        node = tree["nodes"][0]
        self.assertEqual(node["owner_app"], "com.passvault.ios.debug")
        self.assertTrue(node["password"])
        self.assertEqual(node["label"], "Secure field")
        self.assertEqual(node["value"], "")
        self.assertEqual(node["accessibility_id"], "")


class TestNativeCmpKitPhoneFixes(unittest.TestCase):
    def _load_suite(self):
        qual_path = Path(__file__).parent / "production/suites/qualification_uita.py"
        qual = _load_module("qualification_uita_inv11_test", qual_path, {})
        suite_path = Path(__file__).parent / "production/suites/nativecmpkit-uita-suite.py"
        return _load_module("nativecmpkit_suite_inv11_test", suite_path, {"qualification_uita": qual})

    def test_navigation_pop_and_webview_scroll_and_route_marker(self):
        mod = self._load_suite()
        _, nav_steps, _ = mod.CASES["navigation-pop-resets-button"]
        self.assertIn(("evidence", "clicked"), nav_steps)

        for name in (
            "webview-load-html",
            "webview-navigation-js",
            "webview-reload",
            "webview-invalid-recovery",
            "webview-javascript-toggle",
        ):
            _, steps, _ = mod.CASES[name]
            idx = steps.index(("tap", mod.WEB_SECOND_BTN))
            self.assertGreater(idx, 0)
            self.assertEqual(steps[idx - 1], ("scroll", mod.WEB_SECOND_BTN))

        for promoted in (
            "share-text", "share-url", "share-file", "share-multiple-files",
            "date-inline", "date-compact", "date-range", "date-wheels", "time-local-24h",
            "showcase-date-time", "photos-picker", "camera",
            "files-save", "files-picker-and-directory", "files-preview",
            "permission-ReadStorage", "permission-WriteStorage", "permission-ReadAudio", "permission-Notification",
            "permission-Camera", "permission-multiple", "permission-RecordAudio",
            "permission-Gallery", "permission-ReadImage", "permission-ReadVideo",
            "permission-FineLocation", "permission-CoarseLocation", "permission-BackgroundLocation",
            "permission-WriteCalendar", "permission-ReadCalendar",
            "permission-ReadContacts", "permission-WriteContacts",
        ):
            self.assertIn(promoted, mod.PHONE_CASES)
            self.assertIsNone(mod.CASES[promoted][2])
        order = list(mod.CASES)
        for dependent in ("files-picker-and-directory", "files-preview", "share-file", "share-multiple-files"):
            self.assertLess(order.index("files-save"), order.index(dependent))
        self.assertLess(order.index("permission-FineLocation"), order.index("permission-BackgroundLocation"))
        self.assertLess(order.index("permission-WriteCalendar"), order.index("permission-ReadCalendar"))
        self.assertIn("GEO-003", mod.PHONE_CASES["geo-math-verified"][1])
        self.assertIn("contacts-otp-ios-unsupported", mod.NATIVE_PHONE_CASES)

        src = (Path(__file__).parent / "production/suites/nativecmpkit-uita-suite.py").read_text()
        self.assertNotIn('"WebView": "#screen.web-view"', src)
        self.assertIn('"WebView": WEB_INITIAL', src)

    def test_photos_selection_picks_imported_fixture_over_stock_sample_content(self):
        mod = self._load_suite()

        class FakeImage:
            def __enter__(self):
                return self

            def __exit__(self, *_a):
                return False

            def convert(self, _mode):
                return self

            def getpixel(self, _xy):
                return (239, 173, 66)

        pil_img = types.SimpleNamespace(open=lambda _bio: FakeImage())
        pil_mod = types.ModuleType("PIL")
        pil_mod.Image = pil_img

        clicks = []
        captures = []

        class FakeUI:
            def screenshot(self):
                return b"png"

            def action(self, cmd, params):
                clicks.append((cmd, params))
                return {"ok": True, "result": {"ok": True}}

        class FakeDevice:
            def __init__(self):
                self.ui = FakeUI()

            def scroll(self, _q):
                pass

            def tap(self, _q):
                pass

            def wait(self, _q):
                return {"bounds": {"x": 20, "y": 200, "width": 100, "height": 100}}

            def nodes(self, query, *, scope=None):
                if query == "~Photo,":
                    return [
                        {"label": "Photo, August 8, 2012, 6:52 PM", "enabled": True,
                         "bounds": {"x": 0, "y": 120, "width": 100, "height": 100}},
                        {"label": "Photo, October 9, 2009, 9:09 PM", "enabled": True,
                         "bounds": {"x": 102, "y": 120, "width": 100, "height": 100}},
                        {"label": "Photo, Today, 8:00 AM", "enabled": True,
                         "bounds": {"x": 204, "y": 222, "width": 100, "height": 100}},
                    ]
                return [{"bounds": {"x": 20, "y": 200, "width": 100, "height": 100}}]

        with mock.patch.dict(sys.modules, {"PIL": pil_mod}), \
             mock.patch.object(mod.time, "sleep", lambda _s: None):
            mod.photos_selection(FakeDevice(), None, captures.append)

        self.assertEqual(captures, ["before", "picker", "after"])
        self.assertEqual(len(clicks), 1)
        cmd, params = clicks[0]
        self.assertEqual(cmd, "pointer.click")
        # Must click center of the "Today" tile (204+50, 222+50) = (254, 272), not a 2012 stock photo.
        self.assertEqual((params["x"], params["y"]), (254, 272))

    def test_promoted_pure_ui_phone_cases_are_behavioral_recordings(self):
        mod = self._load_suite()
        promoted_steps = (
            "showcase-buttons-icons-disabled",
            "showcase-topbar-about-source-share",
            "button-variants",
            "dialog-complex-progress-actionsheet",
            "sheet-detents-nested-alert-gesture",
            "dropdown-variants",
            "navigation-topbar",
            "navigation-toolbar",
            "icons-search",
        )
        for name in promoted_steps:
            with self.subTest(case=name):
                route, steps, fixture = mod.CASES[name]
                self.assertIsNotNone(route)
                self.assertIsNone(fixture)
                self.assertTrue(mod.behavioral_recording(steps))
        for name in (
            "slider-variants", "glass-native-fallback",
            "navigation-scaffold", "navigation-tabs-badges", "progress-sizes-cupertino",
            "switch-variants", "showcase-progress", "showcase-dropdown", "showcase-switches-sliders",
            "geo-math-verified", "date-picker-bounds",
        ):
            with self.subTest(journey=name):
                self.assertIn(name, mod.PHONE_CASES)
                self.assertIsNone(mod.CASES[name][2])
        for name, rows in mod.PHONE_RECORDINGS.items():
            with self.subTest(recording=name):
                self.assertTrue(rows)
                self.assertTrue(mod.behavioral_recording(mod.CASES[name][1]))

    def test_dismiss_system_alerts_clears_leftover_springboard_permission_prompt(self):
        qual_path = Path(__file__).parent / "production/suites/qualification_uita.py"
        qual = _load_module("qualification_uita_alert_test", qual_path, {})
        clicks = []
        state = {"alerts_remaining": 1}

        class FakeUI:
            def inspect(self, scope="all", force_refresh=True):
                if state["alerts_remaining"] > 0:
                    return {
                        "ok": True,
                        "result": {
                            "foreground_app": "com.apple.springboard",
                            "nodes": [
                                {
                                    "owner_app": "com.apple.springboard",
                                    "role": "button",
                                    "label": "Allow",
                                    "visible": True,
                                    "enabled": True,
                                    "bounds": {"x": 210, "y": 500, "width": 120, "height": 44},
                                },
                                {
                                    "owner_app": "com.apple.springboard",
                                    "role": "button",
                                    "label": "Don't Allow",
                                    "visible": True,
                                    "enabled": True,
                                    "bounds": {"x": 70, "y": 500, "width": 120, "height": 44},
                                },
                            ],
                        },
                    }
                return {"ok": True, "result": {"foreground_app": "io.example.app", "nodes": []}}

            def screenshot(self):
                return b"png"

            def action(self, cmd, params, **_kw):
                clicks.append((cmd, params))
                state["alerts_remaining"] -= 1
                return {"ok": True, "result": {"ok": True}}

        with mock.patch.object(qual.time, "sleep", lambda _s: None):
            dismissed = qual.dismiss_system_alerts(FakeUI())
        self.assertEqual(dismissed, 1)
        # Must tap "Don't Allow" (70+60, 500+22) = (130, 522), never "Allow".
        self.assertEqual(clicks, [("pointer.click", {"x": 130, "y": 522, "settle": "off"})])


if __name__ == "__main__":
    unittest.main()
