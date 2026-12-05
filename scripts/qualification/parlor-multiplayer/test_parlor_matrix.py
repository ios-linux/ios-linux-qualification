"""Synthetic offline regression for per-match evidence rejection."""
import copy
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


if __name__ == "__main__":
    unittest.main()
