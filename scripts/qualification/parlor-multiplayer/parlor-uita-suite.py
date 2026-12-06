#!/usr/bin/env python3
"""Draft coordinator for real Parlor devices backed by ui-test-actions."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from parlor_transport import during_play
import threading
import time
import traceback


SOURCE = "719926cb872267b2f7be3c07d2da12114bef465f"
UI_ACTIONS_PIN = "bdb80c8cb288f839b4ca06f45271f320b7fff1f4"
BUNDLE = "me.parlor.ios.debug"
REQUIRED_COMMANDS = {
    "device.info", "tree.snapshot", "element.click", "pointer.swipe",
    "pointer.long_press", "text.replace", "app.install", "app.launch",
    "app.status", "app.terminate",
}
RANGES = {
    "mafia": (5, 16), "last-light": (2, 6), "whodunit": (6, 6),
    "word-impostor": (3, 12), "egyptian-dominoes": (2, 4), "ghamza": (3, 12),
}
EXITS = {
    "last-light": r"Leave table|Leave match|Back to (?:games|the library)|Return to (?:games|home)",
    "mafia": r"Back to (?:games|the library)|Home|Return to (?:games|home)",
    "whodunit": r"Back to the Library|Back to games|Home",
    "word-impostor": r"Leave circle|Leave|Back to games",
    "egyptian-dominoes": r"Leave table|Leave|Back to games",
    "ghamza": r"Leave circle|Leave|Back to games",
}


class Blocked(RuntimeError):
    pass


def binding():
    return {name.lower(): os.environ[name] for name in (
        "PRODUCER_SHA", "PRODUCER_RUN_ID", "PARLOR_APP_SHA256", "CI_IMAGE",
        "APPIMAGE_SHA256", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_SHA")}


def ci_only():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise SystemExit("Run this qualification in GitHub Actions.")


def dump(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n")
    temporary.replace(path)


def parallel(items, operation):
    with ThreadPoolExecutor(max_workers=len(items)) as executor:
        return list(executor.map(operation, items))


def sessions(group, topology, names, seat_type):
    ids = set()
    devices = []
    # Compare real serials in addition to the controller's own session IDs.
    for index, lane in enumerate(names, 1):
        ui = group.device(lane)
        if topology == "cross-runner-wireguard" and ui.client.origin.startswith(("http://127.", "http://localhost", "http://[::1]")):
            raise Blocked("Distributed coordinator needs reachable endpoints")
        identity = ui.identify()
        result = ui.device_info()
        if not result["ok"]:
            raise Blocked("Device identity unavailable")
        data = result["result"]
        platform = data.get("platform", identity.get("target"))
        device_id = data.get("device_id")
        if platform != "ios" or not device_id or identity["id"] in ids:
            raise Blocked("Expected a distinct iOS session and guest per seat")
        missing = sorted(REQUIRED_COMMANDS - set(ui.capabilities()["commands"]))
        if missing:
            raise Blocked("Required controller commands unavailable: " + ", ".join(missing))
        ids.add(identity["id"])
        device = seat_type(ui, platform, BUNDLE, f"QA Seat {index}", None)
        device.simulator_id = device_id
        devices.append((device_id, device))
    if len({device_id for device_id, _ in devices}) != len(devices):
        raise Blocked("Multiple sessions resolve to the same device ID")
    return [device for _, device in devices]


# LastLightConnectionRecovery renders "Waiting for <player> to return. The game is paused."
# (table_recovery_player_format), whereas upstream scenarios.AWAY only matches "to reconnect".
AWAY_EXTENSION = r"Waiting for .+ to return(?:\..*)?"


def combined_away_pattern(base_pattern):
    return rf"{base_pattern}|{AWAY_EXTENSION}"


DISMISS_IOS_KEYS = r"Done|Hide keyboard|Dismiss|Return|Go|تم|إخفاء لوحة المفاتيح"


def dismiss_ios_keyboard(seat, matching_fn, actionable_fn, *, timeout=2.0, poll_interval=0.4):
    # Device._dismiss_ios_keyboard scans format="full" (which carries no pinned_ref);
    # scan compact scope="all" briefly so cold-starting com.apple.InputUI keys can
    # be tapped safely without falling back to HID Escape.
    try:
        cutoff = int(seat._viewport()["height"] * 0.45)
    except Exception:
        cutoff = 0
    deadline = time.monotonic() + max(0.0, timeout)
    while True:
        for node in matching_fn(seat.tree("compact", scope="all")["nodes"], DISMISS_IOS_KEYS):
            bounds = seat._node_bounds(node)
            if actionable_fn(node) and bounds and bounds.get("y", 0) >= cutoff:
                seat.click_node(node)
                return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(poll_interval)


def recover(host, peer, wait_marker, lobbies, away, record=None):
    def mark(step):
        if record is not None:
            record["subphase"] = step

    mark("pre-away")
    host.absent_until_stable(away)
    mark("peer-terminate")
    old_pid = peer.tag()
    peer.action("app.terminate", id=peer.app_id)
    if not old_pid or peer.action("app.status", id=peer.app_id)["running"]:
        raise RuntimeError("Peer did not terminate")
    mark("host-away")
    host.wait(away, scroll=3, timeout=45)
    mark("peer-relaunch")
    peer.action("app.launch", id=peer.app_id)
    peer.ready()
    if not peer.tag() or peer.tag() == old_pid:
        raise RuntimeError("Peer did not start a new process")
    mark("peer-rejoin")
    deadline = time.monotonic() + 75
    while time.monotonic() < deadline:
        if peer.find(wait_marker):
            break
        # On iOS, fresh launches start P2pPermissionGate at PermissionStatus.Unknown, so
        # ResumeMultiplayer always enters P2pPermissionRationaleScreen ("Continue") before
        # ResumePeer. Never break on REJOIN; keep tapping REJOIN / NETWORK_CONTINUE /
        # NATIVE_ALLOW until the active match wait_marker appears.
        if (
            peer.maybe(lobbies.REJOIN)
            or peer.maybe(lobbies.NETWORK_CONTINUE)
            or peer.maybe(lobbies.NATIVE_ALLOW)
        ):
            continue
        time.sleep(0.3)
    mark("peer-marker")
    peer.wait(wait_marker, scroll=4, timeout=35)
    mark("peer-covered")
    lobbies.assert_covered([peer])
    mark("host-away-clear")
    host.absent_until_stable(away)
    if record is not None:
        record.pop("subphase", None)


def _ax_diag(snap, app_id):
    # Strictly sanitized AX metadata (booleans, capped counts, allowlisted reason only).
    everything = snap.get("nodes") or []
    perf = snap.get("performance") if isinstance(snap.get("performance"), dict) else {}
    raw_reason = str(perf.get("x86sim_incomplete_reason") or "")
    allowed_reasons = {"fg_timeout", "fg_unavailable", "busy", "connect_unavailable"}
    fg = snap.get("foreground_app")
    return {
        "foreground_app_is_target": fg == app_id,
        "foreground_app_is_springboard": fg == "com.apple.springboard",
        "x86sim_foreground_incomplete": bool(perf.get("x86sim_foreground_incomplete")),
        "x86sim_incomplete_reason": raw_reason if raw_reason in allowed_reasons else "",
        "x86sim_busy_count": int(perf.get("x86sim_busy_count") or 0),
        "total_nodes": min(len(everything), 500),
    }


def ensure_foreground(seat, *, timeout_ms=30000):
    # If a running seat lost foreground to SpringBoard while waiting on a slower peer runner
    # (triggering ContentView's scenePhase != .active privacy shield -> app_nodes == 0), restore
    # foreground in place without restarting or changing PID.
    try:
        snap = seat.tree("full", scope="all")
    except Exception:
        return False
    everything = snap.get("nodes") or []
    app_nodes = sum(
        1 for node in everything
        if node.get("owner_app") == seat.app_id and node.get("visible") is not False
    )
    perf = snap.get("performance") if isinstance(snap.get("performance"), dict) else {}
    if (
        app_nodes == 0
        and snap.get("foreground_app") != seat.app_id
        and not perf.get("x86sim_foreground_incomplete")
    ):
        if seat.tag():
            for attempt in range(2):
                try:
                    seat.action("app.foreground", id=seat.app_id, wait_ready=True, timeout_ms=timeout_ms)
                    return True
                except Exception as err:
                    if attempt == 0 and getattr(err, "status", None) in (503, 504):
                        time.sleep(0.5)
                        continue
                    raise
        else:
            seat.action("app.launch", id=seat.app_id)
            seat.ready()
            return True
    return False


def admit_peer(host, peer, game, code, lobbies):
    """Join peer into host's room with suspended-peer catalog retry and verified Approve tap retry."""
    for catalog_attempt in range(2):
        try:
            lobbies.catalog(peer, game)
            break
        except Exception:
            if catalog_attempt == 0 and ensure_foreground(peer):
                continue
            raise
    peer.press(
        rf"{lobbies.folded_label('Join a room')}|{lobbies.folded_label('Join with a code')}|Enter the host's room code to join their table\.",
        scroll=4,
    )
    lobbies.permission_and_name(peer, False)
    peer.field("Room code", code)
    peer.press(r"Find the room|Connect to the host using the entered room code\.", scroll=3)
    lobbies.wait_network(peer, lobbies.PENDING, timeout=40)
    requested = rf"{peer.name} wants to join|Approve {peer.name}(?: to join this room\.)?"
    approve_re = rf"Approve {peer.name}(?: to join this room\.)?|Approve"
    host.wait(requested, scroll=6)
    for attempt in range(3):
        if attempt == 0 or host.find(approve_re, enabled=True):
            host.press(approve_re, scroll=5)
        deadline = time.monotonic() + (6.0 if attempt < 2 else 30.0)
        while time.monotonic() < deadline:
            if peer.find(lobbies.WAIT_START):
                return
            time.sleep(0.5)
    peer.wait(lobbies.WAIT_START, scroll=3)


def reconnect_state(host, peer, wait_marker, away, lobbies):
    # Booleans and capped counts only; hidden roles, player names, and room codes stay private.
    try:
        host_snap = host.tree("full", scope="all")
        peer_snap = peer.tree("full", scope="all")
        host_all = host_snap["nodes"]
        peer_all = peer_snap["nodes"]
        host_nodes = [n for n in host_all if n.get("owner_app") == host.app_id and n.get("visible") is not False]
        peer_nodes = [n for n in peer_all if n.get("owner_app") == peer.app_id and n.get("visible") is not False]
        return {
            "host_away_visible": bool(lobbies.matching(host_nodes, away)),
            "host_marker_visible": bool(lobbies.matching(host_nodes, wait_marker)),
            "peer_marker_visible": bool(lobbies.matching(peer_nodes, wait_marker)),
            "peer_rejoin_visible": bool(lobbies.matching(peer_nodes, lobbies.REJOIN)),
            "peer_reconnecting_visible": bool(lobbies.matching(
                peer_nodes, r"Reconnecting safely|Reconnecting to .+|Checking saved games and resumable sessions(?:\u2026|\.\.\.)"
            )),
            "peer_recovery_unavailable_visible": bool(lobbies.matching(
                peer_nodes, r"Some recovery information is unavailable\.|RECOVERY UNAVAILABLE"
            )),
            "peer_network_rationale_visible": bool(lobbies.matching(peer_nodes, lobbies.NETWORK_CONTINUE)),
            "peer_permission_prompt_visible": bool(lobbies.matching(peer_all, lobbies.NATIVE_ALLOW)),
            "host_app_nodes": min(len(host_nodes), 500),
            "peer_app_nodes": min(len(peer_nodes), 500),
            "host_ax": _ax_diag(host_snap, host.app_id),
            "peer_ax": _ax_diag(peer_snap, peer.app_id),
        }
    except Exception:
        return "unavailable"


def leave(devices, game):
    # Restart is also the recovery action if there is no semantic exit exposed
    # after terminal. Each new run checks that the previous room code changed.
    for device in reversed(devices):
        if device.maybe(EXITS[game]):
            device.maybe(r"Leave table|Leave circle|Leave room|End room")
    parallel(devices, lambda device: device.restart())


def open_host_room(host, game, record, lobbies):
    # The steps of lobbies.open_host at the pinned SOURCE, then code_on. Each step gets a
    # fixed label so a failure report names the step without the journey's UI text.
    if ensure_foreground(host):
        record["host_foreground_recovered"] = True
    record["subphase"] = "catalog"
    lobbies.catalog(host, game)
    record["subphase"] = "host-choice"
    host.press(rf"{lobbies.folded_label('Host a room')}|Open a room and show a code your friends can join\.", scroll=4)
    record["subphase"] = "network-and-name"
    lobbies.permission_and_name(host, True)
    if game.id == "whodunit":
        record["subphase"] = "story-choice"
        host.press(r"Continue with this story|Continue with .+\.", scroll=5)
        host.press(lobbies.CLASSIC_VOTE, scroll=3)
    record["subphase"] = "room-open"
    lobbies.wait_network(host, lobbies.opened(game), timeout=50)
    record["subphase"] = "room-code"
    return lobbies.code_on(host)


def host_room_state(host, game, lobbies):
    # Booleans and a capped count only. Labels, names and room codes stay private.
    try:
        snap = host.tree("full", scope="all")
        everything = snap["nodes"]
        nodes = [node for node in everything
                 if node.get("owner_app") == host.app_id and node.get("visible") is not False]
        codes = {label for node in nodes for label in lobbies.labels(node)
                 if re.fullmatch(lobbies.ROOM_CODE, label)}
        game_title = getattr(game, "title", None)
        return {
            "lobby_visible": bool(lobbies.matching(nodes, lobbies.opened(game))),
            "opening_visible": bool(lobbies.matching(nodes, r"Opening room(?:\u2026|\.\.\.)")),
            "open_error_visible": bool(lobbies.matching(nodes, "Could not open room")),
            "name_form_visible": bool(lobbies.matching(nodes, "Your name")),
            "network_rationale_visible": bool(lobbies.matching(nodes, lobbies.NETWORK_CONTINUE)),
            "permission_prompt_visible": bool(lobbies.matching(everything, lobbies.NATIVE_ALLOW)),
            "keyboard_visible": any(node.get("role") == "key" and node.get("visible") is not False for node in everything),
            "setup_visible": bool(lobbies.matching(nodes, "GAME SETUP")),
            "home_visible": bool(lobbies.matching(nodes, re.escape(game_title))) if game_title else False,
            "app_nodes": min(len(nodes), 500),
            "code_candidates": min(len(codes), 2),
            **_ax_diag(snap, host.app_id),
        }
    except Exception:
        return "unavailable"


def resolve_host_pid_from_status(status, guest_pid):
    if (not isinstance(status, dict) or status.get("running") is not True
            or type(guest_pid) is not int or guest_pid <= 0):
        raise RuntimeError("App status did not identify the Parlor process")
    pids = status.get("process_ids")
    host_pids = status.get("host_pids")
    if (isinstance(pids, list) and isinstance(host_pids, list)
            and len(pids) == len(host_pids) == 1 and pids[0] == guest_pid
            and type(host_pids[0]) is int and host_pids[0] > 0):
        return host_pids[0]
    raise RuntimeError("App status did not return a matching host PID for Parlor")


ALLOWED_TRACE_FILES = frozenset({
    "parlor-uita-suite.py", "lobbies.py", "scenarios.py", "matches.py", "ui_driver.py",
})


def sanitized_error_frames(error):
    """Return fixed code-location frames (no UI text, codes, or hidden-role values)."""
    tb = getattr(error, "__traceback__", None)
    if tb is None:
        return []
    frames = []
    for frame in traceback.extract_tb(tb):
        name = Path(frame.filename).name
        if name in ALLOWED_TRACE_FILES:
            frames.append(f"{name}:{frame.name}:{frame.lineno}")
    return frames[-6:]


def admission_state(devices, lobbies):
    """Sanitized UITA-only AX snapshot across host and peers when admission fails."""
    pending_re = getattr(
        lobbies, "PENDING",
        r"Waiting for approval(?: from .+)?|Your request was sent to the host\.",
    )
    wait_start_re = getattr(
        lobbies, "WAIT_START",
        r"Waiting for the host to start.*|The host is configuring the game",
    )
    out = {}
    for index, device in enumerate(devices, 1):
        try:
            snap = device.tree("full", scope="all")
            everything = snap.get("nodes", [])
            nodes = [node for node in everything if node.get("owner_app") == device.app_id and node.get("visible") is not False]
            out[f"seat_{index}"] = {
                "app_nodes": min(len(nodes), 500),
                "network_rationale_visible": bool(lobbies.matching(nodes, lobbies.NETWORK_CONTINUE)),
                "native_allow_visible": bool(lobbies.matching(everything, lobbies.NATIVE_ALLOW)),
                "join_visible": bool(lobbies.matching(nodes, r"Join(?: room| game)?")),
                "connecting_visible": bool(lobbies.matching(nodes, r"Connecting to (?:room .+|the room…)")),
                "waiting_approval_visible": bool(lobbies.matching(nodes, pending_re)),
                "wait_start_visible": bool(lobbies.matching(nodes, wait_start_re)),
                "approve_visible": bool(lobbies.matching(nodes, r"Approve|Accept")),
                "error_visible": bool(lobbies.matching(nodes, r"Could not (?:join|open) room")),
                "setup_visible": bool(lobbies.matching(nodes, r"GAME SETUP")),
                **_ax_diag(snap, device.app_id),
            }
        except Exception:
            out[f"seat_{index}"] = "unavailable"
    return out


def play_state(devices, lobbies, away_pattern):
    """Sanitized UITA-only AX snapshot across seats when match play/terminal comparison fails."""
    out = {}
    for index, device in enumerate(devices, 1):
        try:
            snap = device.tree("full", scope="all")
            everything = snap.get("nodes", [])
            nodes = [node for node in everything if node.get("owner_app") == device.app_id and node.get("visible") is not False]
            out[f"seat_{index}"] = {
                "app_nodes": min(len(nodes), 500),
                "away_visible": bool(lobbies.matching(nodes, away_pattern)),
                "leave_visible": bool(lobbies.matching(nodes, r"Leave(?: table| match| session| circle)?|Back to (?:games|the library)|Home")),
                "play_again_visible": bool(lobbies.matching(nodes, r"Play again|New game|Rematch")),
                "round_result_visible": bool(lobbies.matching(nodes, r"The claim was true\.|Bluff caught\.")),
                "next_round_visible": bool(lobbies.matching(nodes, r"Next round")),
                "waiting_host_visible": bool(lobbies.matching(nodes, r"Waiting for the host")),
                "your_turn_visible": bool(lobbies.matching(nodes, r"Your turn|One hand left\.")),
                "terminal_visible": bool(lobbies.matching(
                    nodes,
                    r"LAST LIGHT STANDING|Table champions|The secret is out|All rounds complete|"
                    r"Behind the words|Party champions:|Mafia wins|Town wins",
                )),
                **_ax_diag(snap, device.app_id),
            }
        except Exception:
            out[f"seat_{index}"] = "unavailable"
    return out


ROUND_RESULT_MARKERS = r"Next round|The claim was true\.|Bluff caught\."


def install_parlor_match_adapters(matches_mod, *, idle_timeout=75):
    """Patch pinned matches.py runtime helpers for Lavapipe timing and scrollable iPhone screens."""
    def drive_with_diagnostics(devices, terminal, move, budget=180):
        count = 0
        idle = time.monotonic() + idle_timeout
        while count < budget and time.monotonic() < idle:
            if devices[0].find(terminal):
                return
            if move():
                count += 1
                idle = time.monotonic() + idle_timeout
            else:
                time.sleep(0.3)
        reason = "budget" if count >= budget else "idle"
        raise AssertionError(
            f"Game did not reach its expected terminal UI (reason={reason}, moves={count}/{budget})"
        )

    def last_light_scrolled(devices):
        host = devices[0]

        def move():
            # RoundResultScreen puts ChallengeResult + FuseResult above DeckButton("Next round")
            # inside a verticalScroll column; use press(..., scroll=6) so bottom-clipped buttons
            # scroll into the safe band before tapping instead of unscrolled host.maybe().
            if host.find(ROUND_RESULT_MARKERS):
                host.press("Next round", scroll=6)
                return True
            for device in devices:
                if not device.find(r"Your turn|One hand left\."):
                    continue
                if device.find(r"Challenge .+", enabled=True):
                    device.press(r"Challenge .+", scroll=4)
                    return True
                if device.find("Show hand", enabled=True):
                    device.press("Show hand", scroll=4)
                    deadline = time.monotonic() + 8.0
                    while time.monotonic() < deadline and not device.find("Hide hand"):
                        time.sleep(0.4)
                if not device.find("Hide hand"):
                    continue
                for other in devices:
                    if other is not device:
                        other.assert_absent(matches_mod.LAST_LIGHT_CARD)
                if device.find(matches_mod.LAST_LIGHT_CARD, enabled=True):
                    device.press(matches_mod.LAST_LIGHT_CARD, scroll=4)
                    device.press(r"Play 1 card", scroll=4)
                    device.maybe("Hide hand")
                    return True
            return False

        matches_mod.drive(devices, "LAST LIGHT STANDING", move)
        matches_mod.public_result(devices, "LAST LIGHT STANDING", r".+ wins\.")

    matches_mod.drive = drive_with_diagnostics
    matches_mod.last_light = last_light_scrolled
    return matches_mod


def run_game(devices, game, record, prior_code, args, lobbies, scenarios):
    host = devices[0]
    record["phase"] = "host-code"
    code = open_host_room(host, game, record, lobbies)
    if prior_code is not None and code == prior_code:
        # Room codes are short and random. A collision here is inconclusive.
        raise Blocked("Fresh-room check needs another room code")
    if prior_code is not None:
        record["fresh_room_verified"] = True
    if args.verify_qr:
        record["subphase"] = "invitation"
        lobbies.invitation(host, code, game)
    record.pop("subphase", None)
    record["phase"] = "admission"
    for peer_index, peer in enumerate(devices[1:], 2):
        record["subphase"] = f"seat-{peer_index}-fg"
        ensure_foreground(peer)
        record["subphase"] = f"seat-{peer_index}-join"
        admit_peer(host, peer, game, code, lobbies)
    record["subphase"] = "assert-covered"
    lobbies.assert_covered(devices)
    record.pop("subphase", None)
    record["admitted_seats"] = len(devices)

    # Explicit rule fixtures for reproducible, bounded matches. Teams are also
    # exercised on the four-peer Dominoes repeat.
    if game.id == "ghamza":
        host.press("1 life", scroll=6)
        host.press("1 round", scroll=6)
    if game.id == "word-impostor":
        host.press("1 round", scroll=6)
    if game.id == "egyptian-dominoes":
        host.press("51 points", scroll=6)
        if len(devices) == 4 and prior_code is not None:
            host.press("Teams", scroll=6)
    host.press(lobbies.start_button(game, len(devices)), scroll=6)
    marker = scenarios.STARTED[game.id]
    parallel(devices, lambda device: device.wait(marker, scroll=4))
    record["phase"] = "peer-reconnect"
    with during_play(host, devices[1], args.topology) as transport:
        recover(host, devices[1], marker, lobbies, combined_away_pattern(scenarios.AWAY), record=record)
        record["away_marker_cleared"] = True
        record["peer_rejoined"] = True
        record["phase"] = "play-and-compare-terminal-state"
        transport.begin_play()
        scenarios.play(devices, game, args.source)
    record["transport"] = transport.result
    record["synchronized_seats"] = len(devices)
    record["terminal_state_verified"] = True
    record["phase"] = "close-room"
    leave(devices, game.id)
    record["status"] = "passed"
    return code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--devices", required=True, type=Path)
    parser.add_argument("--source", type=Path, default=Path(".deps/parlor"))
    parser.add_argument("--client-dir", type=Path, default=Path(os.environ.get(
        "UITA_ROOT", Path(".deps/ui-test-actions"))))
    parser.add_argument("--topology", required=True, choices=["same-runner", "cross-runner-wireguard"])
    parser.add_argument("--game", choices=[*RANGES, "all"], default="all")
    parser.add_argument("--verify-qr", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    ci_only()
    if subprocess.check_output(["git", "-C", str(args.source), "rev-parse", "HEAD"], text=True).strip() != SOURCE:
        parser.error("Parlor source does not match the pinned journey revision")
    controller_rev = subprocess.check_output(
        ["git", "-C", str(args.client_dir), "rev-parse", "HEAD"], text=True).strip()
    if controller_rev != UI_ACTIONS_PIN:
        parser.error("Use the same pinned ui-test-actions revision as the x86Sim controllers")
    sys.path.insert(0, str(args.client_dir.resolve()))
    from ui_sdk import SessionGroup

    sys.path.insert(0, str(args.source / "scripts/verification/installed-suite"))
    import lobbies
    import matches
    import scenarios
    from ui_driver import Device, actionable, matching

    install_parlor_match_adapters(matches)

    class Seat(Device):
        # The x86Sim backend exposes an explicit PID list and independent status,
        # AX and launch operations. Use them to implement the existing journey
        # driver's readiness and restart interface.
        def tag(self):
            pids = self.action("app.status", id=self.app_id)["process_ids"]
            return pids[0] if len(pids) == 1 else None

        def linux_pid(self, guest_pid):
            status = self.action("app.status", id=self.app_id)
            return resolve_host_pid_from_status(status, guest_pid)

        def ready(self):
            from agent import ClientError

            deadline = time.monotonic() + 90
            while time.monotonic() < deadline:
                try:
                    snap = self.tree("full", scope="active")
                    fg = snap.get("foreground_app")
                    perf = snap.get("performance") if isinstance(snap.get("performance"), dict) else {}
                    if (
                        self.tag()
                        and (fg is None or fg == self.app_id)
                        and not perf.get("x86sim_foreground_incomplete")
                        and any(
                            node.get("owner_app") == self.app_id and node.get("visible", False)
                            for node in snap["nodes"]
                        )
                    ):
                        self.ui.screenshot()  # Establish the capture geometry for UITA swipes.
                        return
                except ClientError as error:
                    if not error.retryable:
                        raise
                time.sleep(0.5)
            raise Blocked("App did not expose its visible native accessibility tree")

        def restart(self):
            before = self.tag()
            self.action("app.terminate", id=self.app_id)
            if not before or self.action("app.status", id=self.app_id)["running"]:
                raise RuntimeError("App did not stop before restart")
            self.action("app.launch", id=self.app_id)
            self.ready()
            after = self.tag()
            if not after or before == after:
                raise RuntimeError("App restart did not change process identity")
            return before, after

        def _dismiss_ios_keyboard(self):
            dismiss_ios_keyboard(self, matching, actionable)

        def scroll(self, direction):
            # Slower drag + 450ms settle prevents Compose verticalScroll deceleration from
            # absorbing the immediately following Approve/action HID tap on Lavapipe runners.
            view = self._viewport()
            x = int(view["width"] * 0.5)
            if direction in {"left", "right"}:
                left, right = int(view["width"] * 0.25), int(view["width"] * 0.75)
                start, end = (right, left) if direction == "right" else (left, right)
                y = int(view["height"] * 0.62)
                self.action("pointer.swipe", x=start, y=y, end_x=end, end_y=y,
                            duration_ms=520, settle=self._settle())
                if self.platform == "ios":
                    time.sleep(0.45)
                return
            phase = getattr(self, "_scroll_phase", 0)
            self._scroll_phase = phase + 1
            top_frac, bottom_frac = (0.22, 0.56) if phase % 2 == 0 else (0.30, 0.64)
            top, bottom = int(view["height"] * top_frac), int(view["height"] * bottom_frac)
            start, end = (bottom, top) if direction == "down" else (top, bottom)
            self.action("pointer.swipe", x=x, y=start, end_x=x, end_y=end,
                        duration_ms=650, settle=self._settle())
            time.sleep(0.45 if self.platform == "ios" else 0.18)

        def tree(self, fmt="compact", scope="active"):
            deadline = time.monotonic() + 18
            while True:
                try:
                    return super().tree(fmt, scope=scope)
                except Exception as error:
                    if getattr(error, "status", None) not in (503, 504) or time.monotonic() >= deadline:
                        raise
                    time.sleep(0.4)

        def field(self, pattern, text, *, clear=False, scroll=4, dismiss=True):
            # Target the located plain field by pinned_ref so ios_x86sim.replace_text
            # focuses it, polls for native SIMAX focus, clears/replaces text, and
            # verifies both AX and SIMAX values without a post-click focus race.
            for attempt in range(4):
                node = self.wait(pattern, enabled=True, scroll=scroll)
                try:
                    result = super().action(
                        "text.replace",
                        ref=node["pinned_ref"],
                        text=text,
                        method="native",
                        verify_text=True,
                        settle=self._settle(),
                    )
                    if not result.get("verified"):
                        raise RuntimeError("Text replacement was not verified")
                    break
                except Exception as error:
                    status = getattr(error, "status", None)
                    code = getattr(error, "code", None)
                    payload = getattr(error, "payload", None)
                    err_details = (
                        payload.get("error", {}).get("details", {})
                        if isinstance(payload, dict) and isinstance(payload.get("error"), dict)
                        else {}
                    )
                    reason = str(err_details.get("backend_reason") or "")
                    if attempt < 3 and (
                        status in (422, 503, 504)
                        or (status == 409 and code == "stale_snapshot")
                        or (isinstance(error, RuntimeError) and str(error) == "Text replacement was not verified")
                    ):
                        # Accept any late asynchronous Local Network SpringBoard prompt and
                        # restore foreground if SpringBoard stole focus mid-input.
                        try:
                            full = self.tree("compact", scope="all")
                            sb_allow = [
                                n for n in full.get("nodes", [])
                                if n.get("owner_app") == "com.apple.springboard"
                                and n.get("visible") is not False
                                and n.get("enabled", True)
                                and re.fullmatch(r"(?i)allow|ok", str(n.get("label") or "").strip())
                            ]
                            if sb_allow:
                                self.click_node(sb_allow[0])
                                time.sleep(0.6)
                            elif full.get("foreground_app") not in (None, "", self.app_id):
                                ensure_foreground(self)
                        except Exception:
                            pass
                        if code == "element_not_actionable" and scroll > 0:
                            self.scroll("down")
                        time.sleep(0.8 if "r_not_keyinput" in reason else 0.5)
                        continue
                    raise
            time.sleep(0.35)
            if not self.maybe("Allow Paste"):
                time.sleep(0.35)
                self.maybe("Allow Paste")
            if dismiss:
                self._dismiss_ios_keyboard()

        def action(self, name, **params):
            # Parlor uses text.insert for complete names and room codes. Its
            # x86Sim form uses verified replacement on the focused plain field.
            if name == "text.insert":
                params.pop("replace", None)
                result = super().action("text.replace", method="native", verify_text=True, **params)
                if not result.get("verified"):
                    raise RuntimeError("Text replacement was not verified")
                return result
            if name == "app.install":
                reply = self.ui.action(name, params, timeout=230)
                if not reply["ok"]:
                    raise RuntimeError("Parlor installation failed")
                return reply["result"]
            if name == "app.terminate":
                reply = self.ui.action(name, params, timeout=80)
                if not reply["ok"]:
                    raise RuntimeError("Parlor termination failed")
                return reply["result"]
            return super().action(name, **params)

    names = list(json.loads(args.devices.read_text()))
    count = len(names)
    expected = ["host", *(f"p{i}" for i in range(2, count + 1))]
    allowed_counts = {2, 3, 4, 6}
    if args.topology == "cross-runner-wireguard":
        allowed_counts.add(8)
    if count not in allowed_counts or set(names) != set(expected):
        parser.error("Expected host plus p2 through pN for N = 2, 3, 4 or 6 (or 8 across runners)")
    args.out.mkdir(parents=True, exist_ok=False)
    report = {"source": SOURCE, "uita": UI_ACTIONS_PIN, "topology": args.topology, "devices": count, "games": {}}
    for game, (low, high) in RANGES.items():
        if args.game in {"all", game}:
            status = "unrun" if low <= count <= high else "unsupported-roster"
            report["games"][game] = {"status": status, "roster": [low, high], "runs": []}
    if not any(row["status"] == "unrun" for row in report["games"].values()):
        dump(args.out / "report.json", report)
        return 1
    group = SessionGroup.open(args.devices)
    done = threading.Event()
    heartbeat_lost = threading.Event()

    def renew():
        while not done.wait(4):
            try:
                parallel(expected, lambda lane: group.device(lane).heartbeat())
            except Exception:
                heartbeat_lost.set()
                return

    heartbeat = threading.Thread(target=renew, daemon=True)
    heartbeat.start()
    try:
        devices = sessions(group, args.topology, expected, Seat)

        def prepare(device):
            device.action("app.install", id=device.app_id)
            if not device.action("app.status", id=device.app_id)["installed"]:
                raise Blocked("Allowlisted installation did not produce an installed app")
            device.action("app.launch", id=device.app_id)
            device.ready()

        parallel(devices, prepare)
        report["ready_seats"] = len(devices)
        dump(args.out / "report.json", report)
        for game, row in report["games"].items():
            if row["status"] != "unrun":
                continue
            code = None
            try:
                for iteration in (1, 2):
                    record = {"session": iteration, "status": "running", "binding": binding(),
                              "game": game, "topology": args.topology, "devices": count}
                    row["runs"].append(record)
                    if heartbeat_lost.is_set():
                        raise Blocked("Lost a live session heartbeat")
                    code = run_game(devices, lobbies.BY_ID[game], record, code, args, lobbies, scenarios)
                    if heartbeat_lost.is_set():
                        raise Blocked("Lost a live session heartbeat")
                    dump(args.out / "report.json", report)
                row["status"] = "passed"
            except Blocked as error:
                row.update(status="blocked", reason=str(error))
                record["status"] = "blocked"
                break
            except Exception as error:
                # Source journeys may include hidden-role values and invitations
                # in exceptions. Publish only type, phase and per-lane lifecycle.
                row.update(status="failed", error_type=type(error).__name__)
                record["status"] = "failed"
                frames = sanitized_error_frames(error)
                if frames:
                    record["error_frames"] = frames
                status = getattr(error, "status", None)
                if type(status) is int:
                    record["error_status"] = status
                code = getattr(error, "code", None)
                if isinstance(code, str) and code:
                    record["error_code"] = code[:64]
                payload = getattr(error, "payload", None)
                if isinstance(payload, dict):
                    err_obj = payload.get("error") if isinstance(payload.get("error"), dict) else {}
                    details = err_obj.get("details") if isinstance(err_obj.get("details"), dict) else {}
                    for k, dst in (("operation", "backend_operation"), ("stage", "backend_stage"), ("backend_reason", "backend_reason")):
                        if details.get(k):
                            record[dst] = str(details[k])[:64]
                if record.get("phase") == "host-code":
                    record["host_room"] = host_room_state(devices[0], lobbies.BY_ID[game], lobbies)
                elif record.get("phase") == "admission":
                    record["admission_state"] = admission_state(devices, lobbies)
                elif record.get("phase") == "peer-reconnect" and len(devices) >= 2:
                    record["reconnect_state"] = reconnect_state(
                        devices[0], devices[1], scenarios.STARTED[game],
                        combined_away_pattern(scenarios.AWAY), lobbies,
                    )
                elif record.get("phase") == "play-and-compare-terminal-state":
                    record["play_state"] = play_state(
                        devices, lobbies, combined_away_pattern(scenarios.AWAY),
                    )
                for index, device in enumerate(devices, 1):
                    try:
                        state = device.action("app.status", id=device.app_id)
                        record[f"seat_{index}_running"] = state.get("running")
                        if state.get("lifecycle") in ("busy", "foreground", "background", "suspended", "running", "other"):
                            record[f"seat_{index}_lifecycle"] = state["lifecycle"]
                        if isinstance(state.get("last_exit"), dict):
                            record[f"seat_{index}_last_exit"] = {
                                "how": state["last_exit"].get("how", "other"),
                                "category": state["last_exit"].get("category", "unclassified"),
                            }
                    except Exception:
                        record[f"seat_{index}_running"] = None
                break
    except Blocked as error:
        report["blocked"] = str(error)
    except Exception as error:
        report["error_type"] = type(error).__name__
        status = getattr(error, "status", None)
        if type(status) is int:
            report["error_status"] = status
        code = getattr(error, "code", None)
        if isinstance(code, str) and code:
            report["error_code"] = code[:64]
    finally:
        done.set()
        heartbeat.join(timeout=2)
        for client in group.clients.values():
            client.close()
        dump(args.out / "report.json", report)
    return int(not any(r["status"] == "passed" for r in report["games"].values())
               or any(r["status"] in {"failed", "blocked", "unrun"} for r in report["games"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
