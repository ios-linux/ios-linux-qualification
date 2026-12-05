"""Verify response redaction with a nonempty synthetic password in the iOS guest."""

import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from time import monotonic, sleep

from ui_sdk import LiveUI

control, evidence = map(Path, sys.argv[1:])
secret = os.environ["SIMCTL_CHILD_QUALIFICATION_SECURE_SAMPLE"]
app = {"id": os.environ["UI_TEST_APP_IDS"]}
native_only = not os.environ.get("UI_TEST_IOS_SECURE_FIELD_IDS")
focus_probe = os.environ.get("UI_TEST_VERIFY_NATIVE_SECURE_FOCUS") == "true"
record = evidence / "secure-field.json"


def native_focus(pid):
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
    endpoints = list(runtime.glob(f"x86sim-ax-*-{pid}.sock"))
    if len(endpoints) != 1 or not endpoints[0].is_socket():
        raise RuntimeError("Expected one SIMAX endpoint for the synthetic app's running process")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(7)
        client.connect(str(endpoints[0]))
        with client.makefile("rb") as response:
            client.sendall(b'{"op":"info"}\n')
            identity = json.loads(response.readline(65536))
            if identity.get("bundle") != app["id"] or identity.get("pid") != pid or identity.get("error"):
                raise RuntimeError("SIMAX could not verify the synthetic app on the selected connection")
            client.sendall(b'{"op":"focus"}\n')
            focus = json.loads(response.readline(65536))
    if type(focus.get("focused")) is not bool or focus.get("error"):
        raise RuntimeError("SIMAX could not report the native focus of the verified synthetic app")
    return focus


def measure_focus_mapping(pid, focus, accessibility_id):
    device = os.environ["UI_TEST_DEVICE"]
    command = [os.environ["UI_TEST_IOS_X86SIM"], "--phone", device, "snapshot", "--json"]
    snapshot = json.loads(subprocess.check_output(command, timeout=30))
    final_focus = native_focus(pid)
    if (snapshot["schema"] != 1 or snapshot["phone"] != device or
            snapshot["front"][:1] != [app["id"]] or final_focus.get("kind") != "securefield" or
            not focus.get("oid") or focus["oid"] != final_focus.get("oid")):
        raise RuntimeError("The device or native secure responder changed during the observation")

    fields = [
        item for item in snapshot["elements"]
        if item.get("app") == app["id"] and item.get("pid") == pid
        and item.get("role") in ("textfield", "securefield", "searchfield", "textview")
        and not any(item.get(flag) for flag in ("ocr", "covered", "offscreen"))
    ]
    target, = [item for item in fields if item.get("id") == accessibility_id]
    responder_oid = final_focus["oid"]
    ancestor_oids = final_focus.get("inside", [])
    exact = [item for item in fields if item.get("oid") == responder_oid]
    ancestors = [item for item in fields if item.get("oid") in ancestor_oids]
    by_identifier = [
        item for item in fields if final_focus.get("id") and item.get("id") == final_focus["id"]
    ]
    focus_x, focus_y, focus_width, focus_height = final_focus["frame"]
    center_x = focus_x + focus_width / 2
    center_y = focus_y + focus_height / 2
    by_geometry = []
    if focus_width > 0 and focus_height > 0:
        for item in fields:
            x, y, width, height = item["frame"]
            if x <= center_x < x + width and y <= center_y < y + height:
                by_geometry.append(item)
    result = {"visible_native_fields": len(fields), "target_tree_reports_focused": bool(target.get("focused"))}
    for relationship, matches in (("same_object", exact), ("ancestor_object", ancestors),
                                  ("same_identifier", by_identifier), ("contains_focus_center", by_geometry)):
        result[relationship] = {"candidate_count": len(matches), "uniquely_matches_target": matches == [target]}
    (evidence / "secure-focus-mapping.json").write_text(json.dumps(result, indent=2) + "\n")


def verify_focused_field(ui, candidate):
    status = ui.action("app.status", app)["result"]
    pids = status["process_ids"]
    if not status["running"] or len(pids) != 1 or type(pids[0]) is not int or pids[0] <= 0:
        raise RuntimeError("Expected exactly one running original SwiftUI process")
    pid = pids[0]
    before = native_focus(pid)
    if before.get("text_input"):
        raise RuntimeError("A text field already had focus before the native tap")
    bounds = candidate["bounds"]
    if bounds["width"] <= 0 or bounds["height"] <= 0:
        raise RuntimeError("The original secure field did not have visible bounds")
    ui.screenshot()
    started = monotonic()
    ui.action("pointer.click", {"x": bounds["x"] + bounds["width"] // 2,
                                "y": bounds["y"] + bounds["height"] // 2, "settle": "off"})
    while monotonic() - started < 30:
        focus = native_focus(pid)
        if focus.get("focused") is True and focus.get("text_input") is True:
            break
        sleep(0.5)
    else:
        raise RuntimeError("The original secure field did not become the native first responder")

    focus_ms = round((monotonic() - started) * 1000, 3)
    masked = focus.get("value")
    native_value_is_masked = isinstance(masked, str) and masked == "•" * len(secret)
    active = ui.action("tree.snapshot", {"scope": "active"})["result"]
    value_absent = secret not in json.dumps(active)
    (evidence / "secure-focus.json").write_text(json.dumps({
        "native_app_identity_verified_on_focus_connection": True,
        "native_before_text_input": bool(before.get("text_input")),
        "native_focused_kind": focus.get("kind") if focus.get("kind") in ("securefield", "textfield", "searchfield") else "other",
        "tap_to_native_focus_ms": focus_ms,
        "native_value_is_masked": native_value_is_masked,
        "seeded_utf8_byte_count": len(secret.encode("utf-8")),
        "authenticated_tree_value_absent": value_absent,
        "authenticated_password_nodes_after_focus": sum(
            node.get("owner_app") == app["id"] and bool(node.get("password")) for node in active["nodes"]
        ),
    }, indent=2) + "\n")
    if focus.get("kind") != "securefield" or not native_value_is_masked or not value_absent:
        raise RuntimeError("Native focus did not identify and mask the seeded secure field")
    measure_focus_mapping(pid, focus, candidate["accessibility_id"])


with LiveUI.open(control / "connection.json", control / "token", timeout=40, retries=0) as ui:
    ui.action("app.terminate", app)
    ui.action("app.launch", {**app, "timeout_ms": 60000}, timeout=65)
    deadline = monotonic() + 90
    while monotonic() < deadline:
        reply = ui.action("tree.snapshot", {"scope": "active"})
        result = reply["result"]
        if result["performance"]["engine"] != "x86sim_ax":
            raise RuntimeError("Expected an x86Sim native accessibility response")
        nodes = [node for node in result["nodes"] if node.get("owner_app") == app["id"]]
        secure = [node for node in nodes if node.get("password")]
        candidates = [node for node in nodes if node.get("accessibility_id") == "reference-password"]
        exposed = secret in json.dumps(reply)
        redacted = bool(secure) and all(
            node["label"] == "Secure field" and node["value"] == "" and node["accessibility_id"] == ""
            for node in secure
        )
        if exposed or (result.get("foreground_app") == app["id"] and (secure or candidates)):
            record.write_text(json.dumps({
                "backend": "ios_x86sim",
                "configured_identifier_override": not native_only,
                "redacted_fields": len(secure) if redacted else 0,
                "app_owned_unclassified_candidates": len(candidates),
                "synthetic_value_exposed": exposed,
            }, indent=2) + "\n")
        if exposed:
            raise RuntimeError("The authenticated tree exposed the synthetic credential")
        if focus_probe and result.get("foreground_app") == app["id"] and len(candidates) == 1:
            verify_focused_field(ui, candidates[0])
            break
        if redacted and result.get("foreground_app") == app["id"] and (not native_only or not candidates):
            (evidence / "secure-field.png").write_bytes(ui.screenshot())
            break
        sleep(0.5)
    else:
        raise RuntimeError("The secure field did not appear with the expected redaction in the native tree")
    ui.close_session()
