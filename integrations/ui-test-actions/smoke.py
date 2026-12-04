"""Check native iOS observations and interaction through the ui-test-actions client."""

import json
import statistics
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
    driver = ui.device_info()["result"]["driver"]["name"]
    before = set(values(ui.inspect(force_refresh=True)))
    if "SwiftUI reference" not in before or "Count: 0" not in before:
        raise RuntimeError("The expected native labels were absent before interaction")
    if driver != "ios_axe":
        raise RuntimeError("The device did not report the configured native AXe backend")
    start = time.monotonic()
    ui.click(selector={"label": "Increment"})
    for _ in range(12):
        if "Count: 1" in set(values(ui.inspect(force_refresh=True))):
            break
        time.sleep(0.25)
    else:
        raise RuntimeError("The expected count was absent after interaction")
    transition_seconds = round(time.monotonic() - start, 3)
    observation_times = []
    for _ in range(15):
        start = time.monotonic()
        observed = set(values(ui.inspect(force_refresh=True)))
        observation_times.append(round(time.monotonic() - start, 4))
        if "Count: 1" not in observed:
            raise RuntimeError("A repeated native observation missed the changed state")
    (evidence / "ui-test-actions.png").write_bytes(ui.screenshot())

report = {
    "transport": "local",
    "unauthenticated_status": unauthenticated_status,
    "native_ax_backend": driver,
    "before": "Count: 0",
    "after": "Count: 1",
    "action_to_observation_seconds": transition_seconds,
    "forced_observation_seconds": observation_times,
    "median_forced_observation_seconds": statistics.median(observation_times),
}
(evidence / "ui-test-actions.json").write_text(json.dumps(report, indent=2) + "\n")
