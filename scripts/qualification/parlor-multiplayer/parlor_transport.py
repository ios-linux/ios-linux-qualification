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

WG_INTERFACE = "ui-wg"
MC_INTERFACE = "ui-mc"
MC_ADDRESSES = {"host": "10.204.1.1", "peer": "10.204.1.2"}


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


def wireguard_snapshot():
    command = ["sudo", "-n", "wg", "show", WG_INTERFACE]
    handshake_key, handshake = subprocess.check_output(
        [*command, "latest-handshakes"], text=True, timeout=20).split()
    key, rx, tx = subprocess.check_output(
        [*command, "transfer"], text=True, timeout=20).split()
    handshake, rx, tx = int(handshake), int(rx), int(tx)
    if key != handshake_key or min(handshake, rx, tx) <= 0:
        raise RuntimeError("WireGuard lacks a handshake and bidirectional witness")
    return key, handshake, rx, tx


def endpoint_pair(ip):
    if len(ip) < 42 or ip[0] >> 4 != 4 or ip[9] != 17 or int.from_bytes(ip[6:8], "big") & 0x3fff:
        return
    offset = (ip[0] & 15) * 4
    total = int.from_bytes(ip[2:4], "big")
    if not 20 <= offset <= total - 22 or total > len(ip):
        return
    udp = ip[offset:total]
    if int.from_bytes(udp[4:6], "big") != len(udp):
        return
    record = udp[8:]
    while len(record) >= 13:
        size = int.from_bytes(record[11:13], "big")
        if size == 0 or size + 13 > len(record):
            return
        if (record[0] == 23 and record[1:3] in (b"\xfe\xff", b"\xfe\xfd")
                and record[3:5] != b"\0\0"):
            return ((socket.inet_ntoa(ip[12:16]), int.from_bytes(udp[:2], "big")),
                    (socket.inet_ntoa(ip[16:20]), int.from_bytes(udp[2:4], "big")))
        record = record[13 + size:]


def observe(interface, local, peer, addresses):
    counts = Counter()
    endpoints = tuple(addresses)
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
            if not pair:
                continue
            src, dst = pair
            outgoing = address[2] == socket.PACKET_OUTGOING
            if endpoints:
                if (src[0], dst[0]) != (endpoints if outgoing else endpoints[::-1]):
                    continue
            elif outgoing:
                continue  # Loopback exposes each logical packet twice.
            if ((src[1] in local and dst[1] in peer) or (dst[1] in local and src[1] in peer)):
                counts[src, dst] += 1
    for (a, b), tx in counts.items():
        if (a != b and a[1] in local and b[1] in peer and counts[b, a]
                and (not endpoints or (a[0], b[0]) == endpoints)):
            return {"dtls_tx": tx, "dtls_rx": counts[b, a]}
    raise RuntimeError("Missing bidirectional Parlor DTLS application data")


@contextmanager
def during_play(host, peer, topology):
    cross = topology == "cross-runner-wireguard"
    interface = MC_INTERFACE if cross else "lo"
    host_guest_pid, peer_guest_pid = host.tag(), peer.tag()
    local = ports(host.linux_pid(host_guest_pid))
    peer_ports = remote_ports(peer_guest_pid) if cross else ports(peer.linux_pid(peer_guest_pid))
    if not cross:
        shared = set(local) & set(peer_ports)
        local = sorted(set(local) - shared)
        peer_ports = sorted(set(peer_ports) - shared)
    before = wireguard_snapshot() if cross else None
    addresses = [MC_ADDRESSES["host"], MC_ADDRESSES["peer"]] if cross else []
    args = [interface, local, peer_ports, addresses]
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
    if cross:
        before_key, before_handshake, before_rx, before_tx = before
        key, handshake, rx, tx = wireguard_snapshot()
        if key != before_key or handshake < before_handshake:
            raise RuntimeError("WireGuard peer or handshake changed unexpectedly")
        if rx <= before_rx or tx <= before_tx:
            raise RuntimeError("WireGuard peer did not transfer in both directions")
        result.update(wg_interface=WG_INTERFACE, wg_handshake=handshake,
                      wg_rx_bytes=rx - before_rx, wg_tx_bytes=tx - before_tx)
    if host.tag() != host_guest_pid or peer.tag() != peer_guest_pid:
        raise RuntimeError("Parlor process changed during captured gameplay")


if __name__ == "__main__":
    print(json.dumps(observe(*json.loads(sys.argv[1]))))
