"""Bound injected input to first changed screenshot on both standard runners."""

import csv
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
from threading import Event, Thread
from time import monotonic_ns, sleep

from graphics_metrics import sample_ring
host, device, root = sys.argv[1:]
root = Path(root)
sim = ["x86sim", "--phone", device] if host == "ubuntu" else ["xcrun", "simctl"]
bundle = "org.ioslinuxqualification.compose"


def call(command, **kwargs):
    return subprocess.check_output(command, timeout=kwargs.pop("timeout", 18), **kwargs)


def shot(path):
    cmd = sim + (["screenshot", str(path)] if host == "ubuntu"
                 else ["io", device, "screenshot", str(path)])
    start = monotonic_ns()
    call(cmd, timeout=35)
    end = monotonic_ns()
    header = path.read_bytes()[:24]
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Screenshot is not PNG")
    width, height = struct.unpack_from(">II", header, 16)
    return start, end, width, height


def color(path):
    if host == "macos":
        red, green = call([os.environ["QUALIFICATION_GRAPHICS_WITNESS"], str(path)]).split()
        return int(red), int(green)
    values = call(["ffmpeg", "-v", "error", "-i", str(path), "-vf", "scale=100:200",
                   "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"])
    red, green = 0, 0
    for y in range(9, 33):
        for x in range(69, 96):
            index = (y * 100 + x) * 3
            r, g, b = values[index:index + 3]
            red += r > 175 and g < 65 and 10 < b < 112
            green += g > 150 and r < 85 and 20 < b < 150
    return red, green


def tap(identifier):
    # These are the fixture's centers in points on the pinned portrait iPhone 17 Pro.
    x = "340" if identifier == "qualification-graphics-tap" else "52"
    if host == "ubuntu":
        cmd = sim + ["tap", f"{x} 81", "--after", "none"]
    else:
        cmd = [os.environ["QUALIFICATION_AXE"], "tap", "-x", x, "-y", "81", "--udid", device]
    return call(cmd, timeout=24)


def probe(mode):
    evidence = root / f"{mode}-input"
    evidence.mkdir(exist_ok=True)
    data = sim + (["get_app_container", bundle, "data"] if host == "ubuntu"
                  else ["get_app_container", device, bundle, "data"])
    control = Path(call(data).decode().strip()) / "Documents/graphics-tap.txt"
    control.unlink(missing_ok=True)
    env = dict(os.environ, SIMCTL_CHILD_QUALIFICATION_GRAPHICS_MODE=mode, SIMCTL_CHILD_QUALIFICATION_GRAPHICS_INPUT="1")
    launch = sim + (["launch", "--terminate-running-process", "--env", f"QUALIFICATION_GRAPHICS_MODE={mode}",
                     "--env", "QUALIFICATION_GRAPHICS_INPUT=1", bundle] if host == "ubuntu"
                    else ["launch", "--terminate-running-process", device, bundle])
    call(launch, env=env, timeout=42)
    prior = evidence / "before-tap.png"
    deadline = monotonic_ns() + 95_000_000_000
    before_color = None
    with (evidence / "readiness-samples.csv").open("w") as output:
        writer = csv.writer(output)
        writer.writerow(["capture_request_ns", "capture_complete_ns", "red_pixels", "green_pixels"])
        while monotonic_ns() < deadline:
            sample = shot(prior)
            before_color = color(prior)
            writer.writerow([sample[0], sample[1], *before_color])
            if before_color[0] > 45 and before_color[1] < 30:
                break
            sleep(.5)
        else:
            if host == "ubuntu":
                try:
                    (evidence / "native-readiness.json").write_bytes(call(sim + ["snapshot", "--json"], timeout=12))
                except (OSError, subprocess.SubprocessError):
                    pass
            raise RuntimeError(f"Could not verify red input witness: {before_color}")
    request = monotonic_ns()
    failure = []
    def send():
        start = monotonic_ns()
        try:
            output = tap("qualification-graphics-tap").decode(errors="replace")
        except (OSError, subprocess.SubprocessError) as exc:
            failure.append(str(exc))
            output = ""
        (evidence / "tap-transport.json").write_text(json.dumps({
            "start_ns": start, "finish_ns": monotonic_ns(), "output": output, "errors": failure
        }, indent=2) + "\n")
    worker = Thread(target=send)
    worker.start()
    after = evidence / "after-tap.png"
    previous_start = sample[0]
    deadline = request + 30_000_000_000
    with (evidence / "samples.csv").open("w") as output:
        writer = csv.writer(output)
        writer.writerow(["capture_request_ns", "capture_complete_ns", "red_pixels", "green_pixels"])
        while monotonic_ns() < deadline:
            sample = shot(after)
            red, green = color(after)
            writer.writerow([sample[0], sample[1], red, green])
            if green > 45 and red < 30 and control.exists() and control.read_text().strip() == "green":
                break
            previous_start = sample[0]
            sleep(.12)
        else:
            worker.join(2)
            raise RuntimeError(f"No first green output was verified: {failure}")
    worker.join(25)
    result = {"mode": mode, "host": host, "method": "bounds from timed screenshot requests plus app witness",
              "input_route": "x86Sim logical point" if host == "ubuntu" else "AXe coordinate",
              "first_change_lower_ms": (max(previous_start, request) - request) / 1e6,
              "first_change_upper_ms": (sample[1] - request) / 1e6,
              "tap_transport_error": failure}
    (evidence / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    if failure:
        raise RuntimeError(f"Action did not complete normally: {failure}")
    if host == "ubuntu":
        call(sim + ["orientation", "landscapeLeft"])
    else:
        tap("qualification-graphics-rotate")
    for _ in range(8):
        _, _, width, height = shot(evidence / "landscape.png")
        if width > height:
            result["landscape_dimensions"] = [width, height]
            (evidence / "result.json").write_text(json.dumps(result, indent=2) + "\n")
            if host == "macos":
                tap("qualification-graphics-rotate")
            return
        sleep(.6)
    raise RuntimeError("The guest did not deliver a landscape framebuffer")


if __name__ == "__main__":
    root.mkdir(parents=True, exist_ok=True)
    failures = {}
    stop = Event()
    observer = None
    if host == "ubuntu":
        ring = Path(os.environ["SIMFB_RING_LINUX"])
        with ring.open("rb") as header:
            if struct.unpack("<4sI", header.read(8)) != (b"SFBR", 3):
                sys.exit("Expected the pinned x86Sim SIMFB v3 header for readiness sampling")
        observer = Thread(target=sample_ring, args=(ring, root / "input-live-ring.csv", stop), daemon=True)
        observer.start()
    try:
        for scene in ("compose", "swiftui", "uikit"):
            try:
                probe(scene)
            except (OSError, subprocess.SubprocessError, RuntimeError, ValueError) as err:
                print(f"{scene}: {err}", flush=True)
                failures[scene] = str(err)
            finally:
                if host == "ubuntu":
                    subprocess.run(sim + ["orientation", "portrait"], timeout=10, check=False)
    finally:
        stop.set()
        if observer:
            observer.join(5)
    (root / "input-errors.json").write_text(json.dumps(failures, indent=2) + "\n")
    if failures:
        sys.exit(1)
