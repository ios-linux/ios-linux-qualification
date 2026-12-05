"""Count IPv4 DTLS 1.2/1.0 application records on a live Parlor socket pair."""
from collections import Counter
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import select
import socket
import subprocess
import sys


def host_pid(phone, bundle, guest_pid):
    state = json.loads(subprocess.check_output(
        ["x86sim", "--phone", phone, "app-state", bundle, "--json"], timeout=20))
    app, = state["apps"]
    process, = app["processes"]
    pid = process["host_pid"]
    if (state["schema"] != 1 or state["phone"] != phone or app["bundle_id"] != bundle
            or app["running"] is not True or type(guest_pid) is not int or guest_pid <= 0
            or process["pid"] != guest_pid or type(pid) is not int or pid <= 0):
        raise RuntimeError("App state did not identify the Parlor process on this runner")
    return pid


def ports(pid):
    output = subprocess.check_output(["sudo", "-n", "ss", "-Huanp"], text=True, timeout=20)
    result = set()
    for line in output.splitlines():
        fields = line.split()
        if re.search(rf"\bpid={int(pid)},", line):
            result.add(int(fields[3].rsplit(":", 1)[1]))
    if not result:
        raise RuntimeError("Parlor process has no identifiable UDP socket")
    return sorted(result)


def remote_ports(pid):
    # The parent and child take turns using the authenticated runner rendezvous.
    with socket.socket(fileno=os.dup(int(os.environ["PARLOR_COORDINATOR_FD"]))) as conn:
        conn.settimeout(60)
        with conn.makefile("rb", buffering=0) as stream:
            for request in ({"stage": "command", "p2_pid": pid}, {"stage": "ports"}):
                conn.sendall(json.dumps(request).encode() + b"\n")
                reply = json.loads(stream.readline(65536))
                if reply["stage"] != request["stage"]:
                    raise RuntimeError("Unexpected socket ownership response")
            peer_ports = reply["ports"]
            if (not isinstance(peer_ports, list) or not peer_ports
                    or any(type(port) is not int or not 1 <= port <= 65535 for port in peer_ports)):
                raise RuntimeError("Invalid peer UDP port list")
            return peer_ports


def wg():
    key, rx, tx = subprocess.check_output(
        ["sudo", "-n", "wg", "show", "ui-wg", "transfer"], text=True).split()
    return key, int(rx), int(tx)


def endpoint_pair(ip):
    if len(ip) < 41 or ip[0] >> 4 != 4 or ip[9] != 17 or int.from_bytes(ip[6:8], "big") & 0x3fff:
        return
    offset = (ip[0] & 15) * 4
    udp = ip[offset:int.from_bytes(ip[2:4], "big")]
    record = udp[8:int.from_bytes(udp[4:6], "big")]
    while len(record) >= 13:
        size = int.from_bytes(record[11:13], "big")
        if size == 0 or size + 13 > len(record):
            return
        if (record[0] == 23 and record[1:3] in (b"\xfe\xff", b"\xfe\xfd")
                and record[3:5] != b"\0\0"):
            return ((socket.inet_ntoa(ip[12:16]), int.from_bytes(udp[:2], "big")),
                    (socket.inet_ntoa(ip[16:20]), int.from_bytes(udp[2:4], "big")))
        record = record[13 + size:]


def observe(interface, local, peer, remote):
    counts = Counter()
    with socket.socket(socket.AF_PACKET, socket.SOCK_DGRAM, socket.htons(0x0003)) as capture:
        capture.bind((interface, 0x0003))
        print("ready", flush=True)
        while True:
            ready, _, _ = select.select([capture, sys.stdin], [], [])
            if sys.stdin in ready:
                break
            frame, address = capture.recvfrom(65535)
            if address[1] != 0x0800:
                continue
            pair = endpoint_pair(frame)
            if not pair or address[2] == socket.PACKET_OUTGOING and interface == "lo":
                continue
            src, dst = pair
            for a, b in ((src, dst), (dst, src)):
                if a[1] in local and b[1] in peer and (not remote or b[0] == remote):
                    counts[src, dst] += 1
                    break
    for (a, b), tx in counts.items():
        if a != b and a[1] in local and b[1] in peer and (not remote or b[0] == remote) and counts[b, a]:
            return {"dtls_tx": tx, "dtls_rx": counts[b, a]}
    raise RuntimeError("Missing bidirectional Parlor DTLS application data")


@contextmanager
def during_play(host, peer, topology):
    cross = topology == "cross-runner-wireguard"
    interface = "ui-wg" if cross else "lo"
    host_guest_pid, peer_guest_pid = host.tag(), peer.tag()
    local = ports(host.linux_pid(host_guest_pid))
    peer_ports = remote_ports(peer_guest_pid) if cross else ports(peer.linux_pid(peer_guest_pid))
    if not cross:
        shared = set(local) & set(peer_ports)
        local = sorted(set(local) - shared)
        peer_ports = sorted(set(peer_ports) - shared)
    before = wg() if cross else None
    args = [interface, local, peer_ports, "10.204.0.2" if cross else None]
    with subprocess.Popen(["sudo", "-n", sys.executable, "-B", str(Path(__file__).resolve()),
                           json.dumps(args)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True) as process:
        try:
            if process.stdout.readline().strip() != "ready":
                raise RuntimeError("DTLS capture failed to start")
            result = {"interface": interface}
            yield result
        finally:
            process.stdin.close()
        process.wait(timeout=15)
        if process.returncode:
            raise RuntimeError("DTLS capture failed")
        result.update(json.load(process.stdout))
    if host.tag() != host_guest_pid or peer.tag() != peer_guest_pid:
        raise RuntimeError("Parlor process changed during captured gameplay")
    if cross:
        key, rx, tx = wg()
        if key != before[0] or rx <= before[1] or tx <= before[2]:
            raise RuntimeError("WireGuard peer did not transfer in both directions")
        result.update(wg_rx_bytes=rx - before[1], wg_tx_bytes=tx - before[2])


if __name__ == "__main__":
    print(json.dumps(observe(*json.loads(sys.argv[1]))))
