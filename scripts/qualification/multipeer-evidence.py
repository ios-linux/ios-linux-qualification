"""Run an isolated same-host Multipeer Connectivity exchange in two iOS guests."""

import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
from time import monotonic, sleep


backend, host, guest, bundle, output, *containers = sys.argv[1:]
assert backend in {"macos", "x86sim"} and host != guest
evidence = Path(output)
room = secrets.token_hex(16)
devices = {"host": host, "join": guest}


def simulator(device, *arguments, env=None, timeout=35):
    if backend == "macos":
        command = ["xcrun", "simctl", arguments[0], device, *arguments[1:]]
    else:
        command = ["x86sim", "--phone", device, *arguments]
    role = "host" if device == host else "join"
    with (evidence / f"multipeer-{role}-commands.log").open("a") as log:
        log.write(f"{arguments[0]}\n")
        log.flush()
        result = subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                env=env, timeout=timeout)
        log.write(f"{result.stdout}\nexit={result.returncode}\n")
        result.check_returncode()
    return result.stdout.strip()


def launch(role):
    device = devices[role]
    flags = []
    environment = {**os.environ}
    settings = {"QUALIFICATION_MULTIPEER_ROLE": role, "QUALIFICATION_MULTIPEER_ROOM": room}
    if backend == "macos":
        environment.update({f"SIMCTL_CHILD_{key}": value for key, value in settings.items()})
    else:
        for key, value in settings.items():
            flags.extend(("--env", f"{key}={value}"))
    if backend == "x86sim":
        simulator(device, "launch", "--terminate-running-process", *flags, bundle, env=environment, timeout=55)
        return

    # A slow LaunchServices request can finish after the CLI returns an error.
    for attempt in (1, 2):
        try:
            simulator(device, "launch", bundle, env=environment, timeout=100)
            return
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            for _ in range(12):
                if read(role):
                    return
                sleep(0.5)
            if attempt == 2:
                raise


def read(role):
    marker = paths[role]
    return json.loads(marker.read_text()) if marker.is_file() else None


if not containers:
    containers = [simulator(device, "get_app_container", bundle, "data") for device in devices.values()]
paths = {role: Path(container) / "Documents" / "multipeer-result.json"
         for role, container in zip(devices, containers, strict=True)}
assert paths["host"] != paths["join"], "Guests share the same data container"
for path in paths.values():
    path.unlink(missing_ok=True)

try:
    launch("host")
    deadline = monotonic() + 45
    while not read("host") and monotonic() < deadline:
        sleep(0.5)
    if not read("host"):
        raise RuntimeError("The host started without publishing an application observation")
    launch("join")
    deadline = monotonic() + 100
    while monotonic() < deadline:
        if all((read(role) or {}).get("terminal") for role in devices):
            break
        sleep(0.5)
finally:
    for role, device in devices.items():
        record = read(role)
        if record:
            (evidence / f"multipeer-{role}.json").write_text(json.dumps(record, indent=2) + "\n")
        try:
            screenshot = str(evidence / f"multipeer-{role}.png")
            arguments = ("io", "screenshot", screenshot) if backend == "macos" else ("screenshot", screenshot)
            simulator(device, *arguments, timeout=12)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
            print(f"{role} screenshot unavailable: {error}")

expectations = {
    "host": ["advertising-requested", "invitation-accepted", "connected", "received:room-request:1",
             "sent:room-state:8", "received:room-ack:8", "sent:room-confirmed:8", "passed"],
    "join": ["browse-requested", "host-discovered", "invited-host", "connected", "sent:room-request:1",
             "received:room-state:8", "sent:room-ack:8", "received:room-confirmed:8", "passed"],
}
for role, expected in expectations.items():
    observed = read(role) or {}
    events = [event["event"] for event in observed.get("events", [])]
    print(f"{role}: {', '.join(events)}")
    ordered = iter(events)
    if not (observed.get("terminal") and observed.get("role") == role and all(event in ordered for event in expected)):
        raise RuntimeError(f"The {role} did not complete the checked Multipeer exchange")
