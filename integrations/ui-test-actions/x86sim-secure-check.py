"""Verify response redaction with a nonempty synthetic password in the iOS guest."""

import json
import os
from pathlib import Path
import sys
from time import monotonic, sleep

from ui_sdk import LiveUI

control, evidence = map(Path, sys.argv[1:])
secret = os.environ["SIMCTL_CHILD_QUALIFICATION_SECURE_SAMPLE"]
app = {"id": os.environ["UI_TEST_APP_IDS"]}
native_only = not os.environ.get("UI_TEST_IOS_SECURE_FIELD_IDS")
record = evidence / "secure-field.json"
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
        if redacted and result.get("foreground_app") == app["id"] and (not native_only or not candidates):
            (evidence / "secure-field.png").write_bytes(ui.screenshot())
            break
        sleep(0.5)
    else:
        raise RuntimeError("The secure field did not appear with the expected redaction in the native tree")
    ui.close_session()
