"""Regression tests for Veyra UITA startup/install budgets and Parlor multi-seat boot helpers."""

from contextlib import ExitStack
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock


def load_module_with_stubs(mod_name, path, stubs):
    saved = {}
    for name, mod in stubs.items():
        saved[name] = sys.modules.get(name)
        sys.modules[name] = mod
    try:
        spec = importlib.util.spec_from_file_location(mod_name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        for name, prev in saved.items():
            if prev is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = prev


class TestVeyraUitaFixes(unittest.TestCase):
    def _load_veyra(self):
        qual = types.ModuleType("qualification_uita")
        qual.Blocked = type("Blocked", (Exception,), {})
        qual.data_container = lambda *a, **kw: Path("/nonexistent")
        qual.dump = lambda *a, **kw: None
        qual.gate_summary = lambda *a, **kw: {}
        qual.reply_result = lambda reply, _cmd: reply

        obs = types.ModuleType("veyra_observations")
        obs.SnapshotUnavailable = type("SnapshotUnavailable", (Exception,), {})
        obs.file_stamp = lambda *a, **kw: None
        obs.room_path = lambda *a, **kw: Path("/nonexistent")
        obs.room_snapshot = lambda *a, **kw: None

        ui_sdk = types.ModuleType("ui_sdk")
        ui_sdk.LiveUI = object
        pil = types.ModuleType("PIL")
        pil.Image = types.SimpleNamespace(open=lambda *_a, **_kw: None)

        veyra_path = Path(__file__).parent / "production/suites/veyra-uita-suite.py"
        return load_module_with_stubs(
            "veyra_uita_suite_test",
            veyra_path,
            {"qualification_uita": qual, "veyra_observations": obs, "ui_sdk": ui_sdk, "PIL": pil},
        )

    def test_install_timeout_and_home_poll_cadence(self):
        mod = self._load_veyra()

        recorded_timeouts = {}

        class FakeUI:
            def capabilities(self):
                return {"commands": ["app.install", "app.status", "app.launch", "tree.snapshot"]}

            def device_info(self):
                return {"result": {"driver": {"name": "ios_x86sim"}}}

            def action(self, name, params, timeout=80):
                recorded_timeouts[name] = timeout
                if name == "app.status":
                    installed = "app.install" in recorded_timeouts
                    running = "app.launch" in recorded_timeouts
                    return {"installed": installed, "running": running, "process_ids": [123] if running else []}
                return {"ok": True}

            def inspect(self, **_kw):
                return {
                    "result": {
                        "snapshot_id": "s1",
                        "truncated": False,
                        "nodes": [
                            {"owner_app": mod.APP, "visible": True, "label": "Home", "role": "button", "id": "b1"},
                            {"owner_app": mod.APP, "visible": True, "accessibility_id": "home-search", "role": "button", "id": "b2"},
                        ],
                    }
                }

        seen_calls = []
        orig_until = mod.until

        def spy_until(probe, seconds=45, description="condition", interval=0.35):
            seen_calls.append((seconds, interval, description))
            return orig_until(probe, seconds=seconds, description=description, interval=interval)

        with tempfile.TemporaryDirectory() as tmp:
            args = types.SimpleNamespace(output=Path(tmp), media_recipe=None, device="dev-1",
                                         build_source="ubuntu-option-a", app=Path(tmp), receipt=Path(tmp))
            journey = mod.Journey(args, FakeUI())
            journey.screen = lambda _name: None
            with mock.patch.object(mod, "app_receipt", lambda _a: {}), \
                 mock.patch.object(mod, "until", spy_until):
                journey.install()

        self.assertEqual(recorded_timeouts["app.install"], 230)
        self.assertTrue(any(sec >= 150 and iv >= 1.5 for sec, iv, _ in seen_calls))
        self.assertTrue(any(sec >= 90 and iv >= 1.0 for sec, iv, _ in seen_calls))

    def test_settings_offline_and_recovery_avoid_non_leaf_and_native_button_ids(self):
        # Verify veyra-uita-suite.py never queries SIMAX-omitted container/NativeButton IDs.
        suite_path = Path(__file__).parent / "production/suites/veyra-uita-suite.py"
        src = suite_path.read_text()
        for bad_id in ("settings-list", "podcast-offline-notice", "recovery-restore"):
            self.assertNotIn(f'identifier="{bad_id}"', src)

        mod = self._load_veyra()
        journey = object.__new__(mod.Journey)
        journey.args = types.SimpleNamespace(app=Path("/tmp/Veyra.app"), build_source="ubuntu-option-a")
        journey.observed = []
        swipes = []

        # Simulate SIMAX leaf walk: Settings heading is leaf, no settings-list container id;
        # ToggleSetting settings-offline appears after 1 swipe.
        def fake_tree():
            nodes = [
                {"id": "h-settings", "owner_app": mod.APP, "visible": True, "role": "heading", "label": "Settings"},
            ]
            if len(swipes) >= 1:
                nodes.append({
                    "id": "sw-offline", "owner_app": mod.APP, "visible": True,
                    "role": "switch", "accessibility_id": "settings-offline", "label": "Offline only",
                })
            return {"foreground_app": mod.APP, "truncated": False, "nodes": nodes}

        def fake_command(cmd, params=None, *, timeout=80):
            if cmd == "device.info":
                return {"viewport": {"width": 390, "height": 844}}
            if cmd == "pointer.swipe":
                swipes.append(params)
                return {"ok": True}
            return {"ok": True}

        journey.home = lambda: None
        journey.tap = lambda **_kw: None
        journey.tree = fake_tree
        journey.command = fake_command

        with mock.patch.object(mod.time, "sleep", lambda _s: None):
            journey.settings_target("settings-offline")

        self.assertEqual(len(swipes), 1)

        # Verify recovery() polls Restore last valid backup by native button label/role with >=150s, >=1.5s cadence.
        self.assertIn('self.seen(label="Restore last valid backup", role="button", seconds=150, interval=1.5)', src)
        self.assertIn('self.seen(label="Online sources are unavailable. Your saved library and downloaded audio remain here.")', src)


class TestParlorRunnerFixes(unittest.TestCase):
    def _load_runner(self):
        transport = types.ModuleType("parlor_transport")
        transport.MC_ADDRESSES = {"host": "10.204.1.1", "peer": "10.204.1.2"}
        transport.MC_INTERFACE = "ui-mc"
        transport.WG_INTERFACE = "wg0"
        transport.wireguard_snapshot = lambda: {}
        runner_path = Path(__file__).parents[2] / "scripts/qualification/parlor-multiplayer/parlor-multiplayer-runner.py"
        return load_module_with_stubs("parlor_runner_test", runner_path, {"parlor_transport": transport})

    def test_host_limits_extracts_nested_usage_and_home_frame(self):
        mod = self._load_runner()
        payload = json.dumps({
            "schema": 1,
            "can_boot": False,
            "usage": {
                "mem_available_mb": 4120,
                "load1": 3.45,
                "devices": 2,
                "nproc": 4,
                "slice": {"memory_current": 9876543210, "memory_max": 13958643712},
            },
            "limits": {"max_devices": 2, "device_swap": True},
        }).encode()
        with mock.patch.object(mod, "run", lambda *a, **kw: payload):
            limits = mod.host_limits({})
        self.assertEqual(limits["can_boot"], False)
        self.assertEqual(limits["mem_available_mb"], 4120)
        self.assertEqual(limits["load1"], 3.45)
        self.assertEqual(limits["devices"], 2)
        self.assertEqual(limits["slice_memory_current"], 9876543210)
        self.assertEqual(limits["limit_device_swap"], True)

        frame = mod.parse_wait_home_stdout(b'waiting...\n{"bright":0.01,"dark":0.986,"sat":0.0,"seq":2934}\n')
        self.assertEqual(frame, {"seq": 2934, "dark": 0.986, "bright": 0.01, "sat": 0.0})

    def test_multi_seat_runner_uses_saved_template_restore(self):
        mod = self._load_runner()
        invoked = []
        saved_names = []

        def fake_run(args, *, timeout=60, env=None):
            invoked.append(list(args))
            if args[:3] == ["x86sim", "saved", "list"]:
                name = saved_names[-1]
                # Simulate x86sim devlife::slug 24-char truncation id while preserving exact name.
                return json.dumps({"saved": [{"id": name[:24].strip("-"), "name": name, "home_reached": True}]}).encode()
            return b""

        def fake_subproc_run(args, **_kw):
            invoked.append(list(args))
            if args[:3] == ["x86sim", "saved", "save"]:
                saved_names.append(args[4])
            return types.SimpleNamespace(returncode=0, stdout="saved", stderr="")

        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.object(mod, "run", fake_run), \
             mock.patch.object(mod.subprocess, "run", fake_subproc_run), \
             mock.patch.dict(os.environ, {
                 "GITHUB_RUN_ID": "47618976099", "GITHUB_RUN_ATTEMPT": "1",
                 "IOS_BUILD": "24B8117", "GITHUB_WORKSPACE": tmp,
             }):
            report = {}
            with ExitStack() as stack:
                devices = mod.boot_owned_seats(
                    stack, Path(tmp), {"host": 1, "p2": 2},
                    ("127.0.0.1", 15354), "tok", "127.0.0.1", {}, report,
                )

        self.assertEqual(set(devices.keys()), {"host", "p2"})
        self.assertEqual(len(saved_names), 1)
        self.assertLessEqual(len(saved_names[0]), 24)
        self.assertTrue(any(cmd[:3] == ["x86sim", "saved", "save"] for cmd in invoked))
        self.assertTrue(any(cmd[:3] == ["x86sim", "saved", "restore"] for cmd in invoked))
        self.assertTrue(any(cmd[:3] == ["x86sim", "saved", "delete"] for cmd in invoked))


class TestPassVaultSecurityFinish(unittest.TestCase):
    def _load_passvault(self):
        agent_mod = types.ModuleType("agent")
        agent_mod.ClientError = type("ClientError", (Exception,), {})
        ui_sdk = types.ModuleType("ui_sdk")
        ui_sdk.LiveUI = object
        qual = types.ModuleType("qualification_uita")
        qual.Blocked = type("Blocked", (Exception,), {})
        qual.data_container = lambda *_a, **_kw: None
        qual.dump = lambda *_a, **_kw: None
        qual.gate_summary = lambda *_a, **_kw: {}
        suite_path = Path(__file__).parent / "production/suites/passvault-uita-suite.py"
        return load_module_with_stubs(
            "passvault_suite_test",
            suite_path,
            {"agent": agent_mod, "ui_sdk": ui_sdk, "qualification_uita": qual},
        )

    def test_security_finish_waits_for_argon2_before_scrolling_and_sanitizes_diagnostics(self):
        mod = self._load_passvault()
        clock = [0.0]

        def fake_monotonic():
            clock[0] += 1.0
            return clock[0]

        suite = object.__new__(mod.Suite)
        suite.step = None
        suite.step_diagnostics = {}
        suite.results = {}
        suite.keyboard_transitions = {"master": {}, "confirmation": {}}
        suite.master = "SecretMaster!9"
        suite.wrong = "WrongMaster!9"
        suite.canaries = [suite.master, suite.wrong]

        scrolls = []
        taps = []
        state = {"phase": "confirm", "argon_polls": 0, "scrolls_on_security": 0}

        def fake_tree(*, app_only=True, require_foreground=False):
            if state["phase"] == "confirm":
                return [
                    {"id": "c1", "accessibility_id": "onboard.next", "label": "Create encrypted vault",
                     "enabled": True, "visible": True, "bounds": {"x": 20, "y": 500, "width": 300, "height": 48}},
                ]
            if state["phase"] == "loading":
                state["argon_polls"] += 1
                if state["argon_polls"] >= 8:  # > 35s elapsed while Argon2id runs
                    state["phase"] = "security"
                return [{"id": "s0", "accessibility_id": "auth.loading", "label": "Creating vault",
                         "enabled": True, "visible": True, "bounds": {"x": 20, "y": 200, "width": 200, "height": 40}}]
            if state["phase"] == "security":
                return [
                    {"id": "h1", "accessibility_id": "screen.auth.security-explanation",
                     "label": "How PassVault protects you", "enabled": True, "visible": True,
                     "bounds": {"x": 20, "y": 80, "width": 300, "height": 40}},
                    {"id": "f1", "accessibility_id": "onboard.finish", "label": "Continue",
                     "enabled": True, "visible": state["scrolls_on_security"] >= 2,
                     "bounds": {"x": 20, "y": 780, "width": 300, "height": 48}},
                ]
            return [{"id": "v1", "accessibility_id": "vault.empty", "label": "Add credential",
                     "enabled": True, "visible": True, "bounds": {"x": 20, "y": 300, "width": 200, "height": 44}}]

        def fake_scroll():
            scrolls.append(state["phase"])
            if state["phase"] == "security":
                state["scrolls_on_security"] += 1

        def fake_tap(node):
            taps.append(node["accessibility_id"])
            if node["accessibility_id"] == "onboard.next" and node["label"] == "Create encrypted vault":
                state["phase"] = "loading"
            elif node["accessibility_id"] == "onboard.finish":
                state["phase"] = "vault"

        suite.tree = fake_tree
        suite.scroll = fake_scroll
        suite.tap = fake_tap
        suite.dismiss_if_present = lambda: None
        suite.secure = lambda *_a, **_kw: None
        suite.enter_secret = lambda *_a, **_kw: None

        orig_button = mod.Suite.button

        def fake_button(tag, *labels, **kw):
            if tag == "onboard.next" and labels == ("Get started",):
                return
            if tag == "onboard.next" and labels == ("Continue",):
                return
            return orig_button(suite, tag, *labels, **kw)

        orig_find = mod.Suite.find

        def fake_find(predicate, **kw):
            if suite.step in ("master-continue", "confirmation-mismatch-indicator", "confirmation-create-disabled"):
                return {"id": "stub", "bounds": {"x": 0, "y": 0, "width": 10, "height": 10}}
            return orig_find(suite, predicate, **kw)

        suite.button = fake_button
        suite.find = fake_find

        with mock.patch.object(mod, "sleep", lambda _s: None), \
             mock.patch.object(mod, "monotonic", fake_monotonic):
            suite.onboarding()

        # Zero scrolls during Argon2id loading; exactly 2 scrolls after SecurityExplanationScreen mounted.
        self.assertEqual(scrolls, ["security", "security"])
        self.assertEqual(taps, ["onboard.next", "onboard.finish"])
        self.assertTrue(suite.keyboard_transitions["confirmation"]["vault_reached"])
        # Diagnostics schema must contain only bools/ints (zero canary or UI text).
        for val in suite.step_diagnostics.values():
            self.assertIsInstance(val, (bool, int))
        self.assertNotIn(suite.master, json.dumps(suite.step_diagnostics))


if __name__ == "__main__":
    unittest.main()
