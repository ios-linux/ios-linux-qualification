"""Regression tests for KiraBot UITA menu/sheet/secure-field synchronization fixes."""

import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest import mock


class StubClientError(Exception):
    def __init__(self, status=500, code="error", message="err", payload=None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.payload = payload


def load_kirabot_suite():
    saved = {}
    stubs = {}

    kirabot_audio = types.ModuleType("kirabot_audio")
    kirabot_audio.capture_playback = lambda *a, **kw: None
    stubs["kirabot_audio"] = kirabot_audio

    qual = types.ModuleType("qualification_uita")
    qual.Blocked = type("Blocked", (Exception,), {})
    qual.Device = object
    qual.ci_only = lambda *a, **kw: None
    qual.data_container = lambda *a, **kw: None
    qual.dump = lambda *a, **kw: None
    qual.gate_summary = lambda *a, **kw: {}
    qual.reply_result = lambda reply, _cmd: reply
    stubs["qualification_uita"] = qual

    agent_mod = types.ModuleType("agent")
    agent_mod.ClientError = StubClientError
    stubs["agent"] = agent_mod

    ui_sdk = types.ModuleType("ui_sdk")
    ui_sdk.LiveUI = object
    stubs["ui_sdk"] = ui_sdk

    for name, mod in stubs.items():
        saved[name] = sys.modules.get(name)
        sys.modules[name] = mod
    try:
        path = Path(__file__).parent / "production/suites/kirabot-uita-suite.py"
        spec = importlib.util.spec_from_file_location("kirabot_uita_suite", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        for name, prev in saved.items():
            if prev is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = prev


kirabot_mod = load_kirabot_suite()
BUNDLE = "dev.kira.app.uitest"


def make_node(node_id, *, aid=None, label="", role="button", bounds=None, enabled=True,
              visible=True, value=None, focused=False, password=False, owner_app=BUNDLE):
    node = {
        "id": node_id,
        "role": role,
        "label": label,
        "enabled": enabled,
        "visible": visible,
        "bounds": bounds or {"x": 10, "y": 10, "width": 80, "height": 40},
        "owner_app": owner_app,
    }
    if aid is not None:
        node["accessibility_id"] = aid
    if value is not None:
        node["value"] = value
    if focused:
        node["focused"] = True
    if password:
        node["password"] = True
    return node


class TestKiraBotSuiteFixes(unittest.TestCase):
    def _make_suite(self, ui):
        opts = types.SimpleNamespace(bundle_id=BUNDLE)
        return kirabot_mod.Suite(ui, opts, {})

    def test_theme_menu_retries_after_bar_rebuild_and_waits_for_row_bounds(self):
        # Simulate NativeBarHost Rebuild #2 swallowing the first More options click (0 rows),
        # then second click opening the UIMenu with shifting Liquid Glass bounds until settled.
        more_bounds = {"x": 338, "y": 66, "width": 44, "height": 36}
        clicks = []
        state = {"click_count": 0, "menu_polls": 0}

        class FakeUI:
            def click(self, *, id, snapshot_id, settle="off"):
                clicks.append((id, snapshot_id))
                state["click_count"] += 1
                state["menu_polls"] = 0
                return {"ok": True}

            def action(self, command, params=None, timeout=80):
                if command != "tree.snapshot":
                    return {"ok": True}
                nodes = [make_node("more", aid="shell.more", label="More options", bounds=more_bounds)]
                if state["click_count"] >= 2:
                    state["menu_polls"] += 1
                    # Shift row y on first poll (mid-animation), stabilize on polls >= 2.
                    y = 110 if state["menu_polls"] == 1 else 182
                    nodes.extend([
                        make_node("n1", label="New chat", bounds={"x": 200, "y": y - 44, "width": 160, "height": 40}),
                        make_node("n2", label="Settings", bounds={"x": 200, "y": y, "width": 160, "height": 40}),
                        make_node("n3", label="Dark mode", bounds={"x": 200, "y": y + 44, "width": 160, "height": 40}),
                    ])
                return {"snapshot_id": f"s{state['click_count']}-{state['menu_polls']}",
                        "foreground_app": BUNDLE, "truncated": False, "nodes": nodes}

        suite = self._make_suite(FakeUI())
        clock = [0.0]

        def fake_monotonic():
            clock[0] += 1.0
            return clock[0]

        with mock.patch.object(kirabot_mod, "sleep", lambda _s: None), \
             mock.patch.object(kirabot_mod, "monotonic", fake_monotonic):
            action, bounds, _tree, row = suite.theme_menu("dark_to_light", "Dark mode", more_bounds)

        self.assertEqual(action, "Dark mode")
        self.assertEqual(bounds, more_bounds)
        self.assertEqual(row["bounds"]["y"], 226)
        self.assertEqual(len(clicks), 2)
        self.assertTrue(suite.menu_transitions["dark_to_light"]["ax_anchor_bounds_stable"])
        self.assertEqual(suite.menu_transitions["dark_to_light"]["row_counts"]["Dark mode"], 1)

    def test_text_passes_target_id_and_retries_422_on_modal_sheet(self):
        # Simulate modal page sheet sliding up (shifting bounds) and attempt 1 returning HTTP 422.
        calls = []
        state = {"snap": 0, "typed": ""}

        class FakeUI:
            def action(self, command, params=None, timeout=80):
                if command == "tree.snapshot":
                    state["snap"] += 1
                    y = 420 if state["snap"] == 1 else 260
                    return {
                        "snapshot_id": f"snap-{state['snap']}",
                        "foreground_app": BUNDLE,
                        "truncated": False,
                        "nodes": [make_node(
                            "fld-1", aid="inbox.reminder.title", label="Reminder title",
                            role="textfield", bounds={"x": 24, "y": y, "width": 320, "height": 44},
                            value=state["typed"],
                        )],
                    }
                if command == "text.replace":
                    calls.append(dict(params))
                    if len(calls) == 1:
                        raise StubClientError(422, "element_not_actionable", "sheet animating")
                    state["typed"] = params["text"]
                    return {"ok": True, "verified": True}
                raise AssertionError(f"Unexpected command {command}")

        suite = self._make_suite(FakeUI())
        with mock.patch.object(kirabot_mod, "sleep", lambda _s: None):
            suite.text("inbox.reminder.title", "Reminder title", "Kira fixture reminder")

        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0]["id"], "fld-1")
        self.assertIn("snapshot_id", calls[0])
        self.assertEqual(calls[1]["id"], "fld-1")
        self.assertEqual(calls[1]["text"], "Kira fixture reminder")

    def test_enter_fixture_key_retries_focus_when_first_tap_eaten_by_menu(self):
        # Tap #1 eaten by dismissing KiraMenu (focused stays False); Tap #2 focuses secure field and shows keys.
        state = {"taps": 0, "typed": []}

        class FakeUI:
            def screenshot(self):
                return {"ok": True}

            def click(self, *, id, snapshot_id, settle="off"):
                state["taps"] += 1
                return {"ok": True}

            def action(self, command, params=None, timeout=80):
                if command == "pointer.click":
                    state["typed"].append((params["x"], params["y"]))
                    return {"ok": True}
                if command == "tree.snapshot":
                    focused = state["taps"] >= 2
                    nodes = [make_node(
                        "sec-1", label="Secure field", role="textfield",
                        bounds={"x": 20, "y": 300, "width": 320, "height": 44},
                        focused=focused, password=True,
                    )]
                    if focused:
                        for idx, ch in enumerate(sorted(set("kiraprobe"))):
                            nodes.append(make_node(
                                f"k-{ch}-{idx}", label=ch, role="key",
                                bounds={"x": 10 + idx * 30, "y": 600, "width": 28, "height": 40},
                            ))
                    return {"snapshot_id": f"s-{state['taps']}", "foreground_app": BUNDLE,
                            "truncated": False, "nodes": nodes}
                raise AssertionError(f"Unexpected command {command}")

        class FakeDevice:
            def scroll(self, _target):
                return None

        suite = self._make_suite(FakeUI())
        clock = [0.0]

        def fake_monotonic():
            clock[0] += 0.5
            return clock[0]

        with mock.patch.object(kirabot_mod, "sleep", lambda _s: None), \
             mock.patch.object(kirabot_mod, "monotonic", fake_monotonic):
            suite.enter_fixture_key(FakeDevice())

        self.assertEqual(state["taps"], 2)
        self.assertEqual(len(state["typed"]), len("kiraprobe"))

    def test_startup_recovers_with_single_relaunch_when_app_exits(self):
        state = {"launches": 0, "running": False}

        class FakeUI:
            def action(self, command, params=None, timeout=80):
                if command == "app.status":
                    return {"running": state["running"]}
                if command == "app.launch":
                    state["launches"] += 1
                    # Simulate launch #1 exiting before AX readiness; launch #2 stays live.
                    state["running"] = state["launches"] >= 2
                    return {"ok": True}
                if command == "tree.snapshot":
                    if state["launches"] >= 2:
                        return {
                            "snapshot_id": "ready",
                            "foreground_app": BUNDLE,
                            "truncated": False,
                            "nodes": [make_node("composer", aid="chat.composer.input", label="Message Kira", role="textfield")],
                        }
                    return {
                        "snapshot_id": "sb",
                        "foreground_app": "com.apple.springboard",
                        "truncated": False,
                        "nodes": [],
                    }
                raise AssertionError(f"Unexpected command {command}")

        suite = self._make_suite(FakeUI())
        clock = [0.0]

        def fake_monotonic():
            clock[0] += 5.0
            return clock[0]

        with mock.patch.object(kirabot_mod, "sleep", lambda _s: None), \
             mock.patch.object(kirabot_mod, "monotonic", fake_monotonic):
            suite.startup()

        self.assertEqual(state["launches"], 2)

    def test_startup_timeout_surfaces_sanitized_ax_diagnostics(self):
        class FakeUI:
            def action(self, command, params=None, timeout=80):
                if command == "app.status":
                    return {"running": True}
                if command == "tree.snapshot":
                    return {
                        "snapshot_id": "stuck",
                        "foreground_app": "com.apple.springboard",
                        "truncated": False,
                        "nodes": [],
                        "performance": {
                            "x86sim_foreground_incomplete": True,
                            "x86sim_incomplete_reason": "fg_timeout",
                            "x86sim_busy_count": 1,
                        },
                    }
                raise AssertionError(f"Unexpected command {command}")

        suite = self._make_suite(FakeUI())
        clock = [0.0]

        def fake_monotonic():
            clock[0] += 40.0
            return clock[0]

        with mock.patch.object(kirabot_mod, "sleep", lambda _s: None), \
             mock.patch.object(kirabot_mod, "monotonic", fake_monotonic):
            with self.assertRaises(AssertionError) as ctx:
                suite.startup()

        msg = str(ctx.exception)
        self.assertIn('"app_running": true', msg)
        self.assertIn('"fg_incomplete": true', msg)
        self.assertIn('"incomplete_reason": "fg_timeout"', msg)
        self.assertIn('"busy_count": 1', msg)

    def test_dismiss_system_alert_accepts_notification_prompt(self):
        state = {"alert_open": True, "pointer_clicks": [], "screenshots": 0}

        class FakeUI:
            def screenshot(self):
                state["screenshots"] += 1
                return {"ok": True}

            def action(self, command, params=None, timeout=80):
                if command == "pointer.click":
                    state["pointer_clicks"].append((params["x"], params["y"]))
                    state["alert_open"] = False
                    return {"ok": True}
                if command == "tree.snapshot":
                    nodes = [
                        make_node("composer", aid="chat.composer.input", label="Message Kira", role="textfield"),
                        make_node("status", label="100% battery", role="element", owner_app="com.apple.springboard"),
                    ]
                    if state["alert_open"]:
                        nodes.extend([
                            make_node(
                                "sb-deny", label="Don\u2019t Allow", role="button",
                                bounds={"x": 80, "y": 460, "width": 110, "height": 44},
                                owner_app="com.apple.springboard",
                            ),
                            make_node(
                                "sb-allow", label="Allow", role="button",
                                bounds={"x": 210, "y": 460, "width": 110, "height": 44},
                                owner_app="com.apple.springboard",
                            ),
                        ])
                    return {
                        "snapshot_id": "s-alert" if state["alert_open"] else "s-clear",
                        "foreground_app": BUNDLE,
                        "truncated": False,
                        "nodes": nodes,
                    }
                raise AssertionError(f"Unexpected command {command}")

        suite = self._make_suite(FakeUI())
        with mock.patch.object(kirabot_mod, "sleep", lambda _s: None):
            self.assertTrue(suite.dismiss_system_alert_if_present(timeout=1.0))
            # Second call with only status-bar SpringBoard nodes returns False without clicking.
            self.assertFalse(suite.dismiss_system_alert_if_present(timeout=0.0))

        self.assertEqual(state["screenshots"], 1)
        self.assertEqual(state["pointer_clicks"], [(265, 482)])

    def test_inbox_dismisses_notification_alert_before_snooze(self):
        state = {
            "tab": "chat",
            "sheet": False,
            "typed": "",
            "saved": False,
            "alert_open": False,
            "snoozed": False,
            "done": False,
            "allow_clicks": 0,
        }

        class FakeUI:
            def screenshot(self):
                return {"ok": True}

            def click(self, *, id, snapshot_id, settle="off"):
                if id == "nav-inbox":
                    state["tab"] = "inbox"
                elif id == "nav-chat":
                    state["tab"] = "chat"
                elif id == "add":
                    state["sheet"] = True
                elif id == "tomorrow":
                    pass
                elif id == "save":
                    state["sheet"] = False
                    state["saved"] = True
                    state["alert_open"] = True
                elif id == "snooze":
                    if state["alert_open"]:
                        return {"ok": True}  # Alert swallows tap if not dismissed!
                    state["snoozed"] = True
                elif id == "done":
                    state["done"] = True
                return {"ok": True}

            def action(self, command, params=None, timeout=80):
                if command == "pointer.click":
                    state["allow_clicks"] += 1
                    state["alert_open"] = False
                    return {"ok": True}
                if command == "text.replace":
                    state["typed"] = params["text"]
                    return {"ok": True, "verified": True}
                if command == "tree.snapshot":
                    nodes = [
                        make_node("nav-inbox", aid="nav.inbox", label="Inbox"),
                        make_node("nav-chat", aid="nav.chat", label="Chats"),
                    ]
                    if state["tab"] == "chat":
                        nodes.append(make_node("composer", aid="chat.composer.input", label="Message Kira", role="textfield"))
                    else:
                        nodes.append(make_node("add", aid="inbox.reminder.add", label="New reminder"))
                        if state["sheet"]:
                            nodes.extend([
                                make_node("title", aid="inbox.reminder.title", label="Reminder title",
                                          role="textfield", value=state["typed"]),
                                make_node("tomorrow", aid="inbox.reminder.tomorrow", label="Tomorrow at 09:00"),
                                make_node("save", aid="inbox.reminder.save", label="Schedule reminder"),
                            ])
                        if state["saved"]:
                            nodes.append(make_node("rem", label="Kira fixture reminder", role="text"))
                            if not state["done"]:
                                nodes.append(make_node("snooze", label="Snooze 15m"))
                                nodes.append(make_node("done", label="Done"))
                            if state["snoozed"]:
                                nodes.append(make_node("snz-state", label="Snoozed", role="text"))
                    if state["alert_open"]:
                        nodes.extend([
                            make_node("sb-deny", label="Don't Allow", role="button",
                                      bounds={"x": 80, "y": 460, "width": 110, "height": 44},
                                      owner_app="com.apple.springboard"),
                            make_node("sb-allow", label="Allow", role="button",
                                      bounds={"x": 210, "y": 460, "width": 110, "height": 44},
                                      owner_app="com.apple.springboard"),
                        ])
                    return {"snapshot_id": "s", "foreground_app": BUNDLE, "truncated": False, "nodes": nodes}
                raise AssertionError(f"Unexpected command {command}")

        suite = self._make_suite(FakeUI())
        suite.store_ready = True
        with mock.patch.object(kirabot_mod, "sleep", lambda _s: None):
            suite.inbox()

        self.assertEqual(state["allow_clicks"], 1)
        self.assertTrue(state["snoozed"])
        self.assertTrue(state["done"])

    def test_open_settings_retries_when_menu_closes_before_settings_tap(self):
        state = {"more_clicks": 0, "settings_clicks": 0, "menu_open": False, "in_settings": False}

        class FakeUI:
            def click(self, *, id, snapshot_id, settle="off"):
                if id == "more":
                    state["more_clicks"] += 1
                    state["menu_open"] = True
                    return {"ok": True}
                if id == "settings":
                    state["settings_clicks"] += 1
                    if state["settings_clicks"] == 1:
                        # Simulate UINavigationBar rebuild dismissing UIMenu right before Settings tap.
                        state["menu_open"] = False
                        raise StubClientError(422, "element_not_actionable", "menu dismissed")
                    state["menu_open"] = False
                    state["in_settings"] = True
                    return {"ok": True}
                raise AssertionError(f"Unexpected click {id}")

            def action(self, command, params=None, timeout=80):
                if command != "tree.snapshot":
                    return {"ok": True}
                if state["in_settings"]:
                    nodes = [make_node("models", aid="settings.models", label="Model setup")]
                else:
                    nodes = [make_node("more", aid="shell.more", label="More options")]
                    if state["menu_open"]:
                        nodes.extend([
                            make_node("new-chat", aid="menu.new-chat", label="New chat"),
                            make_node("settings", aid="nav.settings", label="Settings",
                                      bounds={"x": 200, "y": 140, "width": 160, "height": 40}),
                        ])
                return {"snapshot_id": f"s-{state['more_clicks']}-{state['settings_clicks']}",
                        "foreground_app": BUNDLE, "truncated": False, "nodes": nodes}

        suite = self._make_suite(FakeUI())
        with mock.patch.object(kirabot_mod, "sleep", lambda _s: None):
            suite.open_settings()

        self.assertEqual(state["more_clicks"], 2)
        self.assertEqual(state["settings_clicks"], 2)
        self.assertTrue(state["in_settings"])

    def test_found_diagnostics_record_app_running_busy_and_springboard_buttons(self):
        class FakeUI:
            def action(self, command, params=None, timeout=80):
                if command == "app.status":
                    return {"running": False}
                if command == "tree.snapshot":
                    return {
                        "snapshot_id": "sb-crash",
                        "foreground_app": "com.apple.springboard",
                        "truncated": False,
                        "performance": {"x86sim_busy_count": 2},
                        "nodes": [
                            make_node("sb-1", label="Allow", role="button", owner_app="com.apple.springboard"),
                            make_node("sb-2", label="Don't Allow", role="button", owner_app="com.apple.springboard"),
                        ],
                    }
                raise AssertionError(f"Unexpected command {command}")

        suite = self._make_suite(FakeUI())
        clock = [0.0]

        def fake_monotonic():
            clock[0] += 1.0
            return clock[0]

        with mock.patch.object(kirabot_mod, "sleep", lambda _s: None), \
             mock.patch.object(kirabot_mod, "monotonic", fake_monotonic):
            with self.assertRaises(AssertionError) as ctx:
                suite.found("shell.more", "More options", timeout=5)

        msg = str(ctx.exception)
        self.assertIn('"app_running": false', msg)
        self.assertIn('"busy": 2', msg)
        self.assertIn('"sb_btns": 2', msg)
        self.assertNotIn("Don't Allow", msg)

    def test_found_dismisses_late_onboarding_redirect(self):
        # Regression for run 47628354864: KiraBot's async DataStore redirected to onboarding
        # after startup() returned, leaving 9 downstream checks staring at onboarding.skip.
        suite = self._make_suite(types.SimpleNamespace())
        state = {"onboarded": False}
        taps = []

        def fake_tree():
            if not state["onboarded"]:
                return {
                    "foreground_app": "dev.kira.app.uitest",
                    "truncated": False,
                    "snapshot_id": "snap-onb",
                    "nodes": [
                        {"id": "o1", "owner_app": "dev.kira.app.uitest", "visible": True, "enabled": True,
                         "role": "button", "accessibility_id": "onboarding.next", "label": "Continue"},
                        {"id": "o2", "owner_app": "dev.kira.app.uitest", "visible": True, "enabled": True,
                         "role": "button", "accessibility_id": "onboarding.skip", "label": "Skip for now"},
                    ],
                }
            return {
                "foreground_app": "dev.kira.app.uitest",
                "truncated": False,
                "snapshot_id": "snap-main",
                "nodes": [
                    {"id": "m1", "owner_app": "dev.kira.app.uitest", "visible": True, "enabled": True,
                     "role": "button", "accessibility_id": "shell.more", "label": "More options"},
                ],
            }

        def fake_tap(identifier=None, label=None, *, contains=False, hold_ms=0):
            taps.append(identifier or label)
            if identifier == "onboarding.skip":
                state["onboarded"] = True

        suite.tree = fake_tree
        suite.tap = fake_tap

        with mock.patch.object(kirabot_mod, "sleep", lambda _s: None):
            _, node = suite.found("shell.more", "More options", timeout=5)

        self.assertEqual(node["accessibility_id"], "shell.more")
        self.assertEqual(taps, ["onboarding.skip"])
        self.assertFalse(suite._dismissing_onboarding)

    def test_startup_catches_late_onboarding_during_settle_window(self):
        suite = self._make_suite(types.SimpleNamespace())
        calls = [0]
        state = {"dismissed": False}
        taps = []

        def fake_tree():
            calls[0] += 1
            # First snapshot shows chat.composer.input; 3rd snapshot simulates async DataStore redirect
            # to onboarding ~1-3s after first shell paint.
            if calls[0] >= 3 and not state["dismissed"]:
                return {
                    "foreground_app": "dev.kira.app.uitest",
                    "truncated": False,
                    "snapshot_id": "snap-onb",
                    "nodes": [
                        {"id": "o1", "owner_app": "dev.kira.app.uitest", "visible": True, "enabled": True,
                         "role": "button", "accessibility_id": "onboarding.next", "label": "Continue"},
                        {"id": "o2", "owner_app": "dev.kira.app.uitest", "visible": True, "enabled": True,
                         "role": "button", "accessibility_id": "onboarding.skip", "label": "Skip for now"},
                    ],
                }
            return {
                "foreground_app": "dev.kira.app.uitest",
                "truncated": False,
                "snapshot_id": "snap-chat",
                "nodes": [
                    {"id": "c1", "owner_app": "dev.kira.app.uitest", "visible": True, "enabled": True,
                     "role": "textfield", "accessibility_id": "chat.composer.input", "label": "Message Kira"},
                ],
            }

        def fake_tap(identifier=None, label=None, *, contains=False, hold_ms=0):
            taps.append(identifier or label)
            if identifier == "onboarding.skip":
                state["dismissed"] = True

        suite.action = lambda cmd, params=None: {"running": True, "process_ids": [42]} if cmd == "app.status" else {}
        suite.tree = fake_tree
        suite.tap = fake_tap
        clock = [0.0]

        def fake_monotonic():
            clock[0] += 1.0
            return clock[0]

        with mock.patch.object(kirabot_mod, "sleep", lambda _s: None), \
             mock.patch.object(kirabot_mod, "monotonic", fake_monotonic):
            suite.startup()

        self.assertEqual(taps, ["onboarding.skip"])
        self.assertTrue(state["dismissed"])

    def test_found_preserves_503_and_onboarding_diag_and_last_exit(self):
        # Regression for Investigation 22 (47631618932): found() must report last_error when
        # tree() hits 503/504 and include last_exit when the app is not foreground.
        suite = self._make_suite(types.SimpleNamespace())
        suite._dismissing_onboarding = False
        err_503 = kirabot_mod.ClientError(503, "backend_failed")
        suite.tree = lambda: (_ for _ in ()).throw(err_503)
        suite.action = lambda cmd, params=None: (
            {"running": False, "process_ids": [], "last_exit": {"how": "SIGKILL", "category": "unclassified"}}
            if cmd == "app.status" else {}
        )
        clock = [0.0]

        def fake_monotonic():
            clock[0] += 5.0
            return clock[0]

        with mock.patch.object(kirabot_mod, "sleep", lambda _s: None), \
             mock.patch.object(kirabot_mod, "monotonic", fake_monotonic):
            with self.assertRaises(AssertionError) as ctx:
                suite.found("shell.more", "More options", timeout=12)
        self.assertIn("last_error", str(ctx.exception))
        self.assertIn("SIGKILL", str(ctx.exception))

    def test_launch_recovers_single_cold_launch_exit(self):
        # Regression for Investigation 22 (disk/secure_field cold-launch exits).
        suite = self._make_suite(types.SimpleNamespace())
        suite._dismissing_onboarding = False
        launches = []
        found_calls = []

        def fake_action(cmd, params=None):
            if cmd == "app.launch":
                launches.append(params["id"])
                return {"ok": True}
            if cmd == "app.status":
                return {"running": False, "process_ids": []}
            return {}

        def fake_found(identifier=None, label=None, **_kw):
            found_calls.append(identifier)
            if len(found_calls) == 1:
                raise AssertionError("Expected one visible app element for shell.more")
            return ({"snapshot_id": "s1"}, {"id": "e1"})

        suite.action = fake_action
        suite.found = fake_found
        suite.dismiss_onboarding_if_present = lambda: None
        suite.dismiss_system_alert_if_present = lambda timeout=1.5: None

        with mock.patch.object(kirabot_mod, "sleep", lambda _s: None):
            suite.launch()

        self.assertEqual(len(launches), 2)
        self.assertEqual(found_calls, ["shell.more", "shell.more", "chat.composer.input"])

    def test_reopen_menu_reuses_stabilized_anchor_and_emits_diag_on_timeout(self):
        suite = self._make_suite(types.SimpleNamespace())
        clicked = []
        suite.dismiss_system_alert_if_present = lambda: None
        suite.ui = types.SimpleNamespace(
            click=lambda **kw: clicked.append(kw) or {"result": {"ok": True}}
        )
        anchor_tree = {"snapshot_id": "snap-anchor", "foreground_app": "dev.kira.app.uitest", "nodes": []}
        anchor_node = {"id": "e9", "bounds": {"x": 340, "y": 54, "width": 44, "height": 44}}
        suite._wait_bounds_stable = lambda *a, **kw: (anchor_tree, anchor_node)
        suite.tree = lambda: {
            "snapshot_id": "snap-after",
            "foreground_app": "dev.kira.app.uitest",
            "truncated": False,
            "performance": {"x86sim_busy_count": 0},
            "nodes": [],
        }
        suite.action = lambda cmd, params=None: {"running": True, "process_ids": [7]} if cmd == "app.status" else {}
        clock = [0.0]

        def fake_monotonic():
            clock[0] += 6.0
            return clock[0]

        with mock.patch.object(kirabot_mod, "sleep", lambda _s: None), \
             mock.patch.object(kirabot_mod, "monotonic", fake_monotonic):
            with self.assertRaises(AssertionError) as ctx:
                suite.reopen_menu()

        self.assertGreaterEqual(len(clicked), 1)
        self.assertEqual(clicked[0]["id"], "e9")
        self.assertEqual(clicked[0]["snapshot_id"], "snap-anchor")
        self.assertIn("new_chat_hits", str(ctx.exception))
        self.assertIn("anchor_bounds", str(ctx.exception))

    def test_open_tab_stabilizes_and_retries_dropped_tab_tap(self):
        suite = self._make_suite(types.SimpleNamespace())
        clicks = []
        selected_state = {"count": 0}
        suite.dismiss_system_alert_if_present = lambda: None
        suite._wait_bounds_stable = lambda *a, **kw: (
            {"snapshot_id": f"snap-{len(clicks)}"},
            {"id": "e22", "owner_app": "dev.kira.app.uitest", "label": "Agents", "visible": True, "enabled": True},
        )

        def fake_click(**kw):
            clicks.append(kw)
            selected_state["count"] += 1
            return {"result": {"ok": True}}

        suite.ui = types.SimpleNamespace(click=fake_click)
        suite.tree = lambda: {
            "foreground_app": "dev.kira.app.uitest",
            "truncated": False,
            "nodes": [{
                "id": "e22", "owner_app": "dev.kira.app.uitest", "accessibility_id": "",
                "role": "button", "label": "Agents", "visible": True, "enabled": True,
                "selected": selected_state["count"] >= 2,
            }],
        }
        clock = [0.0]

        def fake_monotonic():
            clock[0] += 2.5
            return clock[0]

        with mock.patch.object(kirabot_mod, "sleep", lambda _s: None), \
             mock.patch.object(kirabot_mod, "monotonic", fake_monotonic):
            suite.open_tab("nav.machines", "Agents")

        self.assertEqual(len(clicks), 2)


if __name__ == "__main__":
    unittest.main()
