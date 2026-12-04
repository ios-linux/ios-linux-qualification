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
with LiveUI.open(control / "connection.json", control / "token", timeout=40, retries=0) as ui:
    ui.action("app.terminate", app)
    ui.action("app.launch", {**app, "timeout_ms": 60000}, timeout=65)
    deadline = monotonic() + 90
    while monotonic() < deadline:
        reply = ui.action("tree.snapshot", {"scope": "active"})
        if secret in json.dumps(reply):
            raise RuntimeError("The authenticated tree exposed the synthetic credential")
        nodes = reply["result"]["nodes"]
        secure = [node for node in nodes if node.get("owner_app") == app["id"] and node.get("password")]
        if secure:
            assert all(node["label"] == "Secure field" and node["value"] == "" and node["accessibility_id"] == ""
                       for node in secure)
            (evidence / "secure-field.json").write_text(json.dumps({
                "backend": "ios_x86sim",
                "redacted_fields": len(secure),
                "synthetic_value_exposed": False,
            }, indent=2) + "\n")
            (evidence / "secure-field.png").write_bytes(ui.screenshot())
            break
        sleep(0.5)
    else:
        raise RuntimeError("The configured secure field never appeared in the native guest observation")
    ui.close_session()
