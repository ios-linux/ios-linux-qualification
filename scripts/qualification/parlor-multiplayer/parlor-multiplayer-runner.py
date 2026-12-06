#!/usr/bin/env python3
"""Provision Actions-owned x86Sim seats and run the Parlor UITA journeys."""
from contextlib import ExitStack, contextmanager
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
from threading import Event, Thread
import time
from urllib.parse import urlsplit

from parlor_transport import MC_ADDRESSES, MC_INTERFACE, WG_INTERFACE, wireguard_snapshot

BUNDLE = "me.parlor.ios.debug"
WG = {"host": "10.204.0.1", "peer": "10.204.0.2"}
RENDEZVOUS_PORT = 15354
CONTROLLER_PORT_BASE = 18780
# The six-guest Compose boot budget from run-acceptance.sh: a later seat boots while the
# earlier guests idle at home, and its first home screen can take longer than ten minutes.
CREATE_TIMEOUT = 180
FIDELITY_TIMEOUT = 30
START_MARGIN = 180
HOME_WAIT = 900
HOME_MARGIN = 45
RENDERER_ENV_DROP = ("SIMFB_RING", "SIMFB_RING_LINUX")
LIMIT_KEY = re.compile(r"[a-z][a-z0-9_]{0,47}")


class QualificationError(RuntimeError):
    pass


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def require(condition, message):
    if not condition:
        raise QualificationError(message)


def run(args, *, timeout=60, env=None):
    return subprocess.run(args, env=env, timeout=timeout, check=True, capture_output=True).stdout


def write_json(path, payload):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, indent=2) + "\n")
    temporary.replace(path)


def wait_for_file(path, process):
    deadline = time.monotonic() + 185
    while not path.is_file() and process.poll() is None and time.monotonic() < deadline:
        time.sleep(0.25)
    require(path.is_file() and process.poll() is None, "Controller startup did not complete")
    return json.loads(path.read_text())


def stop_process(process, control):
    (control / "stop").touch()
    try:
        process.wait(timeout=12)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGTERM)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=5)


def stop_guest(device):
    try:
        run(["x86sim", "stop", device], timeout=25)
    except (subprocess.SubprocessError, OSError):
        # The workflow's always step retries stopping every owned device.
        pass


def host_limits(env):
    # Publish only numeric admission fields. Device names and paths stay private.
    try:
        values = json.loads(run(["x86sim", "limits", "--json"], env=env, timeout=12))
    except (subprocess.SubprocessError, OSError, ValueError):
        return "unavailable"
    if not isinstance(values, dict):
        return "unavailable"
    return {key: value for key, value in sorted(values.items())[:40]
            if LIMIT_KEY.fullmatch(key) and type(value) in (int, float, bool)}


def boot_step(report, lane, step, args, *, env, timeout):
    # Record fixed step labels, exit statuses and durations. x86Sim output stays private.
    report["boot_step"] = step
    started = time.monotonic()
    try:
        run(args, env=env, timeout=timeout)
    except subprocess.CalledProcessError as error:
        outcome, detail = "exited", f"exited {error.returncode}"
        status = error.returncode
    except subprocess.TimeoutExpired:
        outcome, detail, status = "command-timeout", f"exceeded its {timeout} s budget", None
    else:
        report.setdefault("boot_seconds", {}).setdefault(lane, {})[step] = round(time.monotonic() - started)
        return
    report["boot_failure"] = {
        "lane": lane, "step": step, "outcome": outcome, "exit_status": status,
        "elapsed_seconds": round(time.monotonic() - started), "budget_seconds": timeout,
        "limits": host_limits(env),
    }
    raise QualificationError(f"x86Sim {step} for {lane} {detail}")


def boot_seat(
    stack, temp, lane, broker_address, broker_token, advertise_ip, limits, report,
    *, admission_wait, primary_interface=None, primary_router=None, capabilities=None,
):
    device = f"parlor-{os.environ['GITHUB_RUN_ID']}-{os.environ['GITHUB_RUN_ATTEMPT']}-{lane}"
    with (temp / "parlor-devices").open("a") as file:
        file.write(device + "\n")
    stack.callback(stop_guest, device)
    inherited = {key: value for key, value in os.environ.items() if key not in RENDERER_ENV_DROP}
    config = inherited | limits | {
        "LP_NUM_THREADS": "1",
        "X86SIM_MDNS_BROKER": f"{broker_address[0]}:{broker_address[1]}",
        "X86SIM_MDNS_TOKEN": broker_token,
        "X86SIM_MDNS_ADVERTISE_IP": advertise_ip,
        "X86SIM_MDNS_NODE": device,
    }
    if primary_interface:
        config["X86SIM_PRIMARY_INTERFACE"] = primary_interface
    if primary_router:
        config["X86SIM_PRIMARY_ROUTER"] = primary_router
    boot_step(report, lane, "create",
              ["x86sim", "device", "create", "--model", "iPhone 17 Pro", "--ios", os.environ["IOS_BUILD"], device],
              env=config, timeout=CREATE_TIMEOUT)
    boot_step(report, lane, "fidelity", ["x86sim", "fidelity", device, "fast"], env=config, timeout=FIDELITY_TIMEOUT)
    boot_step(report, lane, "start", ["x86sim", "start", device, "--wait", str(admission_wait)],
              env=config, timeout=admission_wait + START_MARGIN)
    boot_step(report, lane, "home", ["x86sim", "--phone", device, "wait", "home", str(HOME_WAIT)],
              env=config, timeout=HOME_WAIT + HOME_MARGIN)
    if primary_interface and primary_router and capabilities is not None:
        report["boot_step"] = "mc-primary"
        device_data = Path(run(["x86sim", "device", "path", device], env=config, timeout=30).decode().strip()) / "data"
        try:
            capabilities.ensure_mc_interface_primary_for_phone(
                device, device_data, None, primary_interface, advertise_ip, primary_router,
            )
        except capabilities.Failure as error:
            raise QualificationError(str(error)) from None
    report.pop("boot_step", None)
    return device


def start_controller(stack, private, lane, seat, device, address, app, uita):
    executable = shutil.which("x86sim")
    require(executable, "x86Sim executable is unavailable")
    for attempt in range(2):
        control = private / (f"server-{lane}" if attempt == 0 else f"server-{lane}-retry")
        control.mkdir()
        token = secrets.token_hex(32)
        port = CONTROLLER_PORT_BASE + seat
        config = os.environ | {
            "UI_TEST_TARGET": "ios",
            "UI_TEST_TRANSPORT": "private" if address else "local",
            "UI_TEST_DEVICE": device,
            "UI_TEST_DEVICE_ISOLATION": "1",
            "UI_TEST_IOS_X86SIM": executable,
            "UI_TEST_IOS_SECURE_FIELD_IDS": "",
            "UI_TEST_IOS_X86SIM_OCR": "0",
            "UI_TEST_IOS_X86SIM_TEXT_MODE": "software-targeted",
            "UI_TEST_IOS_X86SIM_LONG_INSTALL": "1",
            "UI_TEST_APP_IDS": BUNDLE,
            "UI_TEST_APP_INSTALLS": json.dumps({BUNDLE: str(app)}),
            "UI_TEST_TOKEN_SHA256": hashlib.sha256(token.encode()).hexdigest(),
            "UI_TEST_DURATION": "120",
            "UI_TEST_MAX_DURATION": "120",
            "UI_TEST_STARTUP_TIMEOUT": "180",
            "GITHUB_STEP_SUMMARY": str(control / "summary.md"),
        }
        if address:
            config.update(UI_TEST_PRIVATE_ADDRESS=address, UI_TEST_ORIGIN_PORT=str(port))
        with (control / "server.log").open("wb") as log:
            process = subprocess.Popen(
                [sys.executable, "-u", str(uita / "session.py"), str(control)],
                env=config, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        try:
            connection = wait_for_file(control / "connection.json", process)
        except QualificationError:
            stop_process(process, control)
            if attempt == 1:
                raise
            time.sleep(3)
            continue
        stack.callback(stop_process, process, control)
        return {"connection": connection, "token": token}, (control, process)


@contextmanager
def keep_alive(controllers):
    stop = Event()

    def renew():
        while not stop.is_set():
            for control, process in controllers:
                if process.poll() is None:
                    (control / "hold-heartbeat").touch()
            stop.wait(2)

    worker = Thread(target=renew, daemon=True)
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join(timeout=3)


@contextmanager
def rendezvous(role):
    local = WG[role]
    remote = WG["peer" if role == "host" else "host"]
    route = json.loads(run(["ip", "-j", "-4", "route", "get", remote, "from", local]))
    require(route[0]["dev"] == WG_INTERFACE, "Runner peer route does not use WireGuard")
    if role == "host":
        with socket.create_server((local, RENDEZVOUS_PORT)) as server:
            server.settimeout(25 * 60)
            connection, peer = server.accept()
        if peer[0] != remote:
            connection.close()
            raise QualificationError("Unexpected rendezvous peer")
    else:
        deadline = time.monotonic() + 25 * 60
        while True:
            try:
                connection = socket.create_connection((remote, RENDEZVOUS_PORT), timeout=4,
                                                      source_address=(local, 0))
                break
            except OSError:
                require(time.monotonic() < deadline, "Private coordinator did not become available")
                time.sleep(2)
    with connection, connection.makefile("rb", buffering=0) as stream:
        connection.settimeout(115 * 60)

        def exchange(stage, **payload):
            connection.sendall(json.dumps({"stage": stage, **payload}).encode() + b"\n")
            response = stream.readline(65536)
            require(response.endswith(b"\n"), "Incomplete peer rendezvous frame")
            message = json.loads(response)
            require(message.pop("stage", None) == stage, "Unexpected peer rendezvous stage")
            return message

        yield exchange, connection


def create_device_map(private, lanes, settings, role):
    require(set(settings) == set(lanes), "Controller lane allocation mismatch")
    mapping = {}
    ids, urls = set(), set()
    for lane, seat in lanes.items():
        details = settings[lane]
        conn, token = details["connection"], details["token"]
        require(re.fullmatch(r"[a-f0-9]{64}", token), "Malformed controller bearer")
        url = urlsplit(conn["url"])
        if role == "solo":
            require(conn["transport"] == "local" and url.scheme == "http" and
                    url.hostname == "127.0.0.1", "Expected an isolated loopback controller")
        else:
            address = WG["host" if seat % 2 else "peer"]
            require(conn["transport"] == "private" and conn["url"] == f"https://{address}:{CONTROLLER_PORT_BASE + seat}"
                    and isinstance(conn.get("ca_pem"), str), "Expected a pinned private endpoint on WireGuard")
        require(conn["session_id"] not in ids and conn["url"] not in urls, "Duplicate controller")
        ids.add(conn["session_id"])
        urls.add(conn["url"])
        connection_file = private / f"{lane}.connection.json"
        token_file = private / f"{lane}.token"
        write_json(connection_file, conn)
        token_file.write_text(token + "\n")
        mapping[lane] = {"connection": connection_file.name, "token_file": token_file.name}
    manifest = private / "devices.json"
    write_json(manifest, mapping)
    return manifest


def configure_mc_ethernet(stack, role, exchange):
    # Give MCSession an Ethernet ICE candidate before x86Sim snapshots the interfaces.
    peer_role = "peer" if role == "host" else "host"
    local, remote = MC_ADDRESSES[role], MC_ADDRESSES[peer_role]
    ip = ["sudo", "-n", "ip"]
    firewall = ["sudo", "-n", "iptables", "-w", "5"]
    # Linux can match a GRE tunnel even when the ingress device differs from its bound link.
    rule = ["INPUT", "!", "-i", WG_INTERFACE, "-p", "gre", "-d", WG[role],
            "-m", "comment", "--comment", "parlor-qualification-gretap", "-j", "DROP"]
    run([*firewall, "-I", *rule])
    stack.callback(run, [*firewall, "-D", *rule], timeout=10)
    mc_mac = "02:cc:01:00:00:01" if role == "host" else "02:cc:01:00:00:02"
    run([*ip, "link", "add", MC_INTERFACE, "address", mc_mac, "type", "gretap",
         "local", WG[role], "remote", WG[peer_role], "dev", WG_INTERFACE])
    stack.callback(run, [*ip, "link", "del", MC_INTERFACE], timeout=10)
    run([*ip, "addr", "add", f"{local}/30", "brd", "+", "dev", MC_INTERFACE])
    run([*ip, "link", "set", "dev", MC_INTERFACE, "mtu", "1360", "up"])
    # Expose a high-metric default route on en9 (leaving eth0 metric 100 untouched) so
    # Darling NET_RT_DUMP / Apple ICE includes en9 as a routable interface candidate.
    run([*ip, "route", "add", "default", "via", remote, "dev", MC_INTERFACE, "metric", "9000"])
    route = json.loads(run(["ip", "-j", "-4", "route", "get", remote, "from", local]))
    require(route[0]["dev"] == MC_INTERFACE, "Multipeer Ethernet route is unavailable")
    exchange("mc-ethernet-ready")
    run(["ping", "-n", "-I", MC_INTERFACE, "-c", "2", "-w", "10", remote], timeout=12)


def link_recovery(path, remote_lanes, uita):
    """Temporarily block the remote UI TCP ports. Leave the private rendezvous alive."""
    sys.path.insert(0, str(uita))
    from agent import ClientError
    from ui_sdk import LiveUI

    device_map = json.loads(path.read_text())

    def identify(lane):
        details = device_map[lane]
        ui = LiveUI.open(path.parent / details["connection"], path.parent / details["token_file"],
                         timeout=2, retries=0)
        try:
            return ui.identify(force=True)["id"]
        finally:
            ui.close()

    identities = {lane: identify(lane) for lane in remote_lanes}
    ports = ",".join(str(CONTROLLER_PORT_BASE + seat) for seat in remote_lanes.values())
    rule = ["OUTPUT", "-o", WG_INTERFACE, "-d", WG["peer"], "-p", "tcp", "-m", "multiport", "--dports", ports,
            "-m", "comment", "--comment", "parlor-qualification-control-fault", "-j", "DROP"]
    run(["sudo", "iptables", "-I", *rule])
    try:
        for lane in remote_lanes:
            try:
                identify(lane)
            except (ClientError, OSError):
                continue
            raise QualificationError("Controller remained reachable during WireGuard path fault")
    finally:
        run(["sudo", "iptables", "-D", *rule])
    require({lane: identify(lane) for lane in remote_lanes} == identities,
            "Remote controllers did not resume with their original session IDs")
    wireguard_snapshot()


def run_suite(private, evidence, manifest, uita, source, connection, binding, count):
    from parlor_matrix import validate_journey

    output = evidence / "journeys"
    with (private / "journeys.log").open("wb") as log:
        result = subprocess.run(
            [sys.executable, "-B", str(Path(__file__).with_name("parlor-uita-suite.py")),
             "--devices", str(manifest), "--client-dir", str(uita), "--source", str(source),
             "--topology", os.environ["TOPOLOGY"], "--game", os.environ["GAME"], "--out", str(output)],
            stdout=log, stderr=subprocess.STDOUT, timeout=90 * 60,
            pass_fds=(connection.fileno(),) if connection else (),
            env=os.environ | ({"PARLOR_COORDINATOR_FD": str(connection.fileno())} if connection else {}),
        )
    report = output / "report.json"
    require(report.is_file(), "Journey runner produced no sanitized report")
    if result.returncode != 0:
        return False
    validate_journey(json.loads(report.read_text()), os.environ["TOPOLOGY"], count, binding, os.environ["GAME"])
    return True


def qualify(report, temp, evidence):
    private = temp / "parlor-private"
    private.mkdir()
    workspace = Path(os.environ["GITHUB_WORKSPACE"])
    uita, source = workspace / ".deps/ui-test-actions", workspace / ".deps/parlor"
    product = temp / "parlor-app/Parlor.app"
    capabilities = load_module("parlor_capability_helpers",
                               workspace / "scripts/qualification/run-capabilities-qualify.py")
    suite = load_module("parlor_uita_journeys", Path(__file__).with_name("parlor-uita-suite.py"))
    role = os.environ["ROLE"]
    count = int(os.environ["COUNT"])
    require(count in {2, 3, 4, 6, 8} and role in {"solo", "host", "peer"}, "Invalid topology or roster")
    require(count != 8 or role != "solo", "Eight-seat exploration requires two runners")
    game = os.environ["GAME"]
    if game != "all":
        lower, upper = suite.RANGES[game]
        require(lower <= count <= upper, "The requested game does not support this roster")
    lanes = {"host" if seat == 1 else f"p{seat}": seat for seat in range(1, count + 1)}
    owned = {lane: seat for lane, seat in lanes.items()
             if role == "solo" or (role == "host") == bool(seat % 2)}
    remote = {lane: seat for lane, seat in lanes.items() if lane not in owned}
    address = WG.get(role)
    memory = int(Path("/proc/meminfo").read_text().splitlines()[0].split()[1]) // (1024 * 1024)
    require(memory >= 12, "Runner has insufficient memory for x86Sim")
    limits = {
        "X86SIM_MAX_DEVICES": str(len(owned)),
        # 13G on the standard 16G runner, as in the six-guest Compose budget.
        "X86SIM_TOTAL_MEM_MAX": f"{memory - 3}G",
        "X86SIM_MIN_FREE_MEM": "5G",
        "X86SIM_MAX_LOAD": "4x",
    }
    report["seats_on_runner"] = len(owned)
    receipt = suite.binding()
    report.update(binding=receipt, topology=os.environ["TOPOLOGY"], devices=count, game=game)

    with ExitStack() as stack:
        report["phase"] = "network-setup"
        exchange, connection = stack.enter_context(rendezvous(role)) if address else (None, None)
        if exchange:
            boot_id = hashlib.sha256(Path("/proc/sys/kernel/random/boot_id").read_bytes()).hexdigest()
            other = exchange("provenance", boot_id=boot_id, **receipt)
            remote_boot_id = other.pop("boot_id", "")
            require(re.fullmatch(r"[a-f0-9]{64}", remote_boot_id) and remote_boot_id != boot_id
                    and other == receipt, "Runner or artifact provenance mismatch")
            report["separate_runner_verified"] = True
            configure_mc_ethernet(stack, role, exchange)
        if role != "peer":
            broker_token = secrets.token_hex(32)
            broker_address = stack.enter_context(capabilities.broker(address or "127.0.0.1", broker_token, private))
            if exchange:
                exchange("broker", port=broker_address[1], token=broker_token)
        else:
            broker_settings = exchange("broker")
            broker_token = broker_settings["token"]
            port = broker_settings["port"]
            require(re.fullmatch(r"[a-f0-9]{64}", broker_token) and 1024 <= port <= 65535,
                    "Invalid private mDNS broker configuration")
            broker_address = WG["host"], port
        if address:
            peer_role = "peer" if role == "host" else "host"
            advertise_ip = MC_ADDRESSES[role]
            primary_interface, primary_router = MC_INTERFACE, MC_ADDRESSES[peer_role]
        else:
            advertise_ip = json.loads(run(["ip", "-j", "-4", "route", "get", "192.0.2.1"]))[0]["prefsrc"]
            primary_interface, primary_router = None, None

        devices = {}
        for lane in owned:
            report.update(phase="guest-boot", lane=lane)
            # The minute-load average can stay elevated after each preceding boot.
            admission_wait = 300 if devices else 120
            devices[lane] = boot_seat(
                stack, temp, lane, broker_address, broker_token, advertise_ip, limits, report,
                admission_wait=admission_wait, primary_interface=primary_interface,
                primary_router=primary_router, capabilities=capabilities,
            )
        report.pop("lane", None)
        if exchange:
            report["phase"] = "guests-ready"
            exchange("guests-ready")

        local_settings, controls = {}, []
        stack.enter_context(keep_alive(controls))
        for lane, seat in owned.items():
            report.update(phase="controller-start", lane=lane)
            setup, process = start_controller(stack, private, lane, seat, devices[lane], address, product, uita)
            local_settings[lane] = setup
            controls.append(process)
        report.pop("lane", None)

        if exchange:
            report["phase"] = "private-rendezvous"
            other = exchange("controllers", seats=local_settings)
            require(set(other["seats"]) == set(remote), "Unexpected remote controller allocation")

        if role == "peer":
            report["phase"] = "remote-hold"
            from parlor_transport import host_pid, ports
            while True:
                command = exchange("command")
                if "passed" in command:
                    return command["passed"] is True
                pid = host_pid(devices["p2"], BUNDLE, command["p2_pid"])
                exchange("ports", ports=ports(pid))

        passed = False
        try:
            report["phase"] = "controller-preflight"
            settings = local_settings | other["seats"] if exchange else local_settings
            manifest = create_device_map(private, lanes, settings, role)
            if exchange:
                link_recovery(manifest, remote, uita)
                report["wireguard_control_recovered"] = True
            report["phase"] = "multiplayer-journeys"
            passed = run_suite(private, evidence, manifest, uita, source, connection, receipt, count)
        finally:
            if exchange:
                exchange("command", passed=passed)
        return passed


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise SystemExit("Run this qualification in GitHub Actions.")
    os.umask(0o077)
    temp = Path(os.environ["RUNNER_TEMP"])
    evidence = temp / "parlor-evidence"
    report = {"role": os.environ["ROLE"], "phase": "preflight", "status": "failed"}
    try:
        if qualify(report, temp, evidence):
            report["status"] = "passed"
    except QualificationError as error:
        report["reason"] = str(error)
    except (Exception, KeyboardInterrupt) as error:
        report["error_type"] = type(error).__name__
    finally:
        write_json(evidence / "runner.json", report)
        print(f"Parlor {report['role']}: {report['status']} at {report['phase']}", flush=True)
    return 0 if report["status"] == "passed" else 1


def cancel(_signal, _frame):
    raise KeyboardInterrupt


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, cancel)
    raise SystemExit(main())
