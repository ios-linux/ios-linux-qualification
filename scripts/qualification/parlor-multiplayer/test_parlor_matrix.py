"""Synthetic offline regression for per-match evidence rejection."""
import copy
import importlib.util
from pathlib import Path
import sys
import types
import unittest

from parlor_matrix import validate_game


class MatrixTest(unittest.TestCase):
    def test_receipt(self):
        binding = {"appimage_sha256": "a" * 64}
        topology = "cross-runner-wireguard"
        record = dict(status="passed", binding=binding, game="last-light", topology=topology,
                      devices=2, admitted_seats=2, synchronized_seats=2, away_marker_cleared=True,
                      peer_rejoined=True, terminal_state_verified=True,
                      transport=dict(interface="ui-mc", dtls_rx=2, dtls_tx=3, wg_interface="ui-wg",
                                     wg_handshake=1700000000, wg_rx_bytes=20, wg_tx_bytes=30))
        row = dict(status="passed", roster=[2, 6], runs=[dict(record, session=1),
                   dict(record, session=2, fresh_room_verified=True)])

        def validate(value):
            validate_game(value, "last-light", topology, 2, binding)

        validate(row)
        for key, value in (("binding", {"appimage_sha256": "b" * 64}), ("transport", {}),
                           ("peer_rejoined", False), ("away_marker_cleared", False),
                           ("fresh_room_verified", False), ("synchronized_seats", 1)):
            with self.subTest(key=key):
                bad = copy.deepcopy(row)
                bad["runs"][1][key] = value
                with self.assertRaises((ValueError, KeyError)):
                    validate(bad)
        for key, value in (("interface", "ui-wg"), ("wg_interface", "ui-mc"),
                           ("wg_handshake", 0), ("wg_rx_bytes", 0), ("wg_tx_bytes", True),
                           ("dtls_rx", 0), ("dtls_tx", 0)):
            with self.subTest(transport_field=key):
                bad = copy.deepcopy(row)
                bad["runs"][1]["transport"][key] = value
                with self.assertRaises(ValueError):
                    validate(bad)

        solo = copy.deepcopy(row)
        for match in solo["runs"]:
            match.update(topology="same-runner", transport=dict(interface="lo", dtls_rx=2, dtls_tx=3))
        validate_game(solo, "last-light", "same-runner", 2, binding)

    def test_ios_x86sim_text_fields_expose_editable_property_for_compact_refs(self):
        repo_root = Path(__file__).resolve().parents[3]
        driver_path = repo_root / "integrations" / "ui-test-actions" / "ios_x86sim.py"
        had_contract = "contract" in sys.modules
        prior_contract = sys.modules.get("contract")
        if not had_contract:
            stub = types.ModuleType("contract")
            stub.CommandError = RuntimeError
            sys.modules["contract"] = stub
        try:
            spec = importlib.util.spec_from_file_location("ios_x86sim_test", driver_path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        finally:
            if not had_contract:
                sys.modules.pop("contract", None)
            elif prior_contract is not None:
                sys.modules["contract"] = prior_contract

        driver = object.__new__(module.X86Sim)
        driver.app_ids = frozenset({"me.parlor.ios.debug"})
        driver.secure_field_ids = frozenset()
        driver.native_secure_focus = False
        driver.native_details = False
        driver.disable_ocr = True
        driver._snapshot = lambda native_details=False, timeout=30: {
            "front": ["me.parlor.ios.debug"],
            "elements": [
                {"ref": "e1", "role": "textfield", "label": "Your name", "value": "",
                 "frame": [20, 220, 350, 56], "enabled": True, "focused": False, "app": "me.parlor.ios.debug"},
                {"ref": "e2", "role": "securefield", "label": "Secret", "value": "x",
                 "frame": [20, 290, 350, 56], "enabled": True, "focused": True, "app": "me.parlor.ios.debug"},
                {"ref": "e3", "role": "key", "label": "Done",
                 "frame": [300, 760, 80, 44], "enabled": True, "app": "com.apple.InputUI"},
                {"ref": "e4", "role": "adjustable", "label": "Volume",
                 "frame": [20, 360, 350, 40], "enabled": True, "app": "me.parlor.ios.debug"},
                {"ref": "e5", "role": "button", "label": "Continue to Table",
                 "frame": [20, 740, 350, 52], "enabled": False, "app": "me.parlor.ios.debug"},
            ],
        }
        tree = driver._tree({"scope": "all"})
        by_id = {n["id"]: n for n in tree["nodes"]}
        self.assertEqual(by_id["e1"]["role"], "textfield")
        self.assertTrue(by_id["e1"].get("properties", {}).get("editable"))
        self.assertEqual(by_id["e2"]["role"], "textfield")
        self.assertEqual(by_id["e2"]["label"], "Secure field")
        self.assertEqual(by_id["e2"]["value"], "")
        self.assertTrue(by_id["e2"]["password"])
        self.assertTrue(by_id["e2"].get("properties", {}).get("editable"))
        self.assertTrue(by_id["e2"].get("properties", {}).get("password"))
        self.assertTrue(by_id["e2"].get("properties", {}).get("focused"))
        self.assertTrue(by_id["e3"].get("properties", {}).get("clickable"))
        self.assertTrue(by_id["e4"].get("properties", {}).get("adjustable"))
        self.assertFalse(by_id["e5"]["enabled"])


if __name__ == "__main__":
    unittest.main()
