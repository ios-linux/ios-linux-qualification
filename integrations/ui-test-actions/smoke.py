"""Check native iOS observations and interaction through the ui-test-actions client."""

import json
import os
from pathlib import Path
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import urlopen

from ui_sdk import LiveUI

from observation_benchmark import benchmark_observations, label_present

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
    uikit = os.environ.get("UI_TEST_FIXTURE") == "uikit"
    initial, changed = ("Qualification count: 0", "Qualification count: 1") if uikit else ("Count: 0", "Count: 1")
    reference = "Increment" if uikit else "SwiftUI reference"
    driver = ui.device_info()["result"]["driver"]["name"]
    before = ui.inspect(force_refresh=True)
    if not label_present(before, reference) or not label_present(before, initial):
        raise RuntimeError("The expected native labels were absent before interaction")
    if driver != "ios_axe":
        raise RuntimeError("The device did not report the configured native AXe backend")
    start = time.monotonic()
    click_options = {"settle": "off"} if uikit else {}
    ui.click(selector={"label": "Increment"}, **click_options)
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        if label_present(ui.inspect(force_refresh=True), changed):
            break
        time.sleep(0.25)
    else:
        raise RuntimeError("The expected count was absent after interaction")
    transition_seconds = round(time.monotonic() - start, 3)
    observations = benchmark_observations(ui, changed)
    start = time.monotonic()
    screenshot = ui.screenshot()
    screenshot_seconds = round(time.monotonic() - start, 4)
    (evidence / "ui-test-actions.png").write_bytes(screenshot)

report = {
    "transport": "local",
    "unauthenticated_status": unauthenticated_status,
    "native_ax_backend": driver,
    "before": initial,
    "after": changed,
    "action_to_observation_seconds": transition_seconds,
    "screenshot_seconds": screenshot_seconds,
    **observations,
}
(evidence / "ui-test-actions.json").write_text(json.dumps(report, indent=2) + "\n")
