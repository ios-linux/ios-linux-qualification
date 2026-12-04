"""Invoke the original Share extension and verify the guest's displayed result."""

import json
from pathlib import Path
import struct
import subprocess
import sys
import time

device, directory = sys.argv[1:]
evidence = Path(directory)
command = ["x86sim", "--phone", device]


def observe_label(label, filename, anchor=None):
    deadline = time.monotonic() + 65
    path = evidence / f"{filename}.json"
    while time.monotonic() < deadline:
        payload = subprocess.check_output(
            [*command, "snapshot", "--all", "--ocr", "--json"], timeout=25)
        path.write_bytes(payload)
        observation = json.loads(payload)
        elements = [element for element in observation["elements"]
                    if not element.get("offscreen") and not element.get("covered")]
        matches = [element for element in elements if element.get("label") == label]
        native = [element for element in matches if not element.get("ocr")]
        matches = native or matches
        if len(matches) == 1 and (anchor is None or any(element.get("label") == anchor for element in elements)):
            return observation, matches[0]
        time.sleep(0.5)
    raise RuntimeError(f"The system sheet did not show {label!r}")


def screenshot(name):
    path = evidence / f"{name}.png"
    subprocess.run([*command, "screenshot", str(path)], check=True, timeout=20)
    with path.open("rb") as stream:
        return struct.unpack(">II", stream.read(24)[16:24])


try:
    observed, target = observe_label("Qualification", "share-sheet", anchor="Qualification share sample")
    width, height = screenshot("share-sheet")
    points_w, points_h = observed["screen"]
    left, top, box_w, box_h = target["frame"]
    y = top + box_h / 2
    if target.get("ocr"):
        y -= points_h * 0.05
    x_pixel = round((left + box_w / 2) * width / points_w)
    y_pixel = round(y * height / points_h)
    if not (0 <= x_pixel < width and 0 <= y_pixel < height):
        raise RuntimeError("The Share target was outside the screenshot")
    subprocess.run([*command, "tap", str(x_pixel), str(y_pixel)], check=True, timeout=25)
    _, result = observe_label("Extension received synthetic text", "share-extension-result")
    screenshot("share-extension")
    (evidence / "share-invocation.json").write_text(json.dumps({
        "target": target["label"], "target_source": "ocr" if target.get("ocr") else "native",
        "tap_pixels": [x_pixel, y_pixel], "result": result["label"],
        "result_source": "ocr" if result.get("ocr") else "native",
    }, indent=2) + "\n")
except Exception:
    try:
        screenshot("share-final")
    except (OSError, subprocess.SubprocessError):
        pass
    raise
screenshot("share-final")
