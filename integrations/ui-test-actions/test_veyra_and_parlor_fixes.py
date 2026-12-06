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
    def test_install_timeout_and_home_poll_cadence(self):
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
        mod = load_module_with_stubs(
            "veyra_uita_suite_test",
            veyra_path,
            {"qualification_uita": qual, "veyra_observations": obs, "ui_sdk": ui_sdk, "PIL": pil},
        )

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

        def fake_run(args, *, timeout=60, env=None):
            invoked.append(list(args))
            if args[:3] == ["x86sim", "saved", "list"]:
                return json.dumps({"saved": [{"id": "parlor-base-99-1", "home_reached": True}]}).encode()
            return b""

        def fake_subproc_run(args, **_kw):
            invoked.append(list(args))
            return types.SimpleNamespace(returncode=0, stdout="saved", stderr="")

        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.object(mod, "run", fake_run), \
             mock.patch.object(mod.subprocess, "run", fake_subproc_run), \
             mock.patch.dict(os.environ, {
                 "GITHUB_RUN_ID": "99", "GITHUB_RUN_ATTEMPT": "1",
                 "IOS_BUILD": "24B8117", "GITHUB_WORKSPACE": tmp,
             }):
            report = {}
            with ExitStack() as stack:
                devices = mod.boot_owned_seats(
                    stack, Path(tmp), {"host": 1, "p2": 2},
                    ("127.0.0.1", 15354), "tok", "127.0.0.1", {}, report,
                )

        self.assertEqual(set(devices.keys()), {"host", "p2"})
        self.assertTrue(any(cmd[:3] == ["x86sim", "saved", "save"] for cmd in invoked))
        self.assertTrue(any(cmd[:3] == ["x86sim", "saved", "restore"] for cmd in invoked))
        self.assertTrue(any(cmd[:3] == ["x86sim", "saved", "delete"] for cmd in invoked))


if __name__ == "__main__":
    unittest.main()
