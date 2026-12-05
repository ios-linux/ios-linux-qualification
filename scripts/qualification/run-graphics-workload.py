"""Run matching synthetic graphics sessions on hosted Apple and x86Sim guests."""

import argparse
import csv
import ctypes
import json
import mmap
import os
from pathlib import Path
import re
import shutil
import signal
import statistics
import struct
import subprocess
import threading
import time

BUNDLE = "org.ioslinuxqualification.compose"
MODES = ("compose", "swiftui", "uikit")


def call(command, **kwargs):
    return subprocess.check_output(command, text=True, timeout=kwargs.pop("timeout", 60), **kwargs).strip()


def stamp(log, event, **fields):
    log.write(json.dumps({"event": event, "host_monotonic_ns": time.monotonic_ns(), **fields}) + "\n")
    log.flush()


def sample_ring(path, dest, stop):
    """Observe the pinned SIMFB v3 header in both recording conditions."""
    with path.open("r+b") as f, mmap.mmap(f.fileno(), 4096) as header, dest.open("w") as out:
        slots = struct.unpack_from("<I", header, 8)[0]
        w = csv.writer(out)
        w.writerow(["host_monotonic_ns", "sequence", "publish_realtime_ns", "age_us",
                    "submits", "superseded", "watchdog_copies", "copied"])
        previous = -1
        next_stamp = 0
        while not stop.is_set():
            now = time.monotonic_ns()
            if now >= next_stamp:
                struct.pack_into("<Q", header, 48, time.time_ns() + 3_000_000_000)
                next_stamp = now + 1_000_000_000
            seq, slot = struct.unpack_from("<QI", header, 32)
            if seq and seq != previous and slot < slots:
                slot_seq, published, _, _, _, age = struct.unpack_from("<QQIIII", header, 64 + 32 * slot)
                counters = struct.unpack_from("<4Q", header, 192)
                if slot_seq == seq and struct.unpack_from("<Q", header, 32)[0] == seq:
                    w.writerow([now, seq, published, age, *counters])
                    previous = seq
            stop.wait(.003)


def host_cpu_clock():
    if sys.platform == "linux":
        def linux_ticks():
            with open("/proc/stat") as f:
                # user, nice, system, idle, iowait, irq, softirq, steal.
                # Guest counters are already included in user and nice.
                ticks = [int(v) for v in f.readline().split()[1:9]]
            return sum(ticks), ticks[3] + ticks[4]
        return linux_ticks

    library = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
    library.mach_host_self.restype = ctypes.c_uint
    library.host_statistics.argtypes = [
        ctypes.c_uint, ctypes.c_int, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_uint)]
    library.host_statistics.restype = ctypes.c_int
    host = library.mach_host_self()

    def apple_ticks():
        # HOST_CPU_LOAD_INFO returns user, system, idle and nice.
        ticks = (ctypes.c_uint * 4)()
        size = ctypes.c_uint(len(ticks))
        status = library.host_statistics(host, 3, ctypes.cast(ticks, ctypes.POINTER(ctypes.c_int)), ctypes.byref(size))
        if status != 0 or size.value != 4:
            raise OSError(f"host_statistics HOST_CPU_LOAD_INFO: {status}, size {size.value}")
        return sum(ticks), ticks[2]
    return apple_ticks


def sample_resources(dest, stop):
    with dest.open("w") as out:
        w = csv.writer(out)
        w.writerow(["host_monotonic_ns", "load_1m", "cpu_pct_reported_sum", "rss_kib_sum", "matching_processes", "host_cpu_busy_pct"])
        cpu = host_cpu_clock()
        previous = cpu()
        while not stop.is_set():
            entries = call(["ps", "-A", "-o", "pcpu=,rss=,comm="], timeout=10)
            processes = []
            for line in entries.splitlines():
                fields = line.split(None, 2)
                if len(fields) == 3 and re.search(r"Qualification|backboardd|mtlvk|ffmpeg|simctl|darling|Simulator", fields[2]):
                    try:
                        processes.append((float(fields[0]), int(fields[1])))
                    except ValueError:
                        continue
            current = cpu()
            total = current[0] - previous[0]
            idle = current[1] - previous[1]
            host_busy = 100 * (1 - idle / total) if total > 0 and 0 <= idle <= total else ""
            previous = current
            w.writerow([time.monotonic_ns(), os.getloadavg()[0], sum(p[0] for p in processes),
                        sum(p[1] for p in processes), len(processes), host_busy])
            out.flush()
            stop.wait(2)


def summary(timestamps, callback_reference=False):
    intervals = [(b - a) * 1000 for a, b in zip(timestamps, timestamps[1:]) if b > a]
    if len(intervals) < 2:
        raise ValueError("Too few timing intervals")
    ordered = sorted(intervals)
    def percentile(q):
        return ordered[max(0, int(q * len(ordered) + .999999) - 1)]
    windows = {}
    for t in timestamps:
        second = int(t - timestamps[0])
        windows[second] = windows.get(second, 0) + 1
    # Omit the last partial window, but retain empty complete seconds.
    rates = [windows.get(second, 0) for second in range(max(windows))]
    if not rates:
        raise ValueError("Timing series spans less than one complete second")
    result = dict(samples=len(timestamps), average_events_per_second=1000 / statistics.mean(intervals),
                median_one_second_rate=statistics.median(rates), min_one_second_rate=min(rates),
                max_one_second_rate=max(rates), p50_ms=percentile(.5), p95_ms=percentile(.95),
                p99_ms=percentile(.99), interval_over_25_ms_pct=100 * sum(ms > 25 for ms in intervals) / len(intervals))
    if callback_reference:
        periods = sum(max(1, round(ms * 60 / 1000)) for ms in intervals)
        result["estimated_missed_60hz_callback_opportunities_pct"] = 100 * (periods - len(intervals)) / periods
    return result


def read_series(path, key, scale=1):
    with path.open() as f:
        return [float(r[key]) / scale for r in csv.DictReader(f) if r.get(key)]


def assess_video(trial):
    video = trial / "usage.mp4"
    result = json.loads(call(["ffprobe", "-v", "error", "-select_streams", "v:0",
                              "-show_entries", "stream=codec_name,width,height,avg_frame_rate,duration,nb_frames",
                              "-of", "json", str(video)]))
    stream, = result["streams"]
    (trial / "video-stream.json").write_text(json.dumps(stream, indent=2) + "\n")
    if float(stream["duration"]) < 150:
        raise RuntimeError(f"Video did not span the full workload: {stream}")
    pts = call(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                "frame=best_effort_timestamp_time", "-of", "csv=p=0", str(video)])
    timestamps = [row.split(",")[0] for row in pts.splitlines() if re.match(r"^\d", row)]
    (trial / "video-pts.csv").write_text("video_pts_s\n" + "\n".join(timestamps) + "\n")
    digests = call(["ffmpeg", "-v", "error", "-i", str(video), "-vf", "fps=1,scale=96:-2",
                    "-f", "framemd5", "-"], timeout=90)
    unique = {line.rsplit(",", 1)[-1].strip() for line in digests.splitlines() if line and not line.startswith("#")}
    (trial / "video-sampled-digests.txt").write_text(digests + "\n")
    if len(unique) < 20:
        raise RuntimeError("Recording shows fewer than twenty distinct one-Hz sampled images")
    return {"encoded_stream": stream, "distinct_one_hz_samples": len(unique), "video_pts": summary(list(map(float, timestamps)))}


def trial(args, mode, recorded, encode_rate=60):
    name = "baseline" if not recorded else "video" if encode_rate == 60 else "video-30"
    folder = args.evidence / f"{mode}-{name}"
    folder.mkdir(exist_ok=True)
    linux = args.host == "ubuntu"
    sim = ["x86sim", "--phone", args.device] if linux else ["xcrun", "simctl"]
    file_command = sim + (["get_app_container", BUNDLE, "data"] if linux else
                          ["get_app_container", args.device, BUNDLE, "data"])
    data = Path(call(file_command)) / "Documents"
    data.mkdir(exist_ok=True)
    for old in data.glob("graphics-*.csv"):
        old.unlink()
    stop = threading.Event()
    threads = [threading.Thread(target=sample_resources, args=(folder / "host-samples.csv", stop), daemon=True)]
    if linux:
        threads.append(threading.Thread(target=sample_ring, args=(args.ring, folder / "compositor-ring.csv", stop), daemon=True))
    for t in threads:
        t.start()

    recorder = None
    record_log = None
    missing = []
    try:
        with (folder / "events.jsonl").open("w") as events:
            if recorded:
                video = str(folder / "usage.mp4")
                record_cmd = (["x86sim", "ctl", "simctl", "io", "recordVideo", "--codec", "h264",
                               "--secs", "205", "--fps", str(encode_rate), video] if linux else
                              sim + ["io", args.device, "recordVideo", "--codec=h264", video])
                env = dict(os.environ)
                if linux:
                    env["SIMFB_RING_LINUX"] = str(args.ring)
                    if os.environ.get("QUALIFICATION_RECORDER_PATH"):
                        env["PATH"] = os.environ["QUALIFICATION_RECORDER_PATH"]
                record_log = (folder / "recorder.log").open("w")
                recorder = subprocess.Popen(record_cmd, env=env, stdout=record_log,
                                            stderr=subprocess.STDOUT, start_new_session=True)
                stamp(events, "recorder-started")
                time.sleep(3)
                if recorder.poll() is not None:
                    raise RuntimeError("Recorder exited before the workload")
            child_env = dict(os.environ, SIMCTL_CHILD_QUALIFICATION_GRAPHICS_MODE=mode)
            cmd = sim + (["launch", "--terminate-running-process", "--env", f"QUALIFICATION_GRAPHICS_MODE={mode}", BUNDLE] if linux
                         else ["launch", "--terminate-running-process", args.device, BUNDLE])
            stamp(events, "launch-request")
            (folder / "launch.log").write_text(call(cmd, timeout=40, env=child_env) + "\n")
            stamp(events, "launch-returned")
            required = {"graphics-display-link.csv"}
            if mode == "compose":
                required.update(("graphics-compose-clock.csv", "graphics-compose-animations.csv"))
            deadline = time.monotonic() + 185
            while time.monotonic() < deadline and not all((data / name).is_file() for name in required):
                if recorder and recorder.poll() is not None:
                    raise RuntimeError("Recorder exited before the app exported its timings")
                time.sleep(.5)
            for name in sorted(required):
                if (data / name).is_file():
                    shutil.copyfile(data / name, folder / name)
                else:
                    missing.append(name)
            stamp(events, "app-timings-collected")
    finally:
        stop.set()
        for t in threads:
            t.join(12)
        if recorder and recorder.poll() is None:
            try:
                os.killpg(recorder.pid, signal.SIGINT)
                recorder.wait(timeout=18)
            except subprocess.TimeoutExpired:
                os.killpg(recorder.pid, signal.SIGTERM)
                recorder.wait(timeout=8)
        if record_log:
            record_log.close()

    measurements = {"mode": mode, "recorded": recorded, "host": args.host, "missing_app_exports": missing}
    if "graphics-display-link.csv" not in missing:
        measurements["display_link_callback_cadence"] = summary(
            read_series(folder / "graphics-display-link.csv", "callback_uptime_s"), callback_reference=True)
    for key in ("cpu_pct_reported_sum", "rss_kib_sum", "load_1m", "host_cpu_busy_pct"):
        resources = read_series(folder / "host-samples.csv", key)
        if resources:
            measurements.setdefault("host_process_samples", {})[key] = {
                "count": len(resources), "median": statistics.median(resources), "max": max(resources)}
    with (folder / "events.jsonl").open() as events:
        wall = {r["event"]: r["host_monotonic_ns"] for r in map(json.loads, events)}
    measurements["host_launch_request_to_metric_export_seconds"] = (
        wall["app-timings-collected"] - wall["launch-request"]) / 1e9
    if mode == "compose" and "graphics-compose-clock.csv" not in missing:
        measurements["compose_frame_clock"] = summary(read_series(folder / "graphics-compose-clock.csv", "frame_clock_ns", 1e9))
    if linux:
        with (folder / "compositor-ring.csv").open() as f:
            ring = list(csv.DictReader(f))
        measurements["compositor_ring_observed_count"] = len(ring)
        try:
            measurements["compositor_ring_publications"] = summary([int(row["publish_realtime_ns"]) / 1e9 for row in ring])
        except ValueError as error:
            measurements["compositor_timing_error"] = str(error)
        if ring:
            measurements["ring_sequences_missed_by_observer"] = sum(
                max(0, int(b["sequence"]) - int(a["sequence"]) - 1) for a, b in zip(ring, ring[1:]))
            measurements["compositor_count_deltas"] = {
                key: int(ring[-1][key]) - int(ring[0][key]) for key in ("submits", "superseded", "watchdog_copies", "copied")}
    destination = folder / "summary.json"
    if recorded:
        try:
            measurements["video"] = assess_video(folder)
        except (OSError, subprocess.SubprocessError, ValueError, RuntimeError) as error:
            measurements["video_error"] = str(error)
            destination.write_text(json.dumps(measurements, indent=2) + "\n")
            raise
    destination.write_text(json.dumps(measurements, indent=2) + "\n")
    if missing:
        raise RuntimeError(f"The app did not export: {', '.join(missing)}")
    print(f"{mode} {name}: {measurements['display_link_callback_cadence']['samples']} display-link callbacks", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("host", choices=["ubuntu", "macos"])
    parser.add_argument("device")
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--ring", type=Path)
    parser.add_argument("--modes", nargs="+", choices=MODES, default=MODES)
    args = parser.parse_args()
    args.evidence.mkdir(parents=True, exist_ok=True)
    if args.host == "ubuntu":
        with args.ring.open("rb") as f:
            magic, version, slots = struct.unpack("<4sII", f.read(12))
        (args.evidence / "compositor-protocol.json").write_text(json.dumps({
            "magic": magic.decode("ascii", errors="replace"), "version": version, "slots": slots
        }, indent=2) + "\n")
        if magic != b"SFBR" or version != 3 or not 1 <= slots <= 4:
            raise RuntimeError(f"Unsupported SIMFB header {magic!r}, version {version}, {slots} slots")
    errors = []
    retries = []
    for mode in args.modes:
        for recorded in (True, False):
            try:
                trial(args, mode, recorded)
            except (OSError, subprocess.SubprocessError, ValueError, RuntimeError) as error:
                print(f"{mode} recorded={recorded}: {error}", flush=True)
                if args.host == "ubuntu" and recorded:
                    retries.append(f"{mode} 60 fps setting failed: {error}")
                    try:
                        trial(args, mode, True, encode_rate=30)
                        continue
                    except (OSError, subprocess.SubprocessError, ValueError, RuntimeError) as retry_error:
                        print(f"{mode} 30 fps fallback: {retry_error}", flush=True)
                        errors.append(f"{mode} 30 fps fallback: {retry_error}")
                errors.append(f"{mode} recorded={recorded}: {error}")
    (args.evidence / "recording-retries.json").write_text(json.dumps(retries, indent=2) + "\n")
    (args.evidence / "errors.json").write_text(json.dumps(errors, indent=2) + "\n")
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
