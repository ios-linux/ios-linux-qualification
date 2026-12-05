#!/usr/bin/env bash
set -euo pipefail
umask 077

if [[ $# -ne 3 || ! $1 =~ ^[[:alnum:]][[:alnum:]_-]*$ || $2 != dev.veyra.app ]]; then
  echo 'Usage: veyra-native-state.sh DEVICE dev.veyra.app OUTPUT_JSON' >&2
  exit 2
fi
if [[ ${GITHUB_ACTIONS:-} != true || ${RUNNER_OS:-} != Linux ]]; then
  echo 'Run this diagnostic only on the Ubuntu GitHub Actions runner.' >&2
  exit 2
fi

exec python3 - "$@" <<'PY'
from contextlib import closing
import json
import os
from pathlib import Path
import signal
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time


device, bundle, output_name = sys.argv[1:]
output = Path(output_name).absolute()
sim = ["x86sim", "--phone", device]
lifecycle_states = {"foreground", "background", "suspended", "running"}
max_snapshot_bytes = 64 * 1024 * 1024


def query(*args):
    try:
        result = subprocess.run([*sim, *args], stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=5, check=True)
        return result.stdout.decode()
    except (subprocess.SubprocessError, OSError, UnicodeError):
        return None


def app_state(identity):
    raw = query("app-state", identity, "--json")
    if raw is None:
        return {"status": "command-unavailable"}
    try:
        envelope = json.loads(raw)
        app, = envelope["apps"]
        installed, running = app["installed"], app["running"]
        processes = app.get("processes", [])
        pids = [proc["pid"] for proc in processes]
        if (envelope["schema"] != 1 or envelope["phone"] != device
                or app["bundle_id"] != identity or type(installed) is not bool
                or type(running) is not bool or running != bool(pids)
                or any(type(pid) is not int or pid <= 0 for pid in pids)):
            raise ValueError
        return {"status": "observed", "installed": installed, "running": running,
                "processes": [
                    {"pid": proc["pid"], "state": proc["state"] if proc["state"] in lifecycle_states
                     else None}
                    for proc in processes
                ]}
    except (ValueError, KeyError, TypeError):
        return {"status": "invalid-app-state"}


def fingerprint(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise ValueError
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def room():
    raw = query("get_app_container", bundle, "data")
    if not raw or not Path(raw.strip()).is_absolute():
        return {"status": "data-container-unavailable"}
    try:
        root = Path(raw.strip()).resolve(strict=True)
        database = (root / "Library/Application Support/Veyra/veyra.db").parent.resolve() / "veyra.db"
        if not database.is_relative_to(root):
            return {"status": "unexpected-database-path"}
        wal = database.with_name("veyra.db-wal")
        journal = database.with_name("veyra.db-journal")
        # SQLite may open/write coordination sidecars even for a read-only database.
        # Let it touch only private copies and reject snapshots that changed during copying.
        files = (database, wal)
        before = [fingerprint(path) for path in files]
        if before[0] is None:
            return {"status": "database-not-created"}
        if fingerprint(journal) is not None:
            return {"status": "rollback-journal-present"}
        if sum(info[2] for info in before if info is not None) > max_snapshot_bytes:
            return {"status": "snapshot-size-limit"}
        with tempfile.TemporaryDirectory(prefix=".veyra-room.", dir=output.parent) as work:
            for path, info in zip(files, before):
                if info is None:
                    continue
                with path.open("rb") as source, (Path(work) / path.name).open("xb") as target:
                    # Bound the copy to the sampled size even if the WAL keeps growing.
                    remaining = info[2]
                    while remaining:
                        block = source.read(min(remaining, 1024 * 1024))
                        if not block:
                            return {"status": "snapshot-changed"}
                        target.write(block)
                        remaining -= len(block)
            if before != [fingerprint(path) for path in files] or fingerprint(journal) is not None:
                return {"status": "snapshot-changed"}
            copy = Path(work) / database.name
            with closing(sqlite3.connect(copy.as_uri() + "?mode=ro", uri=True, timeout=0.5)) as db:
                db.execute("PRAGMA query_only=ON")
                db.execute("PRAGMA trusted_schema=OFF")
                db.execute("BEGIN")
                tables = {row[0] for row in db.execute("PRAGMA table_list") if row[2] == "table"}
                counts = {}
                for table in ("playlists", "playlist_items", "tracks", "room_master_table"):
                    if table in tables:
                        counts[table] = db.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
                return {"status": "observed",
                        "user_version": db.execute("PRAGMA user_version").fetchone()[0],
                        "schema_version": db.execute("PRAGMA schema_version").fetchone()[0],
                        "database_bytes": before[0][2],
                        "wal_bytes": before[1][2] if before[1] else 0,
                        "row_counts": counts}
    except (OSError, ValueError, sqlite3.Error):
        return {"status": "database-probe-unavailable"}


def audio():
    data = os.environ.get("X86SIM_DATA")
    if not data:
        return {"status": "simulator-data-root-unavailable"}
    runtime = Path(data) / "var" / f"run-a64-{device}"
    return {"status": "socket-metadata-only",
            "service_socket_present": (runtime / "simaudio.sock").is_socket(),
            "device_output_tap_present": (runtime / "simaudio-tap.sock").is_socket()}


def publish(state):
    fd, name = tempfile.mkstemp(prefix=f".{output.name}.", dir=output.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(state, stream, allow_nan=False)
            stream.write("\n")
        os.replace(name, output)  # Same-directory atomic rename, equivalent to mv.
    finally:
        Path(name).unlink(missing_ok=True)


def stop(_signal, _frame):
    raise SystemExit(0)


signal.signal(signal.SIGTERM, stop)
while True:
    storage = room()
    audio_state = audio()
    media_daemon = app_state("com.apple.mediaremoted")
    process = app_state(bundle)
    processes = process.get("processes", [])
    primary = processes[0] if len(processes) == 1 else {}
    publish({"schema": 1, "sample_seq": time.monotonic_ns(),
             "pid": primary.get("pid"), "lifecycle": primary.get("state"),
             "process": process, "room": storage, "audio": audio_state,
             "now_playing": {"status": "metadata-unavailable", "daemon": media_daemon},
             "playback_telemetry": {"status": "unavailable",
                                    "reason": "No app-scoped player, decoder, or Now Playing telemetry in the pinned x86Sim diagnostic interface"}})
    time.sleep(1)
PY
