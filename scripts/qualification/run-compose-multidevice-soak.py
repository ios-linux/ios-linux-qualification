#!/usr/bin/env python3
"""Measure concurrent Compose graphics on a standard GitHub-hosted Ubuntu runner."""

import argparse
from collections import Counter, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import mmap
import os
from pathlib import Path
import re
import shutil
import signal
import struct
import subprocess
import threading
import time


BUNDLE = "org.ioslinuxqualification.compose"
RUNTIME_BUILD = "24B8117"
INTERVAL = 15
CLOCK = "graphics-compose-clock.csv.partial"
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
PROC = Path("/proc")
KERNEL_FAULT = re.compile(
    r"segfault|out of memory|oom.kill|killed process|general protection|vk_error_device_lost|"
    r"(?:mtlvk|metalhostd|llvmpipe|lavapipe|vulkan|gpu|drm).{0,100}"
    r"(?:fault|hang|reset|timed out|device lost|trap|error|failed)", re.I,
)
RENDERER_FAULT = re.compile(
    r"panicked at|VK_ERROR_DEVICE_LOST|DEVICE LOST|vulkan driver fault|mtlvk hang: .*?FAILED|"
    r"mtlvk: no Vulkan device|segmentation fault|llvmpipe.{0,100}(?:fault|crash|hang)|"
    r"out of memory|oom.kill", re.I,
)
FIXTURE_LABEL = re.compile(
    r"^(?:Compose · (?:Detail|Feed|Filter options|Notification)|Navigate \d|Article \d|"
    r"Topic \d|Apply filters$|Continue browsing articles$|Filters$|Dialog$)"
)
HZ = os.sysconf("SC_CLK_TCK")
PAGE_KIB = os.sysconf("SC_PAGE_SIZE") // 1024


def command(*argv, timeout=30, log=None, cwd=None):
    result = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, errors="replace", timeout=timeout)
    if log:
        log.write_text(result.stdout + result.stderr)
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"{' '.join(map(str, argv[:5]))} exited {result.returncode}: {detail[-350:]}")
    return result.stdout.strip()


def read(path):
    try:
        return path.read_text(errors="replace")
    except OSError:
        return ""


def distribution(values):
    values = sorted(value for value in values if value is not None)
    if not values:
        return {"n": 0, "p50": None, "p95": None, "p99": None, "max": None}
    return {"n": len(values), **{
        f"p{p}": round(values[math.ceil(p * len(values) / 100) - 1], 3) for p in (50, 95, 99)
    }, "max": round(values[-1], 3)}


def proc_stat(pid):
    head, delimiter, tail = read(PROC / str(pid) / "stat").rpartition(")")
    fields = tail.split()
    if not delimiter or len(fields) < 22 or fields[0] in ("Z", "X"):
        return None
    return {"pid": int(pid), "name": head.partition("(")[2], "ppid": int(fields[1]),
            "start_ticks": int(fields[19]), "cpu_ticks": int(fields[11]) + int(fields[12]),
            "rss_kib": int(fields[21]) * PAGE_KIB}


def process_identity(process):
    return process["pid"], process["start_ticks"]


class Device:
    def __init__(self, name, evidence):
        self.name = name
        self.evidence = evidence / name
        self.evidence.mkdir()
        self.path = None
        self.container = None
        self.scope = ""
        self.ring = RUNTIME / f"x86sim-a64-{name}-simfb.ring"

    def phone(self, *argv, **kwargs):
        return command("x86sim", "--phone", self.name, *argv, **kwargs)

    def prepare(self, fixture):
        command("x86sim", "device", "create", "--model", "iPhone 17 Pro", "--ios", RUNTIME_BUILD,
                self.name, timeout=180, log=self.evidence / "create.log")
        self.path = Path(command("x86sim", "device", "path", self.name)).resolve(strict=True)
        command("x86sim", "fidelity", self.name, "fast", log=self.evidence / "fidelity.log")
        boot = command("x86sim", "start", self.name, "--wait", "120", timeout=300,
                       log=self.evidence / "boot.log")
        self.phone("wait", "home", "600", timeout=620, log=self.evidence / "home.log")
        match = re.search(r"^booting \(pid (\d+)\)$", boot, re.M)
        if match:
            group = read(PROC / match[1] / "cgroup").partition("0::")[2].strip()
            if group.endswith(f"/x86sim.slice/x86sim-{match[1]}.scope"):
                self.scope = group
        self.phone("install", str(fixture), timeout=180, log=self.evidence / "install.log")
        container = Path(self.phone("get_app_container", BUNDLE, "data"))
        self.container = container.resolve(strict=True)
        if not container.is_absolute() or not self.container.is_dir() or not self.container.is_relative_to(self.path):
            raise ValueError(f"{self.name} app data container escaped its device")

    def launch(self, seconds, label):
        self.phone("launch", "--terminate-running-process", "--env", "QUALIFICATION_GRAPHICS_MODE=compose",
                   "--env", f"QUALIFICATION_GRAPHICS_SECONDS={seconds + 260}", BUNDLE,
                   timeout=85, log=self.evidence / f"{label}.log")

    def clock_tail(self):
        filename = self.container / "Documents" / CLOCK
        with filename.open("rb") as handle:
            file = os.fstat(handle.fileno())
            handle.seek(max(0, file.st_size - 4096))
            tail = handle.read(4096).split(b"\n")[:-1]
        if len(tail) < 2 or not tail[-1].isdigit():
            raise ValueError("Compose clock has no complete frame-clock batch")
        return {"inode": file.st_ino, "bytes": file.st_size, "frame_clock_ns": int(tail[-1])}

    def probe(self):
        start = time.monotonic()
        result = {"started_monotonic_s": start}
        try:
            tree = json.loads(self.phone("snapshot", "--json", timeout=7))
            visible = [e.get("label") or "" for e in tree["elements"]
                       if e.get("app") == BUNDLE and not (e.get("offscreen") or e.get("covered") or e.get("ocr"))]
            labels = sorted({label for label in visible if FIXTURE_LABEL.match(label)})
            if not labels:
                raise ValueError("No visible native AX label from the Compose graphics workload")
            app, = json.loads(self.phone("app-state", BUNDLE, "--json", timeout=6))["apps"]
            entries = app.get("processes", [])
            if not app["running"] or any(e.get("state") in ("suspended", "background") for e in entries):
                raise ValueError("Compose app is not running in the foreground")
            pid, = {int(entry["host_pid"]) for entry in entries if entry.get("host_pid")}
            process = proc_stat(pid)
            if process is None:
                raise ValueError("Compose host process is missing")
            result.update(labels=labels, app_identity=process_identity(process), clock=self.clock_tail())
        except (OSError, ValueError, RuntimeError, KeyError, subprocess.SubprocessError) as exc:
            result["error"] = str(exc)
        finish = time.monotonic()
        result.update(finished_monotonic_s=finish, latency_ms=(finish - start) * 1000)
        return result

    def ready(self, stop, seconds, prior_clock=None):
        deadline = time.monotonic() + seconds
        last = {}
        while not stop.is_set() and time.monotonic() < deadline:
            last = self.probe()
            if "error" not in last:
                if prior_clock is None or last["clock"]["inode"] != prior_clock["inode"]:
                    return last
                last["error"] = "Previous app's Compose clock is still present"
            stop.wait(.5)
        raise TimeoutError(f"{self.name} never produced native AX and a Compose clock batch: {last.get('error')}")


class RingObserver:
    """Read the SIMFB v3 frame ring using the paired A/B observer's header and slot protocol."""

    def __init__(self, device):
        self.path = device.ring
        self.file = self.path.open("r+b")
        try:
            self.ring = mmap.mmap(self.file.fileno(), 0)
            magic, version, self.slots, self.slot_bytes = struct.unpack_from("<4sIII", self.ring)
            if (magic != b"SFBR" or version != 3 or not 1 <= self.slots <= 4
                    or not self.slot_bytes or len(self.ring) < 4096 + self.slots * self.slot_bytes):
                raise ValueError(f"Invalid SIMFB v3 ring at {self.path}")
        except Exception:
            self.close()
            raise
        self.inode = os.fstat(self.file.fileno()).st_ino
        self.sequence = struct.unpack_from("<Q", self.ring, 32)[0]
        self.next_keepalive = 0
        self.rows = deque()
        self.last_wall_ns = 0

    def close(self):
        if hasattr(self, "ring"):
            self.ring.close()
        self.file.close()

    def capture(self, now):
        if now >= self.next_keepalive:
            if self.path.stat().st_ino != self.inode:
                raise ValueError(f"Publisher replaced {self.path.name}")
            struct.pack_into("<Q", self.ring, 48, time.time_ns() + 3_000_000_000)
            self.next_keepalive = now + 1
        newest = struct.unpack_from("<Q", self.ring, 32)[0]
        if newest < self.sequence:
            raise ValueError(f"SIMFB sequence regressed in {self.path.name}")
        if newest == self.sequence:
            return
        slots = sorted((struct.unpack_from("<QQIIII", self.ring, 64 + slot * 32), slot)
                       for slot in range(self.slots))
        for record, slot in slots:
            seq, wall_ns, width, height, stride, age_us = record
            if not self.sequence < seq <= newest:
                continue
            fingerprint = None
            fault = None
            if width < 160 or height < 160 or stride < width * 4 or stride * height > self.slot_bytes or not wall_ns:
                fault = "invalid_frame"
            else:
                base = 4096 + slot * self.slot_bytes
                # Sample the viewport interior to avoid status-bar-only changes.
                x_offsets = [4 * (width * x // 40) for x in range(2, 39)]
                pixels = b"".join(
                    self.ring[row + x:row + x + 3]
                    for y in range(2, 18)
                    for row in (base + height * y // 20 * stride,)
                    for x in x_offsets
                )
                if all(max(c) - min(c) < 8 for c in (pixels[k::3] for k in range(3))):
                    fault = "blank_or_uniform"
                else:
                    fingerprint = hashlib.blake2b(pixels, digest_size=12).hexdigest()
            if record != struct.unpack_from("<QQIIII", self.ring, 64 + slot * 32):
                continue  # The slot was overwritten while its pixels were being read.
            if not wall_ns or wall_ns < self.last_wall_ns:
                raise ValueError(f"Invalid SIMFB publication timestamp in {self.path.name}")
            self.last_wall_ns = wall_ns
            self.rows.append((wall_ns / 1e9, seq, wall_ns, age_us, fingerprint, fault))
            self.sequence = seq

    def window(self, start, end):
        rows = []
        while self.rows and self.rows[0][2] <= end:
            row = self.rows.popleft()
            if row[2] > start:
                rows.append(row)
        return rows


def capture_rings(rings, stop, failures):
    while not stop.is_set():
        now = time.monotonic()
        for name, ring in rings.items():
            if name not in failures:
                try:
                    ring.capture(now)
                except (OSError, ValueError, struct.error) as exc:
                    failures[name] = str(exc)
        stop.wait(.005)


def frame_metrics(rows, previous, start, end):
    series = ([previous] if previous else []) + rows
    pairs = list(zip(series, series[1:]))
    cadence = [(b[2] - a[2]) / 1e6 for a, b in pairs if b[1] == a[1] + 1 and b[2] > a[2]]
    age = [r[3] / 1000 for r in rows if not r[5] and r[3] > 0]
    fingerprints = {r[4] for r in rows if r[4]}
    # Observed screen-content transitions are a sampled lower bound.
    changes = sum(bool(a[4] and b[4] and a[4] != b[4]) for a, b in pairs)
    gaps = [b[0] - a[0] for a, b in pairs]
    gaps.extend([rows[0][0] - start, end - rows[-1][0]] if rows else [end - start])
    metrics = {
        "observed_publications": len(rows),
        "observed_publication_fps": len(rows) / (end - start),
        "unobserved_sequences": sum(max(0, b[1] - a[1] - 1) for a, b in pairs),
        "nonmonotonic_publisher_timestamps": sum(b[2] < a[2] for a, b in pairs if a[2] and b[2]),
        "sampled_pixel_signatures": len(fingerprints),
        "sampled_pixel_changes": changes,
        "sampled_pixel_changes_per_second": changes / (end - start),
        "frame_faults": dict(Counter(r[5] for r in rows if r[5])),
        "publication_interval_ms": distribution(cadence),
        "renderer_frame_age_ms": distribution(age),
        "max_observed_publication_gap_s": max(gaps),
    }
    return metrics, cadence, age


def resources(devices, app_owners, previous):
    now = time.monotonic()
    stats = [proc_stat(path.name) for path in PROC.iterdir() if path.name.isdecimal()]
    stats = {p["pid"]: p for p in stats if p is not None}
    owners = {}
    paths = {str(d.path): d.name for d in devices}
    scopes = {d.scope: d.name for d in devices if d.scope}
    renderer_clients = defaultdict(set)
    renderers = {}
    for pid, process in stats.items():
        folder = PROC / str(pid)
        cgroup = read(folder / "cgroup").partition("0::")[2].strip()
        owner = app_owners.get(process_identity(process))
        if owner is None:
            owner = next((d for scope, d in scopes.items()
                          if cgroup == scope or cgroup.startswith(scope + "/")), None)
        if owner is None or process["name"] in ("mtlvk", "darlingserver"):
            env = dict(item.split("=", 1) for item in read(folder / "environ").split("\0") if "=" in item)
            owner = owner or paths.get(env.get("A64_DEVICE"))
            socket = env.get("X86SIM_MTLVK_SOCKET")
            if socket and process["name"] == "darlingserver" and owner:
                renderer_clients[str(Path(socket).resolve())].add(owner)
        if process["name"] in ("launchd_sim", "mtlvk"):
            argv = read(folder / "cmdline").split("\0")
            if process["name"] == "launchd_sim" and owner is None:
                owner = next((d for path, d in paths.items()
                              if any(f"{path}/data/var/run/launchd_bootstrap.plist" in arg for arg in argv)), None)
            if process["name"] == "mtlvk":
                if len(argv) > 1 and argv[1].endswith(".sock"):
                    try:
                        socket = (folder / "cwd").resolve(strict=True) / argv[1]
                    except OSError:
                        pass
                renderers[pid] = str(Path(socket).resolve()) if socket else None
                process["lp_num_threads"] = env.get("LP_NUM_THREADS")
                process["llvmpipe_threads"] = sum(
                    read(task / "comm").startswith("llvmpipe") for task in (folder / "task").glob("*")
                )
        if owner:
            owners[pid] = owner
    tracked = []
    for pid, process in stats.items():
        owner = None
        parent = pid
        while parent in stats and parent > 1:
            if parent in owners:
                owner = owners[parent]
                break
            next_parent = stats[parent]["ppid"]
            if next_parent == parent:
                break
            parent = next_parent
        if pid in renderers:
            clients = sorted(renderer_clients[renderers[pid]])
            process["devices_served"] = clients
            owner = clients[0] if len(clients) == 1 else "host-shared" if clients else owner or "unattributed-renderer"
        if owner:
            process["device"] = owner
            tracked.append(process)
    cpu = list(map(int, read(PROC / "stat").splitlines()[0].split()[1:9]))
    total, idle = sum(cpu), sum(cpu[3:5])
    memory = dict(re.findall(r"^(MemTotal|MemAvailable|SwapTotal|SwapFree):\s+(\d+)", read(PROC / "meminfo"), re.M))
    vmstat = dict(line.split() for line in read(PROC / "vmstat").splitlines())
    host = {"sample_monotonic_s": now, "cpu_busy_pct": None,
            "memory_used_kib": int(memory["MemTotal"]) - int(memory["MemAvailable"]),
            "memory_available_kib": int(memory["MemAvailable"]),
            "swap_used_kib": int(memory["SwapTotal"]) - int(memory["SwapFree"]),
            "tracked_process_rss_kib_sum": sum(p["rss_kib"] for p in tracked),
            "oom_kill_count": int(vmstat["oom_kill"]), "load_average": os.getloadavg()}
    state = (now, total, idle, {process_identity(p): p["cpu_ticks"] for p in tracked}, host["oom_kill_count"])
    if previous and total > previous[1]:
        host["cpu_busy_pct"] = 100 * (1 - (idle - previous[2]) / (total - previous[1]))
        host["oom_kills_since_previous_sample"] = host["oom_kill_count"] - previous[4]
    for process in tracked:
        identity = process_identity(process)
        before = previous[3].get(identity) if previous else None
        process["cpu_pct_one_core"] = (100 * (process["cpu_ticks"] - before) / HZ / (now - previous[0])
                                       if before is not None else None)
    return host, tracked, state


class Diagnostics:
    def __init__(self):
        self.kernel = Counter()
        self.log_offsets = {}
        self.crash_paths = set()

    def sample(self, devices, processes):
        kernel = Counter(hashlib.sha256(line.encode()).digest() for line in command("sudo", "-n", "dmesg", timeout=5).splitlines()
                         if KERNEL_FAULT.search(line))
        faults = {"kernel": sum((kernel - self.kernel).values()), "renderer": 0,
                  "oversized_renderer_lines": 0, "guest_crashes": 0}
        self.kernel = kernel
        cache = Path(os.environ["X86SIM_CACHE"])
        logs = {cache / f"launcher-boot-device-a64-{d.name}.log" for d in devices}
        for p in processes:
            if p["name"] != "mtlvk":
                continue
            try:
                log = (PROC / str(p["pid"]) / "fd/2").resolve(strict=True)
                if log.is_file():
                    logs.add(log)
            except OSError:
                pass
        for path in sorted(logs):
            if not path.is_file():
                continue
            with path.open("rb") as handle:
                info = os.fstat(handle.fileno())
                identity = info.st_dev, info.st_ino
                offset, partial, oversized = self.log_offsets.get(identity, (0, b"", False))
                if offset > info.st_size:
                    offset, partial, oversized = 0, b"", False
                handle.seek(offset)
                # Read up to the snapshot size. Count and skip oversized lines once.
                while handle.tell() < info.st_size:
                    piece = handle.readline(min(8192, info.st_size - handle.tell()))
                    if not piece:
                        break
                    if not oversized:
                        if len(partial) + len(piece) > 65536:
                            faults["oversized_renderer_lines"] += 1
                            oversized = True
                            partial = b""
                        else:
                            partial += piece
                    if piece.endswith(b"\n"):
                        if not oversized and RENDERER_FAULT.search(partial.decode(errors="replace")):
                            faults["renderer"] += 1
                        partial, oversized = b"", False
                self.log_offsets[identity] = handle.tell(), partial, oversized
        for d in devices:
            if d.path is None:
                continue
            for prefix in ("data/Library/Logs", "data/var/mobile/Library/Logs"):
                for location in ("CrashReporter", "DiagnosticReports"):
                    for path in (d.path / prefix / location).rglob("*"):
                        if path.suffix not in (".ips", ".crash") or path in self.crash_paths:
                            continue
                        self.crash_paths.add(path)
                        faults["guest_crashes"] += 1
        return faults


def renderer_timings(processes, baselines):
    """Read one process-wide mtlvk metrics dump per renderer when SIGUSR1 is supported."""
    output = []
    requests = []
    for process in processes:
        if process["name"] != "mtlvk":
            continue
        pid, start_ticks = process_identity(process)
        row = {"pid": pid, "start_ticks": start_ticks, "device": process["device"],
               "devices_served": process["devices_served"], "mean_vk_submit_call_ms": None}
        output.append(row)
        folder = PROC / str(pid)
        try:
            caught = re.search(r"^SigCgt:\s+([a-f\d]+)$", read(folder / "status"), re.M | re.I)
            if not caught or not int(caught[1], 16) & (1 << (signal.SIGUSR1 - 1)):
                row["status"] = "metrics_signal_unavailable"
                continue
            log = (folder / "fd/2").resolve(strict=True)
            if not log.is_file() or not log.match("*mtlvk*.log"):
                row["status"] = "metrics_log_unavailable"
                continue
            offset = log.stat().st_size
            fd = os.pidfd_open(pid)
            try:
                current = proc_stat(pid)
                if not current or process_identity(current) != (pid, start_ticks):
                    raise ProcessLookupError(pid)
                signal.pidfd_send_signal(fd, signal.SIGUSR1)
            finally:
                os.close(fd)
            requests.append((row, log, offset))
        except OSError as exc:
            row.update(status="metrics_request_failed", detail=str(exc))
    deadline = time.monotonic() + 2
    for row, log, offset in requests:
        try:
            with log.open("rb") as handle:
                handle.seek(offset)
                while True:
                    raw = handle.readline()
                    if raw.endswith(b"\n") and b"mtlvk metrics:" in raw:
                        fields = {k.decode(): int(v) for k, v in re.findall(
                            rb"\b(submissions|submit_call_nanos)\s*:\s*(\d+)", raw
                        )}
                        if len(fields) == 2:
                            identity = row["pid"], row["start_ticks"]
                            now = time.monotonic()
                            previous = baselines.get(identity)
                            baselines[identity] = now, fields
                            row.update(status="baseline", counters=fields)
                            if previous:
                                diff = {k: v - previous[1][k] for k, v in fields.items()}
                                row.update(status="no_valid_interval", interval_seconds=now - previous[0])
                                if diff["submissions"] > 0 and diff["submit_call_nanos"] >= 0:
                                    row.update(status="measured", submissions=diff["submissions"],
                                               mean_vk_submit_call_ms=diff["submit_call_nanos"] / diff["submissions"] / 1e6)
                            break
                    if time.monotonic() >= deadline:
                        row["status"] = "metrics_dump_missing"
                        break
                    if not raw.endswith(b"\n"):
                        handle.seek(-len(raw), os.SEEK_CUR)
                        time.sleep(.025)
        except OSError as exc:
            row.update(status="metrics_read_failed", detail=str(exc))
    return output


def restart_device(device, active_seconds, baseline, stop, record):
    record["started_monotonic_s"] = time.monotonic()
    record["started_unix_ns"] = time.time_ns()
    try:
        device.launch(active_seconds, "restart")
        probe = device.ready(stop, 120, prior_clock=baseline["clock"])
        if probe["app_identity"] == baseline["app_identity"]:
            raise ValueError("Restart did not replace the target app process")
        record["probe"] = probe
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        record["error"] = str(exc)
    finally:
        record["finished_unix_ns"] = time.time_ns()
        record["finished_monotonic_s"] = time.monotonic()


def clock_progressed(prior, new):
    return (new["inode"] == prior["inode"] and new["bytes"] > prior["bytes"]
            and new["frame_clock_ns"] > prior["frame_clock_ns"])


def active_run(args, devices, report, diagnostics, output, stop):
    errors = report["errors"]
    target = devices[0]
    restart = report["restart"] = {"device": target.name, "peer_overlap": []}
    restart_at = max(INTERVAL, (args.seconds // 2 // INTERVAL) * INTERVAL)
    restart_job = None
    rings = {}
    thread = None
    failures = {}
    previous_frame = {}
    previous_probe = {}
    frame_intervals, frame_ages = defaultdict(list), defaultdict(list)
    renderer_baselines = {}
    suspended_probes = 0
    recovery_pixels = False
    peer_restart_pixels = defaultdict(set)
    samples = []
    try:
        for d in devices:
            rings[d.name] = RingObserver(d)
        thread = threading.Thread(target=capture_rings, args=(rings, stop, failures))
        thread.start()
        with ThreadPoolExecutor(max_workers=len(devices) + 2) as pool:
            boot_probes = {d.name: pool.submit(d.ready, stop, 180) for d in devices}
            previous_probe = {name: job.result() for name, job in boot_probes.items()}
            baseline_probes = previous_probe.copy()
            report["baseline_probes"] = baseline_probes
            owners = {p["app_identity"]: name for name, p in baseline_probes.items()}
            host, procs, prior_resources = resources(devices, owners, None)
            baseline_renderers = {process_identity(p) for p in procs if p["name"] == "mtlvk"}
            if not baseline_renderers:
                raise ValueError("No mtlvk process while the Compose graphics workloads are active")
            boot_faults = diagnostics.sample(devices, procs)
            report["pre_window_faults"] = boot_faults
            if any(boot_faults.values()) or host["oom_kill_count"] != report["oom_kill_count_before_boot"]:
                errors.append("Kernel, guest crash, renderer or OOM evidence during guest preparation")
            report["baseline_renderer_timings"] = renderer_timings(procs, renderer_baselines)
            zero = time.monotonic()
            report["active_started_unix_ns"] = time.time_ns()
            ticks = list(range(INTERVAL, args.seconds, INTERVAL)) + [args.seconds]
            if ticks[-1] - ticks[-2] < 12:
                del ticks[-2]  # Merge the tail so it spans a full fixture flush.
            lo = zero
            wall_lo = report["active_started_unix_ns"]
            try:
                for tick in ticks:
                    wall_hi = report["active_started_unix_ns"] + tick * 1_000_000_000
                    hi = zero + tick
                    time.sleep(max(0, hi - time.monotonic()))
                    lag = time.monotonic() - hi
                    tick_errors = []
                    if lag >= INTERVAL:
                        tick_errors.append(f"15-second collection started {lag:.1f}s late")
                    if tick == restart_at:
                        restart_job = pool.submit(restart_device, target, args.seconds,
                                                  baseline_probes[target.name], stop, restart)
                    pending = restart_job is not None and not restart_job.done()
                    jobs = {d.name: pool.submit(d.probe) for d in devices if d != target or not pending}
                    last_owners = {p["app_identity"]: name for name, p in previous_probe.items()}
                    host, procs, prior_resources = resources(devices, last_owners, prior_resources)
                    timing = pool.submit(renderer_timings, procs, renderer_baselines)
                    faults = diagnostics.sample(devices, procs)
                    if any(faults.values()) or host.get("oom_kills_since_previous_sample", 0):
                        tick_errors.append("Kernel, guest crash, renderer or OOM evidence")
                    if {process_identity(p) for p in procs if p["name"] == "mtlvk"} != baseline_renderers:
                        tick_errors.append("Renderer PID/start-time set changed")
                    row = {"kind": "interval", "start_s": lo - zero, "end_s": tick, "schedule_lag_s": lag,
                           "host": host, "processes": procs, "faults": faults, "devices": {},
                           "errors": tick_errors}
                    for d in devices:
                        name = d.name
                        old = previous_probe[name]
                        probe = jobs[name].result() if name in jobs else {"status": "planned_restart"}
                        issues = []
                        ready = restart.get("probe")
                        if d == target and ready and probe.get("app_identity") == ready["app_identity"]:
                            if old["app_identity"] != ready["app_identity"]:
                                old = ready
                        if name not in jobs:
                            suspended_probes += 1
                        elif "error" in probe:
                            issues.append(f"AX/app probe failed: {probe['error']}")
                        else:
                            expected = ready if d == target and ready else baseline_probes[name]
                            if probe["app_identity"] != expected["app_identity"]:
                                issues.append("Unexpected Compose PID/start-time change")
                            if old is previous_probe[name] and not clock_progressed(old["clock"], probe["clock"]):
                                issues.append("Compose clock did not advance monotonically")
                            elif old is not previous_probe[name] and probe["clock"] != old["clock"]:
                                if not clock_progressed(old["clock"], probe["clock"]):
                                    issues.append("Compose clock reset after relaunch readiness")
                            previous_probe[name] = probe
                        rows = rings[name].window(wall_lo, wall_hi)
                        frames, cadence, ages = frame_metrics(rows, previous_frame.get(name), wall_lo / 1e9, wall_hi / 1e9)
                        if rows:
                            previous_frame[name] = rows[-1]
                        failure = failures.get(name)
                        if failure:
                            issues.append(f"SIMFB reader failed: {failure}")
                        if frames["frame_faults"].get("invalid_frame") or frames["nonmonotonic_publisher_timestamps"]:
                            issues.append("Invalid SIMFB metadata or publication timestamp")
                        began = restart.get("started_unix_ns")
                        ended = restart.get("finished_unix_ns", math.inf)
                        planned_window = d == target and began is not None and began < wall_hi and ended > wall_lo
                        if d != target and began is not None:
                            peer_restart_pixels[name].update(
                                frame[4] for frame in rows if began <= frame[2] <= ended and frame[4]
                            )
                        if d == target and ready and ended < wall_hi:
                            recovered = [frame for frame in rows if frame[2] > ended and frame[4]]
                            recovery_pixels |= len({frame[4] for frame in recovered}) >= 2
                        if not planned_window:
                            frame_intervals[name].extend(cadence)
                            frame_ages[name].extend(ages)
                            if frames["frame_faults"].get("blank_or_uniform"):
                                issues.append("Blank or uniform SIMFB content")
                            if frames["sampled_pixel_signatures"] < 2 or not cadence or not ages:
                                issues.append("Insufficient changing pixels, publication intervals or renderer frame-age samples")
                            if frames["max_observed_publication_gap_s"] >= INTERVAL:
                                issues.append("SIMFB publication gap reached 15 seconds")
                        else:
                            # Sequence/metadata checks above still apply to the target during relaunch.
                            for frame in rows:
                                if not (began is not None and began <= frame[2] <= ended) and frame[5]:
                                    issues.append("Bad SIMFB content outside the deliberate restart")
                                    break
                        row["devices"][name] = {"probe": probe, "frames": frames,
                                                "planned_restart_window": planned_window, "errors": issues}
                        tick_errors.extend(f"{name}: {issue}" for issue in issues)
                    row["renderer_timings"] = timing.result()
                    samples.append(row)
                    output.write(json.dumps(row, allow_nan=False) + "\n")
                    output.flush()
                    errors.extend(f"+{tick}s {issue}" for issue in tick_errors)
                    lo = hi
                    wall_lo = wall_hi
                if restart_job is None or not restart_job.done():
                    errors.append("Target app did not recover within the timed run")
                last_faults = diagnostics.sample(devices, procs)
                report["end_probe_faults"] = last_faults
                if any(last_faults.values()):
                    errors.append("Kernel, guest crash or renderer evidence during final probes")
            finally:
                stop.set()
    finally:
        stop.set()
        if thread is not None:
            thread.join()
        for ring in rings.values():
            ring.close()
        report["samples_collected"] = len(samples)
        report["planned_restart_probe_skips"] = suspended_probes
        clock_recovered = restart.get("probe")
        if clock_recovered and restart.get("finished_monotonic_s", math.inf) <= zero + args.seconds:
            restart["changing_pixels_after_recovery"] = recovery_pixels
            if not recovery_pixels:
                errors.append("No changing target pixels after restart recovery")
            for d in devices[1:]:
                overlaps = [s["end_s"] for s in samples if successful_overlap(s["devices"][d.name], restart)]
                restart["peer_overlap"].append({"device": d.name, "checkpoint_seconds": overlaps,
                                                "distinct_pixel_signatures": len(peer_restart_pixels[d.name])})
            if not all(p["checkpoint_seconds"] and p["distinct_pixel_signatures"] >= 2
                       for p in restart["peer_overlap"]):
                errors.append("Peer AX/app/renderer continuity was not witnessed during the target restart")
        elif restart_job is not None:
            errors.append(restart.get("error", "Restart had no verified Compose recovery inside the active window"))
        if samples:
            if samples[-1]["devices"][target.name]["probe"].get("status") == "planned_restart":
                errors.append("Final target AX/app probe was skipped during restart")
            write_metrics(report, devices, samples, frame_intervals, frame_ages)


def successful_overlap(device_sample, restart):
    probe = device_sample["probe"]
    return (not device_sample["errors"] and "app_identity" in probe
            and probe["started_monotonic_s"] < restart["finished_monotonic_s"]
            and probe["finished_monotonic_s"] > restart["started_monotonic_s"])


def write_metrics(report, devices, samples, frame_intervals, frame_ages):
    host_fields = ("cpu_busy_pct", "memory_used_kib", "memory_available_kib", "swap_used_kib",
                   "tracked_process_rss_kib_sum")
    report["host_metrics"] = {key: distribution(s["host"][key] for s in samples) for key in host_fields}
    report["host_metrics"]["tracked_process_rss_kib_last_minus_first"] = (
        samples[-1]["host"]["tracked_process_rss_kib_sum"] - samples[0]["host"]["tracked_process_rss_kib_sum"]
    )
    report["host_metrics"]["kernel_fault_lines"] = sum(s["faults"]["kernel"] for s in samples)
    report["host_metrics"]["oom_kills"] = sum(s["host"].get("oom_kills_since_previous_sample", 0) for s in samples)
    report["host_metrics"]["renderer_log_fault_lines"] = sum(s["faults"]["renderer"] for s in samples)
    report["host_metrics"]["guest_crashes"] = sum(s["faults"]["guest_crashes"] for s in samples)
    report["host_metrics"]["mtlvk_mean_vk_submit_call_ms"] = distribution(
        r["mean_vk_submit_call_ms"] for s in samples for r in s["renderer_timings"]
    )
    groups = defaultdict(list)
    for sample in samples:
        for p in sample["processes"]:
            groups[(p["device"], p["name"], p["pid"], p["start_ticks"])].append(p)
    report["process_metrics"] = [
        {"device": ident[0], "name": ident[1], "pid": ident[2], "start_ticks": ident[3],
         "devices_served": sorted({d for p in group for d in p.get("devices_served", [])}),
         "rss_kib": distribution(p["rss_kib"] for p in group),
         "rss_kib_last_minus_first": group[-1]["rss_kib"] - group[0]["rss_kib"],
         "cpu_pct_one_core": distribution(p["cpu_pct_one_core"] for p in group)}
        for ident, group in sorted(groups.items())
    ]
    for device in devices:
        name = device.name
        all_windows = [s["devices"][name] for s in samples]
        probes = [w["probe"] for w in all_windows if w["probe"].get("status") != "planned_restart"]
        windows = [w["frames"] for w in all_windows if not w["planned_restart_window"]]
        failed = sum("error" in p for p in probes)
        report["devices"][name].update(
            probe_attempts=len(probes), probe_failures=failed, probe_failure_rate=failed / len(probes) if probes else None,
            failed_checkpoints=sum(bool(w["errors"]) for w in all_windows),
            total_checkpoints=len(all_windows),
            ax_app_probe_ms=distribution(p["latency_ms"] for p in probes if "error" not in p),
            observed_publication_fps=distribution(w["observed_publication_fps"] for w in windows),
            sampled_pixel_changes_per_second=distribution(w["sampled_pixel_changes_per_second"] for w in windows),
            unobserved_sequences=sum(w["unobserved_sequences"] for w in windows),
            publication_interval_ms=distribution(frame_intervals[name]),
            renderer_frame_age_ms=distribution(frame_ages[name]),
            max_observed_publication_gap_s=max((w["max_observed_publication_gap_s"] for w in windows), default=None),
        )


def render(report, evidence):
    def metric(device, key, *stats):
        entry = device.get(key, {})
        return " / ".join(f"{entry[s]:.2f}" if entry.get(s) is not None else "—" for s in stats)

    report["status"] = "failed" if report["errors"] else "passed"
    (evidence / "summary.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    lines = [
        f"### Concurrent Compose soak · {report['device_count']} devices",
        "",
        f"**{report['status']}** · {report['duration_seconds']}s target · "
        f"LP_NUM_THREADS={report['lp_num_threads'] or 'unset'}",
        "",
        "| Device | SIMFB FPS p50 | Sampled pixel changes/s p50 | Frame interval ms p50 / p95 / p99 / max | "
        "Frame age ms p95 | AX failures / attempts |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, d in report["devices"].items():
        lines.append(f"| {name} | {metric(d, 'observed_publication_fps', 'p50')} | "
                     f"{metric(d, 'sampled_pixel_changes_per_second', 'p50')} | "
                     f"{metric(d, 'publication_interval_ms', 'p50', 'p95', 'p99', 'max')} | "
                     f"{metric(d, 'renderer_frame_age_ms', 'p95')} | "
                     f"{d.get('probe_failures', '—')} / {d.get('probe_attempts', '—')} |")
    host = report.get("host_metrics", {})
    lines.extend(["", f"Host CPU p95 **{metric(host, 'cpu_busy_pct', 'p95')}%**. "
                  f"Tracked RSS sum peak **{metric(host, 'tracked_process_rss_kib_sum', 'max')} KiB**. "
                  f"Observed kernel fault lines **{host.get('kernel_fault_lines', '—')}**. "
                  f"OOM kills **{host.get('oom_kills', '—')}**.",
                  "", "SIMFB FPS measures observed compositor publications. Sampled pixel changes count "
                  "changes in the inspected viewport pixels. Frame age is the SIMFB publisher-reported age.",
                  ""])
    lines.extend(f"- {error.replace(chr(10), ' ')}" for error in report["errors"][:30])
    if len(report["errors"]) > 30:
        lines.append(f"- {len(report['errors']) - 30} additional errors in summary.json.")
    markdown = "\n".join(lines) + "\n"
    (evidence / "summary.md").write_text(markdown)
    if step_summary := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(step_summary, "a") as handle:
            handle.write(markdown)


def cleanup(devices, errors):
    for d in reversed(devices):
        try:
            command("x86sim", "stop", d.name, timeout=60, log=d.evidence / "stop.log")
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            errors.append(f"{d.name} stop: {exc}")
    for d in reversed(devices):
        try:
            command("x86sim", "device", "delete", d.name, "--stop", "--json", timeout=90,
                    log=d.evidence / "delete.log")
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            if d.path is None or d.path.exists() or d.ring.exists():
                errors.append(f"{d.name} delete: {exc}")
        if (d.path and d.path.exists()) or d.ring.exists():
            errors.append(f"{d.name} state or ring survived cleanup")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--fixture", required=True, type=Path)
    parser.add_argument("--devices", required=True, choices=(3, 6), type=int)
    parser.add_argument("--seconds", default=600, type=int)
    args = parser.parse_args()
    if not 30 <= args.seconds <= 1800:
        parser.error("--seconds must be between 30 and 1800")
    if (os.getenv("GITHUB_ACTIONS"), os.getenv("RUNNER_OS"), os.getenv("RUNNER_ARCH"),
            os.getenv("RUNNER_ENVIRONMENT")) != ("true", "Linux", "X64", "github-hosted"):
        parser.error("Use a standard GitHub-hosted Ubuntu Actions runner")
    os.environ.update(X86SIM_MAX_DEVICES=str(args.devices), X86SIM_TOTAL_MEM_MAX="13G",
                      X86SIM_MIN_FREE_MEM="5G", X86SIM_MAX_LOAD="4x")
    args.evidence.mkdir(parents=True, exist_ok=True)
    devices = [Device(f"dev-{i}", args.evidence) for i in range(1, args.devices + 1)]
    report = {"schema_version": 2, "device_count": args.devices, "duration_seconds": args.seconds,
              "interval_seconds": INTERVAL, "runtime_build": RUNTIME_BUILD, "lp_num_threads": os.getenv("LP_NUM_THREADS"),
              "devices": {d.name: {} for d in devices}, "errors": []}
    attempted = []
    stop = threading.Event()
    with (args.evidence / "samples.jsonl").open("w") as output:
        try:
            report["x86sim"] = json.loads((args.evidence / "x86sim-build.json").read_text())
            command("sha256sum", "--check", "app.sha256", cwd=args.fixture,
                    log=args.evidence / "fixture-check.log")
            command("tar", "-xf", "ComposeQualification.tar", cwd=args.fixture, timeout=60)
            for name in ("app.sha256", "graphics-build-provenance.txt"):
                shutil.copyfile(args.fixture / name, args.evidence / name)
            fixture = args.fixture.resolve() / "Qualification.app"
            if not os.access(fixture / "Qualification", os.X_OK):
                raise ValueError("Compose fixture executable is missing")
            diagnostics = Diagnostics()
            # Keep startup diagnostics distinct from fault messages that predate the benchmark.
            report["kernel_faults_before_boot"] = diagnostics.sample([], [])["kernel"]
            report["oom_kill_count_before_boot"] = int(dict(
                line.split() for line in read(PROC / "vmstat").splitlines()
            )["oom_kill"])
            for d in devices:
                if d.ring.exists():
                    raise ValueError(f"Unexpected pre-existing ring for {d.name}")
                attempted.append(d)
                d.prepare(fixture)
                report["devices"][d.name]["container_path_sha256"] = hashlib.sha256(os.fsencode(d.container)).hexdigest()
            if len({d.container for d in devices}) != len(devices):
                raise ValueError("App data containers are not distinct")
            running = json.loads(command("x86sim", "limits", "--json", log=args.evidence / "limits-before.json"))
            if sorted(running["usage"]["running"]) != sorted(d.name for d in devices):
                raise ValueError("x86Sim admission did not leave the expected devices running")
            with ThreadPoolExecutor(max_workers=len(devices)) as pool:
                list(pool.map(lambda d: d.launch(args.seconds, "launch"), devices))
            active_run(args, devices, report, diagnostics, output, stop)
        except (Exception, KeyboardInterrupt) as exc:
            report["errors"].append(f"{type(exc).__name__}: {exc}")
        finally:
            stop.set()
            cleanup(attempted, report["errors"])
            render(report, args.evidence)
    return bool(report["errors"])


def interrupted(_signum, _frame):
    raise KeyboardInterrupt("Actions interrupted the benchmark")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, interrupted)
    raise SystemExit(main())
