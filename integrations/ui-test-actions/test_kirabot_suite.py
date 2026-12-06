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


if __name__ == "__main__":
    unittest.main()
