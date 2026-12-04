"""Check native iOS observations and interaction through the ui-test-actions client."""

import json
from pathlib import Path
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import urlopen

from ui_sdk import LiveUI


def values(record):
    if isinstance(record, dict):
        for value in record.values():
            yield from values(value)
    elif isinstance(record, list):
        for item in record:
            yield from values(item)
    elif isinstance(record, str):
        yield record


control, evidence = map(Path, sys.argv[1:])
connection = control / "connection.json"
metadata = json.loads(connection.read_text())
address = urlsplit(metadata["url"])
if metadata["transport"] != "local" or address.hostname != "127.0.0.1":
    raise RuntimeError("The session must use runner-local loopback")

try:
    with urlopen(metadata["url"] + "/v1/session", timeout=10):
        raise RuntimeError("The session accepted an unauthenticated request")
except HTTPError as error:
    unauthenticated_status = error.code
    if unauthenticated_status not in (401, 403):
        raise

with LiveUI.open(connection, control / "token", timeout=25, retries=0) as ui:
    capabilities = ui.capabilities()
    before = set(values(ui.inspect(force_refresh=True)))
    if "SwiftUI reference" not in before or "Count: 0" not in before:
        raise RuntimeError("The expected native labels were absent before interaction")
    axe_detected = any("axe" in value.lower() for value in values(capabilities))
    if not axe_detected:
        raise RuntimeError("Capabilities did not identify the configured native AXe backend")
    start = time.monotonic()
    ui.click(selector={"label": "Increment"})
    for _ in range(12):
        if "Count: 1" in set(values(ui.inspect(force_refresh=True))):
            break
        time.sleep(0.25)
    else:
        raise RuntimeError("The expected count was absent after interaction")
    transition_seconds = round(time.monotonic() - start, 3)
    (evidence / "ui-test-actions.png").write_bytes(ui.screenshot())

report = {
    "transport": "local",
    "unauthenticated_status": unauthenticated_status,
    "native_ax_backend": "AXe",
    "before": "Count: 0",
    "after": "Count: 1",
    "action_to_observation_seconds": transition_seconds,
}
(evidence / "ui-test-actions.json").write_text(json.dumps(report, indent=2) + "\n")
