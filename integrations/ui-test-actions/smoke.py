"""Check native iOS observations and interaction through the ui-test-actions client."""

import json
import os
from pathlib import Path
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import urlopen

from agent import ClientError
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

def wait_for_label(ui, expected):
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        observation = ui.inspect(force_refresh=True)
        if label_present(observation, expected):
            return observation
        time.sleep(0.25)
    raise RuntimeError(f"The expected native label {expected!r} was absent")


def exercise_compose_keyboard(ui):
    sample = "Café Ω 中文" if os.environ.get("UI_TEST_KEYBOARD_UNICODE") == "true" else "Synthetic sample"
    wait_for_label(ui, "Compose keyboard probe")
    try:
        ui.click(selector={"label": "Compose input"}, settle="off")
        for attempt in range(3):
            try:
                focused = ui.action("tree.snapshot", {"scope": "active", "force_refresh": True})["result"]
                break
            except ClientError as error:
                if error.status != 504 or error.code != "driver_timeout" or attempt == 2:
                    raise
                time.sleep(0.5)
        (evidence / "keyboard-focus-tree.json").write_text(json.dumps(focused, indent=2) + "\n")
        (evidence / "keyboard-focus.png").write_bytes(ui.screenshot())
        ui.action("text.insert", {"text": sample, "method": "native", "settle": "off"}, timeout=45)
        wait_for_label(ui, f"Typed: {sample}")
        ui.click(selector={"label": "Compose input"}, settle="off")
        ui.action("keyboard.press", {"keys": ["return"], "settle": "off"})
        wait_for_label(ui, f"Submitted: {sample}")
    finally:
        (evidence / "keyboard-final.png").write_bytes(ui.screenshot())
    (evidence / "keyboard-results.json").write_text(json.dumps({
        "driver": "ios_axe",
        "typed": f"Typed: {sample}",
        "submitted": f"Submitted: {sample}",
    }, indent=2) + "\n")


def exercise_share_extension(ui):
    wait_for_label(ui, "Share fixture ready")
    try:
        ui.click(selector={"label": "Share synthetic sample"}, settle="off")
        sheet = wait_for_label(ui, "Qualification Share")
        (evidence / "share-sheet-tree.json").write_text(json.dumps(sheet, indent=2) + "\n")
        ui.click(selector={"label": "Qualification Share"}, settle="off")
        received = wait_for_label(ui, "Extension received synthetic text")
        (evidence / "share-extension-tree.json").write_text(json.dumps(received, indent=2) + "\n")
    finally:
        (evidence / "share-final-tree.json").write_text(
            json.dumps(ui.inspect(force_refresh=True), indent=2) + "\n")
        (evidence / "share-final.png").write_bytes(ui.screenshot())


with LiveUI.open(connection, control / "token", timeout=25, retries=0) as ui:
    driver = ui.device_info()["result"]["driver"]["name"]
    if driver != "ios_axe":
        raise RuntimeError("The device did not report the configured native AXe backend")
    if os.environ.get("UI_TEST_FIXTURE") == "compose-keyboard":
        exercise_compose_keyboard(ui)
        ui.close_session()
        sys.exit(0)
    if os.environ.get("UI_TEST_FIXTURE") == "share-extension":
        exercise_share_extension(ui)
        ui.close_session()
        sys.exit(0)
    uikit = os.environ.get("UI_TEST_FIXTURE") == "uikit"
    initial, changed = ("Qualification count: 0", "Qualification count: 1") if uikit else ("Count: 0", "Count: 1")
    reference = "Increment" if uikit else "SwiftUI reference"
    before = ui.inspect(force_refresh=True)
    if not label_present(before, reference) or not label_present(before, initial):
        raise RuntimeError("The expected native labels were absent before interaction")
    start = time.monotonic()
    click_options = {"settle": "off"} if uikit else {}
    ui.click(selector={"label": "Increment"}, **click_options)
    wait_for_label(ui, changed)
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
