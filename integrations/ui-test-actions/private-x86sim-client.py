"""Verify the patched guest through the pinned private transport from another runner."""

import json
import os
from pathlib import Path
import ssl
import subprocess
import sys
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.request import HTTPSHandler, ProxyHandler, Request, build_opener

from ui_sdk import LiveUI


connection, token_file, evidence = map(Path, sys.argv[1:])
evidence.mkdir(parents=True, exist_ok=True)
metadata = json.loads(connection.read_text())
assert metadata["transport"] == "private" and metadata["url"] == "https://10.204.0.1:8787"
endpoint = metadata["url"] + "/v1/session"
try:
    build_opener(ProxyHandler({}), HTTPSHandler(context=ssl.create_default_context())).open(endpoint, timeout=15)
except URLError as error:
    assert isinstance(error.reason, ssl.SSLCertVerificationError)
else:
    raise RuntimeError("The client accepted the private certificate without the session trust anchor")

tls = ssl.create_default_context(cadata=metadata["ca_pem"])
opener = build_opener(ProxyHandler({}), HTTPSHandler(context=tls))
for headers in ({}, {"Authorization": "Bearer unrelated-synthetic-token"}):
    try:
        opener.open(Request(endpoint, headers=headers), timeout=15)
    except HTTPError as error:
        assert error.code == 401
    else:
        raise RuntimeError("The simulator control session accepted an unauthenticated client")

repository = os.environ["GITHUB_REPOSITORY"]
run = os.environ["GITHUB_RUN_ID"]
jobs = json.loads(subprocess.check_output(["gh", "api", f"repos/{repository}/actions/runs/{run}/jobs"], text=True))["jobs"]
host, = (job for job in jobs if job["name"] == "runtime")
controller, = (job for job in jobs if job["name"] == "private-controller")
assert host["runner_id"] > 0 and controller["runner_id"] > 0 and host["runner_id"] != controller["runner_id"]


def check_count(ui, count):
    observed = ui.inspect(force_refresh=True)
    payload = observed["result"]
    assert payload["performance"]["engine"] == "x86sim_ax"
    assert any(node["owner_app"] == "org.ioslinuxqualification.reference" and node["visible"]
               and node["label"] == f"Qualification count: {count}" for node in payload["nodes"])
    (evidence / f"native-{count}.json").write_text(json.dumps(observed, indent=2) + "\n")


with LiveUI.open(connection, token_file, timeout=40, retries=0) as ui:
    assert ui.device_info()["result"]["driver"]["name"] == "ios_x86sim"
    check_count(ui, 0)
    started = monotonic()
    ui.click(selector={"label": "Increment"}, settle="off")
    response = monotonic()
    check_count(ui, 1)
    seen = monotonic()
    (evidence / "remote-native-after.png").write_bytes(ui.screenshot())
    (evidence / "verified-private-native-session.json").write_text(json.dumps({
        "transport": "private HTTPS over WireGuard",
        "separate_standard_hosted_runners": True,
        "untrusted_certificate": "rejected",
        "missing_and_wrong_bearer": 401,
        "verified_native_counter": [0, 1],
        "tap_response_seconds": round(response - started, 4),
        "tap_to_verified_native_state_seconds": round(seen - started, 4),
    }, indent=2) + "\n")
    ui.close_session()
