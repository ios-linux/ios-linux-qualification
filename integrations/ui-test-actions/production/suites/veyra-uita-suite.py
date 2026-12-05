#!/usr/bin/env python3
"""Production acceptance draft. Run on Ubuntu GitHub Actions with a private ui-test-actions session."""

import argparse
from contextlib import closing
from hashlib import file_digest
from io import BytesIO
import json
import os
from pathlib import Path
import plistlib
import re
import sqlite3
import subprocess
import time
from traceback import walk_tb
from urllib.request import ProxyHandler, Request, build_opener

from PIL import Image, ImageChops, ImageStat
from ui_sdk import LiveUI
from qualification_uita import Blocked, data_container, dump, gate_summary, reply_result
from veyra_observations import SnapshotUnavailable, file_stamp, room_path, room_snapshot

APP = "dev.veyra.app"
COMMIT = "6d0e26f47befb14a035cfa8bd6e6020369c63808"
TITLE = "QA Offline Playlist"
EDIT = " Renamed"
SOURCE_EXCLUSIONS = ("video-visible-frame-progression",)
ORIGIN_CONNECTION = build_opener(ProxyHandler({}))
RESOURCE_ROOT = "compose-resources/composeResources/dev.veyra.generated.resources"
RESOURCE_FILES = tuple(
    f"font/ibm_plex_sans_arabic_{weight}.ttf" for weight in ("regular", "medium", "semibold")
) + ("files/licenses/font_manifest.json", "files/legal/index.json")


class MissingMediaRoute(Blocked):
    pass


class NoIosVideoSurface(Blocked):
    pass


class MissingPlaybackTelemetry(Blocked):
    pass


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def until(probe, seconds=45, description="condition"):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        result = probe()
        if result:
            return result
        time.sleep(0.35)
    raise AssertionError(f"Timed out waiting for {description}")


def read_json(path):
    return json.loads(path.read_text())


def digest(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def app_receipt(args):
    receipt = read_json(args.receipt)
    expected = {"commit": COMMIT, "bundle_id": APP,
                "product": "Veyra.app", "architecture": "arm64", "platform": "iOS Simulator"}
    require(all(receipt.get(k) == v for k, v in expected.items()), "Veyra provenance mismatch")
    ubuntu = args.build_source != "macos-reference"
    if ubuntu:
        require(receipt.get("host") == "original-swift"
                and receipt.get("source_plist") == "iosApp/iosApp/Info.plist",
                "Ubuntu lane requires the original Swift host")
    plist = plistlib.loads((args.app / "Info.plist").read_bytes())
    require(plist["CFBundleIdentifier"] == APP and plist["CFBundleExecutable"] == "Veyra",
            "Incorrect product or generated launcher")
    require("audio" in plist.get("UIBackgroundModes", []), "Missing original audio background mode")
    if ubuntu:
        require(digest(args.app / "Veyra") == receipt["executable_sha256"], "Executable digest mismatch")
        require(digest(args.app / "Info.plist") == receipt["plist_sha256"], "Plist digest mismatch")
        require(receipt["framework_bundle_id"] == "dev.veyra.app.shared",
                "Incorrect Kotlin framework identity in receipt")
    for name in RESOURCE_FILES:
        resource = args.app / RESOURCE_ROOT / name
        require(resource.is_file() and (not ubuntu or digest(resource) == receipt["resources"][name]),
                f"Missing or changed Compose resource {name}")
    return receipt


class Journey:
    def __init__(self, args, ui):
        self.args = args
        self.output = args.output
        self.output.mkdir(parents=True, exist_ok=True)
        self.ui = ui
        self.commands = self.ui.capabilities()["commands"]
        self.recipe = read_json(args.media_recipe) if args.media_recipe else {}
        self.db_path = None
        self.results = {}
        self.ready = False
        self.playlist_ready = False
        self.journal_ready = False

    def command(self, name, params=None):
        if name not in self.commands:
            raise Blocked(f"ui-test-actions backend lacks {name}")
        return reply_result(self.ui.action(name, params or {}, timeout=80), name)

    def tree(self):
        return self.ui.inspect(scope="active", include_hidden=False, force_refresh=True,
                               limit=500, ref_all=True)["result"]

    def nodes(self, *, owner=APP, label=None, identifier=None, role=None, prefix=None, exclude_identifier=None):
        tree = self.tree()
        require(not tree.get("truncated"), "AX snapshot is truncated")
        nodes = [node for node in tree["nodes"]
                 if node.get("owner_app") == owner and node.get("visible", True)
                 and (label is None or node.get("label") == label)
                 and (identifier is None or node.get("accessibility_id") == identifier)
                 and (exclude_identifier is None or node.get("accessibility_id") != exclude_identifier)
                 and (role is None or node.get("role") == role)
                 and (prefix is None or (node.get("label") or "").startswith(prefix))]
        return tree, nodes

    def unique(self, **selector):
        tree, nodes = self.nodes(**selector)
        if len(nodes) == 1:
            return tree, nodes[0]
        return None

    def tap(self, **selector):
        tree, node = until(lambda: self.unique(**selector), description=str(selector))
        require(node.get("enabled", True), f"Disabled AX target {selector}")
        reply_result(self.ui.click(id=node["id"], snapshot_id=tree["snapshot_id"],
                                   settle="off"), "element.click")

    def seen(self, **selector):
        until(lambda: self.nodes(**selector)[1], seconds=80, description=str(selector))

    def absent(self, **selector):
        until(lambda: not self.nodes(**selector)[1], description=f"absence of {selector}")

    def screen(self, name):
        data = self.ui.screenshot()
        (self.output / f"{name}.png").write_bytes(data)
        return Image.open(BytesIO(data)).convert("RGB")

    def status(self):
        return self.command("app.status", {"id": APP})

    def launch(self):
        self.command("app.launch", {"id": APP})
        self.home()
        require(self.status()["running"], "App lacks a running process")

    def home(self):
        self.seen(label="Home", role="button")
        if not self.nodes(identifier="home-search")[1]:
            self.tap(label="Home", role="button")
        self.seen(identifier="home-search")

    def stop(self):
        previous = self.status()
        if previous["running"]:
            self.command("app.terminate", {"id": APP})
        until(lambda: not self.status()["running"], description="process termination")
        return set(previous["process_ids"])

    def assert_new_process(self, previous):
        current = set(self.status()["process_ids"])
        require(current and not previous.intersection(current), "Expected a fresh Veyra process")

    def restart(self):
        previous = self.stop()
        self.launch()
        self.assert_new_process(previous)

    def move(self, *, foreground, pids):
        verb = "foreground" if foreground else "background"
        params = {"id": APP, "wait_ready": True} if foreground else {"id": APP}
        result = self.command("app." + verb, params)
        require(result["verified"] and set(result["process_ids"]) == pids
                and result["foreground"] is foreground
                and result["ready" if foreground else "backgrounded"],
                f"App lifecycle was not verified for {verb}")

    def playlist_lifecycle(self):
        if not self.ready:
            raise Blocked("Install/launch did not pass")
        self.restart()
        self.tap(identifier="home-new-playlist")
        self.submit_playlist_name(TITLE + " Lifecycle", "Create")
        self.seen(label=TITLE + " Lifecycle", role="heading")
        pids = set(self.status()["process_ids"])
        self.move(foreground=False, pids=pids)
        away = self.tree()
        require(away.get("foreground_app") == "com.apple.springboard" and not away.get("truncated")
                and not any(node.get("owner_app") == APP for node in away["nodes"]),
                "Expected SpringBoard without active Veyra nodes")
        self.move(foreground=True, pids=pids)
        self.seen(label=TITLE + " Lifecycle", role="heading")
        self.seen(label="This playlist is empty")

    def install(self):
        app_receipt(self.args)
        driver = self.ui.device_info()["result"]["driver"]["name"]
        require(driver == "ios_x86sim", "Acceptance requires the x86Sim UITA session")
        require(not self.status()["installed"], "Expected a fresh app slot")
        self.command("app.install", {"id": APP})
        route = "ui-test-actions app.install"
        require(self.status()["installed"] and not self.status()["running"], "Expected installed, stopped app")
        self.launch()
        self.screen("original-host-home")
        try:
            self.db_path = room_path(data_container(self.args.device, APP))
        except (Blocked, OSError, RuntimeError, SnapshotUnavailable):
            pass  # UI and policy checks can still run on this app.
        self.ready = True
        return {"evidence": {"install_route": route}}

    def room_read(self, sql, params=()):
        if self.db_path is None:
            raise Blocked("The verified disposable Veyra data container is required for Room evidence")
        def probe():
            try:
                with room_snapshot(self.db_path, self.output) as (conn, _, _):
                    return (conn.execute(sql, params).fetchall(),)
            except SnapshotUnavailable as error:
                if str(error) not in ("snapshot-changed", "database-not-created", "rollback-journal-present"):
                    raise
        return until(probe, seconds=15, description="stable Room snapshot")[0]

    def row(self, name):
        return self.room_read("SELECT id FROM playlists WHERE name = ?", (name,))

    def empty_playlist(self, identifier):
        return self.room_read(
            """SELECT (SELECT count(*) FROM playlist_entries WHERE playlistId = ?),
                      (SELECT count(*) FROM playlist_members WHERE playlistId = ?)""",
            (identifier, identifier)) == [(0, 0)]

    def submit_playlist_name(self, desired, action):
        selector = {"label": "Playlist name", "role": "textfield"}
        until(lambda: self.unique(**selector), description="native playlist name field")
        self.command("text.replace", {"text": desired, "selector": selector | {"owner_app": APP},
                                      "method": "native", "verify_text": True})
        until(lambda: (hit := self.unique(**selector)) and hit[1].get("value") == desired,
              description=f"exact native playlist field value for {action}")
        self.tap(label=action)

    def by_name(self, title):
        self.tap(label="Library", role="button")
        self.tap(prefix=f"{title},", role="button")
        self.seen(label=title, role="heading")

    def playlist(self):
        if not self.ready:
            raise Blocked("Install/launch did not pass")
        version = self.room_read("PRAGMA user_version")
        require(version == [(3,)], "Expected Room schema v3")
        require(not self.row(TITLE) and not self.row(TITLE + EDIT), "Expected unused playlist names")
        self.tap(identifier="home-new-playlist")
        self.submit_playlist_name(TITLE, "Create")
        self.seen(label=TITLE, role="heading")
        self.seen(label="This playlist is empty")
        [(identifier,)] = until(lambda: self.row(TITLE), description="committed playlist row")
        require(self.empty_playlist(identifier), "New empty playlist has persisted members")
        self.tap(label="Playlist options")
        self.tap(label="Rename playlist")
        self.submit_playlist_name(TITLE + EDIT, "Rename")
        self.seen(label=TITLE + EDIT, role="heading")
        until(lambda: self.row(TITLE + EDIT) == [(identifier,)] and not self.row(TITLE),
              description="in-place persisted rename")
        self.restart()
        self.by_name(TITLE + EDIT)
        require(self.row(TITLE + EDIT) == [(identifier,)] and self.empty_playlist(identifier),
                "Cold read changed playlist identity or membership")
        self.tap(label="Playlist options")
        self.tap(label="Delete playlist")
        self.tap(label="Delete")
        until(lambda: not self.row(TITLE + EDIT), description="committed playlist deletion")
        self.restart()
        self.tap(label="Library", role="button")
        self.absent(prefix=f"{TITLE + EDIT},", role="button")
        require(not self.row(TITLE + EDIT), "Deleted row survived a cold restart")
        self.playlist_ready = True
        return {"evidence": {"schema_version": 3, "identity_preserved_on_rename_and_reopen": True,
                             "absence_confirmed_after_cold_restart": True}}

    def settings_target(self, identifier):
        self.home()
        self.tap(label="Settings", role="button")
        self.seen(identifier="settings-list")
        viewport = self.command("device.info")["viewport"]
        require(viewport["width"] > 0 and viewport["height"] > 0, "Settings viewport unavailable")
        x, height = viewport["width"] // 2, viewport["height"]
        for attempt in range(12):
            if self.unique(identifier=identifier):
                return
            if attempt < 11:
                self.command("pointer.swipe", {"x": x, "y": height * 7 // 10, "end_x": x,
                                               "end_y": height * 3 // 10, "settle": "off"})
                time.sleep(0.35)
        raise AssertionError(f"Settings control unavailable: {identifier}")

    def diagnostic_sample(self, name, accept, *, after):
        def read():
            if not self.args.native_state.is_file():
                return None
            state = read_json(self.args.native_state)
            if state["schema"] == 1 and state["sample_seq"] > after and accept(state):
                return state
        sample = until(read, seconds=45, description=name)
        (self.output / (name + ".json")).write_text(json.dumps(sample, indent=2) + "\n")
        return sample

    def journal_lifecycle(self):
        if not self.ready:
            raise Blocked("Install/launch did not pass")
        if not self.args.native_state:
            raise Blocked("The native-state collector is required for this diagnostic")
        self.restart()
        self.settings_target("settings-diagnostics-capture")
        pid, = self.status()["process_ids"]
        capture_after = time.monotonic_ns()
        self.tap(identifier="settings-diagnostics-capture")
        enabled = self.diagnostic_sample("journal-capture", lambda s: s["pid"] == pid and any(
            event["operation"] == "CAPTURE" and event.get("phase") == "ENABLED"
            for event in s["journal"].get("events", ())), after=capture_after)
        capture = max(event["sequence"] for event in enabled["journal"]["events"]
                      if event["operation"] == "CAPTURE" and event.get("phase") == "ENABLED")
        away_after = time.monotonic_ns()
        self.move(foreground=False, pids={pid})
        away = self.diagnostic_sample("journal-background", lambda s: s["pid"] == pid
            and s["lifecycle"] in ("background", "suspended"), after=away_after)
        return_after = time.monotonic_ns()
        self.move(foreground=True, pids={pid})

        def lifecycle_recorded(sample):
            if sample["pid"] != pid or sample["lifecycle"] != "foreground":
                return False
            events = sample["journal"].get("events", ())
            return any(capture < first.get("sequence", 0) < second.get("sequence", 0)
                       for first in events if first["operation"] == "BACKGROUND"
                       for second in events if second["operation"] == "FOREGROUND")

        self.diagnostic_sample("journal-foreground", lifecycle_recorded,
                               after=max(away["sample_seq"], return_after))
        self.journal_ready = True
        return {"evidence": {"journal_capture_and_lifecycle": True, "same_guest_pid": True}}

    def offline_policy(self):
        if not self.playlist_ready:
            raise Blocked("Need a passing Room CRUD/cold-restart case")
        offline = "QA Local Library"
        self.restart()
        self.tap(identifier="home-new-playlist")
        self.submit_playlist_name(offline, "Create")
        self.seen(label=offline, role="heading")
        row = until(lambda: self.row(offline), description="local library seed")
        setting = "SELECT offlineOnly FROM settings WHERE id = 0"
        self.settings_target("settings-offline")
        require(self.room_read(setting) in ([], [(0,)]), "Expected initial online setting")
        self.tap(identifier="settings-offline")
        until(lambda: self.room_read(setting) == [(1,)], description="committed offline setting")
        self.restart()
        require(self.room_read(setting) == [(1,)], "Offline setting disappeared on cold launch")
        self.by_name(offline)
        self.seen(label="This playlist is empty")
        require(self.row(offline) == row, "Offline library reopen changed the committed row")
        self.tap(label="Podcasts", role="button")
        self.seen(identifier="podcast-offline-notice")
        _, add = until(lambda: self.unique(label="Add RSS feed", role="button"),
                       description="offline Add RSS feed control")
        require(add.get("enabled") is False, "Offline setting allowed feed admission in the UI")
        self.settings_target("settings-offline")
        self.tap(identifier="settings-offline")
        until(lambda: self.room_read(setting) == [(0,)], description="restored online setting")
        return {"evidence": {"offline_setting_and_local_library_cold_reopen": True,
                             "offline_feed_control_disabled": True}}

    def recovery(self):
        if not self.playlist_ready:
            raise Blocked("Need passing playlist flow and a dedicated disposable database")
        self.restart()
        self.tap(identifier="home-new-playlist")
        self.submit_playlist_name(TITLE, "Create")
        self.seen(label=TITLE, role="heading")
        [(identifier,)] = until(lambda: self.row(TITLE), description="committed recovery seed")
        previous = self.stop()
        db = self.db_path
        require(db.resolve() == db, "Unexpected disposable database path")
        backup = db.with_name("veyra.backup.db")
        product_backup = "absent"
        if file_stamp(backup):
            try:
                with room_snapshot(backup, self.output) as (existing, _, _):
                    if (existing.execute("PRAGMA quick_check").fetchall() == [("ok",)]
                            and existing.execute("PRAGMA foreign_key_check").fetchall() == []):
                        rows = existing.execute("SELECT id FROM playlists WHERE name = ?", (TITLE,)).fetchall()
                        product_backup = "integrity-ok-contains-seed" if rows == [(identifier,)] else "integrity-ok-older"
                    else:
                        product_backup = "integrity-check-failed"
            except (OSError, SnapshotUnavailable, sqlite3.Error):
                product_backup = "unavailable"
        preserved = db.with_name("qa-preserved")
        preserved.mkdir(exist_ok=False)
        seed = preserved / "backup-fixture.db"
        with room_snapshot(db, self.output) as (source, _, _), closing(sqlite3.connect(seed)) as target:
            source.backup(target, pages=128)
            require(target.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
                    and target.execute("PRAGMA foreign_key_check").fetchall() == [],
                    "Invalid recovery seed")
            require(target.execute("SELECT id FROM playlists WHERE name = ?", (TITLE,)).fetchall() == [(identifier,)],
                    "Backup fixture lacks the committed seed")
        seed_digest = digest(seed)

        # A post-backup transaction must disappear. This distinguishes restoration
        # from reopening the prior live database or resetting to an empty library.
        self.launch()
        self.assert_new_process(previous)
        self.tap(identifier="home-new-playlist")
        sentinel = "QA After Backup"
        self.submit_playlist_name(sentinel, "Create")
        self.seen(label=sentinel, role="heading")
        until(lambda: self.row(sentinel), description="committed post-backup control")
        previous = self.stop()
        originals = tuple(path.with_name(path.name + suffix)
                          for path in (db, backup) for suffix in ("", "-wal", "-shm", "-journal"))
        existing = [item for item in originals if file_stamp(item)]
        require(db in existing and db.resolve() == db, "Unexpected live database before recovery")
        for item in existing:
            item.replace(preserved / item.name)
        seed.replace(backup)
        require(digest(backup) == seed_digest, "Backup changed before staging corruption")
        corrupt = b"Veyra synthetic corrupt database\n"
        with db.open("xb") as output:
            output.write(corrupt)
        quarantined = set(db.parent.glob("veyra.corrupt-*.db"))
        self.command("app.launch", {"id": APP})
        self.seen(identifier="recovery-restore")
        self.assert_new_process(previous)
        self.tap(identifier="recovery-restore")
        self.seen(label="Cancel", role="button")
        self.tap(label="Restore last valid backup", role="button", exclude_identifier="recovery-restore")
        self.home()
        self.by_name(TITLE)
        require(self.row(TITLE) == [(identifier,)] and not self.row(sentinel),
                "Restore did not reopen the seeded backup generation")
        new_quarantines = set(db.parent.glob("veyra.corrupt-*.db")) - quarantined
        require(len(new_quarantines) == 1, "Expected one new quarantine artifact")
        [damaged] = new_quarantines
        stamp = file_stamp(damaged)
        require(stamp and stamp[2] == len(corrupt) and damaged.read_bytes() == corrupt,
                "App did not retain the synthetic damaged bytes")
        self.restart()
        self.by_name(TITLE)
        require(self.row(TITLE) == [(identifier,)] and not self.row(sentinel)
                and self.room_read("PRAGMA quick_check") == [("ok",)]
                and self.room_read("PRAGMA foreign_key_check") == [],
                "Recovered database did not remain intact through a cold reopen")
        return {"evidence": {"backup_source": "sqlite-snapshot-fixture",
                             "backup_sha256": seed_digest, "product_backup_before_injection": product_backup,
                             "damaged_bytes_quarantined": True,
                             "post_backup_control_absent_on_cold_reopen": True}}

    def steps(self, steps):
        for step in steps:
            if "tap" in step:
                self.tap(**step["tap"])
            else:
                self.command(step["command"], step.get("params"))

    def private_feed_rejection(self):
        if not self.ready:
            raise Blocked("Install/launch did not pass")
        config = self.media_config("private_feed_rejection")
        self.restart()
        self.steps(config["open"])
        field = config["url_field"]
        self.seen(**field)
        assets = ("admission.xml", "tone.mp3")
        state = self.fixture("status")
        require(not state["dropped"] and all(name in state["assets"] for name in assets),
                "Negative control requires a ready feed and enclosure")
        url = self.args.origin + "/feeds/admission.xml"
        with ORIGIN_CONNECTION.open(Request(url, method="HEAD"), timeout=5) as response:
            require(response.status == 200 and response.headers.get_content_type() == "application/rss+xml",
                    "Host could not read the synthetic RSS route")

        def head_complete():
            current = self.fixture("status")
            if any(event["event"] == "complete" and event["method"] == "HEAD"
                   and event["name"] == "admission.xml" and event["request_seq"] > state["seq"]
                   for event in current["events"]):
                return current
            return None

        baseline = until(head_complete, seconds=10, description="recorded host HEAD control")["seq"]
        self.command("text.replace", {"text": url, "selector": field | {"owner_app": APP},
                                      "method": "native", "verify_text": True})
        until(lambda: (hit := self.unique(role="textfield")) and hit[1].get("value") == url,
              description="exact feed URL in native field")
        submit_after = time.monotonic_ns()
        self.tap(label="Add feed", role="button")
        self.seen(prefix="This source is not supported.")
        if self.journal_ready:
            pid, = self.status()["process_ids"]
            self.diagnostic_sample("journal-feed-rejected", lambda sample:
                sample["pid"] == pid and any(
                    event["component"] == "NETWORK" and event["operation"] == "FEED"
                    and event["outcome"] == "FAILED" and event.get("failure_code") == "UNSUPPORTED_SOURCE"
                    for event in sample["journal"].get("events", ())), after=submit_after)
            self.observed.append("app-journal-unsupported-source")
        self.tap(label="Cancel", role="button")
        self.absent(**field)
        self.seen(label="Add RSS feed", role="button")
        state = self.fixture("status")
        require(not state["dropped"] and (not state["events"] or state["events"][0]["seq"] <= baseline + 1),
                "Missing contiguous origin observation")
        require(not any(event["seq"] > baseline and event.get("name") in assets
                        for event in state["events"]), "Rejected private RSS route reached the origin")
        return {"evidence": {"source_policy_branch": "https_url_required",
                             "origin_contacts": 0,
                             "fixture_sha256": {name: state["assets"][name]["sha256"]
                                                for name in assets}}}

    def media_config(self, key):
        if not self.ready:
            raise Blocked("Install/launch did not pass")
        if key not in self.recipe:
            if key == "video":
                raise NoIosVideoSurface("ios-video-surface-absent")
            raise MissingMediaRoute(f"{key} requires a verified UITA route for the pinned app")
        return self.recipe[key]

    def native(self, label, *, after=-1, accept=lambda sample: True, seconds=35):
        if not self.args.native_state:
            raise MissingPlaybackTelemetry("An app-scoped native playback probe is required")
        def read():
            if not self.args.native_state.is_file():
                return None
            state = read_json(self.args.native_state)
            if state.get("playback_telemetry", {}).get("status") == "unavailable":
                raise MissingPlaybackTelemetry("App-scoped player, decoder and Now Playing telemetry unavailable")
            if state.get("pid") not in self.status()["process_ids"]:
                return None
            if state.get("sample_seq", -1) <= after or not accept(state):
                return None
            return state
        state = until(read, seconds, f"fresh native evidence for {label}")
        (self.output / f"{label}.json").write_text(json.dumps(state, indent=2) + "\n")
        return state

    def playing(self, label, identity, *, after=-1, position=None, generation=None, seconds=45):
        return self.native(label, after=after, seconds=seconds, accept=lambda s:
            s.get("source_title") == identity and s.get("phase") == "PLAYING" and s.get("rate", 0) > 0
            and (position is None or position(s["position_ms"]))
            and (generation is None or s.get("generation") == generation))

    def advances(self, label, identity, first):
        return self.playing(label, identity, after=first["sample_seq"], generation=first["generation"],
                            position=lambda ms: ms >= first["position_ms"] + 1500)

    def still(self, label, first, phase):
        time.sleep(2)
        return self.native(label, after=first["sample_seq"], accept=lambda s:
            s.get("source_title") == first["source_title"] and s.get("phase") == phase
            and s["generation"] == first["generation"]
            and abs(s["position_ms"] - first["position_ms"]) <= 400 and s["rate"] == 0)

    def open_media(self, key, config):
        self.restart()
        asset = config.get("fixture")
        if asset:
            baseline = self.fixture("status")["seq"]
        self.steps(config["open"])
        self.seen(**config["visible"])
        self.observed.append("media-ui-visible")
        if asset:
            until(lambda: any(e["seq"] > baseline and e.get("name") == asset and
                              e["event"] == "request" and e["method"] == "GET" and e["code"] in (200, 206)
                              for e in self.fixture("status")["events"]), description="media fixture GET")
            self.observed.append("media-origin-get")
        return self.playing(key + "-playing", config["title"])

    def audio(self):
        config = self.media_config("audio")
        title = config["title"]
        start = self.open_media("audio", config)
        next_sample = self.advances("audio-advanced", title, start)
        require(start["duration_ms"] >= 119000, "Wrong synthetic asset duration")
        require(next_sample["decoded_audio_frames"] > start["decoded_audio_frames"]
                and abs(next_sample["audio_peak_hz"] - 440) <= 10 and next_sample["audio_rms"] > 0.005,
                "Missing actual decoded 440 Hz audio")
        self.steps(config["pause"])
        paused = self.native("audio-paused", after=next_sample["sample_seq"], accept=lambda s:
                             s["phase"] == "PAUSED" and s["source_title"] == title and s["rate"] == 0)
        still = self.still("audio-paused-hold", paused, "PAUSED")
        self.steps(config["seek"])
        seek = self.native("audio-seek", after=still["sample_seq"], accept=lambda s:
                           s["source_title"] == title and s["generation"] == paused["generation"]
                           and s["seek_sequence"] > paused["seek_sequence"] and s["seek_finished"]
                           and s["rate"] == 0 and abs(s["position_ms"] - config["seek_ms"]) <= 2500)
        self.steps(config["resume"])
        resumed = self.playing("audio-resumed", title, after=seek["sample_seq"],
                               position=lambda ms: abs(ms - seek["position_ms"]) <= 6000)
        self.advances("audio-resume-advanced", title, resumed)

    def video(self):
        config = self.media_config("video")
        title = config["title"]
        first = self.open_media("video", config)
        crop = tuple(config["frame_region"])
        samples = []
        for index, (color, offset) in enumerate((("red", 0), ("blue", 2000), ("red", 0))):
            def in_next_color_window(ms):
                return ms > first["position_ms"] and offset + 300 <= ms % 4000 <= offset + 1250

            frame = self.playing(f"video-native-{index}", title, after=first["sample_seq"],
                                 generation=first["generation"], position=in_next_color_window)
            picture = self.screen(f"video-{index}")
            require(0 <= crop[0] < crop[2] <= picture.width and 0 <= crop[1] < crop[3] <= picture.height,
                    "Video ROI outside current screenshot viewport")
            image = picture.crop(crop)
            red, _, blue = ImageStat.Stat(image).mean
            require((red - blue if color == "red" else blue - red) > 55, f"Expected {color} fixture marker")
            samples.append((frame, image))
            first = frame
        for (prev, before), (curr, after) in zip(samples, samples[1:]):
            require(curr["decoded_video_pts_ms"] > prev["decoded_video_pts_ms"], "Video decode PTS stalled")
            require(sum(ImageStat.Stat(ImageChops.difference(before, after)).mean) > 65, "Visible frame stalled")

    def background(self):
        config = self.media_config("background")
        title = config["title"]
        first = self.open_media("background", config)
        pids = set(self.status()["process_ids"])
        self.move(foreground=False, pids=pids)
        away = self.native("background-entered", after=first["sample_seq"], accept=lambda s:
                           s["lifecycle"] == "background" and s["phase"] == "PLAYING" and s["source_title"] == title)
        advanced = self.native("background-advanced", after=away["sample_seq"], accept=lambda s:
            s["lifecycle"] == "background" and s["generation"] == away["generation"]
            and s["phase"] == "PLAYING" and s["source_title"] == title and s["rate"] > 0
            and s["position_ms"] >= away["position_ms"] + 2000)
        self.move(foreground=True, pids=pids)
        self.seen(**config["visible"])
        self.native("foreground-resumed", after=advanced["sample_seq"], accept=lambda s:
                    s["lifecycle"] == "foreground" and s["pid"] == first["pid"]
                    and s["source_title"] == title and s["phase"] == "PLAYING" and s["rate"] > 0
                    and s["generation"] == advanced["generation"]
                    and s["position_ms"] >= advanced["position_ms"])

    def now_playing(self):
        config = self.media_config("now_playing")
        title = config["title"]
        start = self.open_media("now-playing", config)
        metadata = self.native("native-media-session", after=start["sample_seq"], accept=lambda s:
            s.get("source_title") == title and s.get("session_category") == "AVAudioSessionCategoryPlayback"
            and s.get("session_active") is True and s.get("now_playing_title") == title
            and s.get("now_playing_rate", 0) > 0 and s.get("now_playing_duration_ms", 0) >= 119000
            and abs(s["position_ms"] - s["now_playing_elapsed_ms"]) < 5000)
        self.steps(config["open_os_surface"])
        self.seen(**config["os_title"])
        self.steps(config["os_pause"])
        paused = self.native("os-command-paused", after=metadata["sample_seq"], accept=lambda s:
            s["phase"] == "PAUSED" and s["source_title"] == title and s["now_playing_rate"] == 0
            and s["remote_command_seq"] > metadata["remote_command_seq"])
        self.still("os-command-hold", paused, "PAUSED")
        self.steps(config["os_play"])
        resumed = self.playing("os-command-resumed", title, after=paused["sample_seq"])
        require(resumed["remote_command_seq"] > paused["remote_command_seq"], "No OS play command observed")
        self.advances("os-command-advanced", title, resumed)
        self.steps(config["close_os_surface"])

    def interruption(self):
        config = self.media_config("interruption")
        title = config["title"]
        for may_resume in (True, False):
            name = "resume" if may_resume else "hold"
            first = self.open_media("interruption-" + name, config)
            self.steps(config["begin_os_interruption"])
            began = self.native(f"interruption-{name}-began", after=first["sample_seq"], accept=lambda s:
                s["interruption_seq"] > first["interruption_seq"] and s["interruption"] == "began"
                and s["phase"] == "PAUSED" and s["source_title"] == title)
            self.still(f"interruption-{name}-settled", began, "PAUSED")
            self.steps(config["end_os_interruption_resume" if may_resume else "end_os_interruption_hold"])
            ended = self.native(f"interruption-{name}-ended", after=began["sample_seq"], accept=lambda s:
                s["interruption_seq"] > began["interruption_seq"] and s["interruption"] == "ended"
                and s["interruption_should_resume"] is may_resume and s["source_title"] == title)
            if may_resume:
                resumed = self.playing("interruption-auto-resumed", title, after=ended["sample_seq"])
                self.advances("interruption-auto-advanced", title, resumed)
            else:
                self.still("interruption-no-auto-resume", ended, "PAUSED")

    def fixture(self, verb):
        if not self.args.origin or not os.environ.get("VEYRA_FIXTURE_TOKEN"):
            raise Blocked("Missing authenticated runner fixture origin")
        request = Request(f"{self.args.origin}/control/{verb}", method="GET" if verb == "status" else "POST",
                          headers={"Authorization": "Bearer " + os.environ["VEYRA_FIXTURE_TOKEN"]})
        with ORIGIN_CONNECTION.open(request, timeout=5) as response:
            return json.load(response)

    def outage(self):
        config = self.media_config("network")
        title, name = config["title"], config["fixture"]
        baseline = self.fixture("restore")["seq"]
        first = self.open_media("network", config)
        advancing = self.advances("network-before-drop", title, first)

        def origin_event(after, predicate):
            status = self.fixture("status")
            return next((event for event in status["events"]
                         if event["seq"] > after and event.get("name") == name and predicate(event)), None)

        require(origin_event(baseline, lambda e: e["event"] == "request" and e["method"] == "GET"),
                "Guest playback did not fetch from the fixture origin")
        drop = self.fixture("drop")["seq"]
        try:
            # Force an unbuffered seek via the real UI. A cached-only run cannot pass this case.
            self.steps(config["seek_unbuffered"])
            failed = self.native("network-stalled", after=advancing["sample_seq"], seconds=65, accept=lambda s:
                s["phase"] in ("BUFFERING", "ERROR") and s["source_title"] == title and s["rate"] == 0)
            time.sleep(2)
            stalled = self.native("network-stalled-hold", after=failed["sample_seq"], accept=lambda s:
                s["phase"] in ("BUFFERING", "ERROR") and s["source_title"] == title and s["rate"] == 0
                and abs(s["position_ms"] - failed["position_ms"]) <= 400)
            until(lambda: origin_event(drop, lambda e: e["method"] == "GET" and
                  (e["event"] == "refused" or e["event"] == "incomplete" and e["expected"] > e["sent"])),
                  description="a guest media request interrupted by the origin")
        finally:
            restore = self.fixture("restore")["seq"]
        if stalled["phase"] == "ERROR":
            self.steps(config["retry"])
        recovered = self.playing("network-recovered", title, after=stalled["sample_seq"], seconds=65)
        require(abs(recovered["position_ms"] - config["expected_resume_ms"]) <= 6000,
                "Unexpected position after network recovery")
        self.advances("network-recovered-advanced", title, recovered)
        until(lambda: origin_event(restore, lambda e: e["event"] == "request" and
              e["method"] == "GET" and e["code"] == 206 and e["start"] > 0),
              description="new nonzero HTTP 206 after restore")
        (self.output / "network-origin-events.json").write_text(json.dumps(self.fixture("status"), indent=2) + "\n")

    def download(self):
        config = self.media_config("download")
        title = config["title"]
        name = "offline-tone.m4a"
        self.restart()
        self.steps(config["open"])
        self.absent(**config["downloaded"])
        baseline = self.fixture("restore")["seq"]
        self.steps(config["save"])

        def completed_transfer():
            state = self.fixture("status")
            size = state["assets"][name]["bytes"]
            ranges = sorted(
                (event["start"], event["start"] + event["sent"])
                for event in state["events"]
                if event["event"] == "complete" and event["request_seq"] > baseline
                and event["name"] == name and event["method"] == "GET"
                and event["sent"] == event["expected"] and event["sent"] > 0
            )
            covered = 0
            for start, end in ranges:
                if start > covered:
                    break
                covered = max(covered, end)
            return covered == size

        until(completed_transfer, seconds=100, description="complete transfer of the dedicated download fixture")
        self.seen(**config["downloaded"])
        self.observed.append("complete-download-and-saved-ui")
        previous = self.stop()
        require(previous, "Download completed without a live Veyra process")
        self.fixture("drop")
        try:
            self.launch()
            self.assert_new_process(previous)
            self.steps(config["open_saved"])
            self.seen(**config["downloaded"])
            require(self.fixture("status")["dropped"], "Origin available during cold reopen")
            self.observed.append("saved-ui-in-fresh-process-with-origin-dropped")
            self.steps(config["play_saved"])
            start = self.playing("download-offline-playing", title)
            decoded = self.advances("download-offline-advanced", title, start)
            require(decoded["decoded_audio_frames"] > start["decoded_audio_frames"]
                    and abs(decoded["audio_peak_hz"] - 440) <= 10 and decoded["audio_rms"] > 0.005,
                    "No decoded signal from the saved fixture after cold launch")
            require(self.fixture("status")["dropped"], "Fixture origin was restored during offline playback")
        finally:
            self.fixture("restore")

    def install_failure_evidence(self, error):
        evidence = {
            "suite_frames": [
                {"function": frame.f_code.co_name, "line": line}
                for frame, line in walk_tb(error.__traceback__)
                if frame.f_code.co_filename == __file__
            ],
        }
        try:
            output = subprocess.check_output(
                ["x86sim", "--phone", self.args.device, "app-state", APP, "--json"],
                stderr=subprocess.DEVNULL, timeout=10,
            )
            state = json.loads(output)
            app, = state["apps"]
            if (state["schema"] != 1 or state["phone"] != self.args.device or app["bundle_id"] != APP
                    or any(type(app[key]) is not bool for key in ("installed", "running"))):
                raise ValueError("Unexpected x86Sim app-state")
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
            evidence["app_state"] = {"status": "unavailable"}
            return evidence

        evidence["app_state"] = {"installed": app["installed"], "running": app["running"]}
        exit_report = app.get("last_exit")
        if isinstance(exit_report, dict):
            how = re.match(r"^(SIG[A-Z0-9]+|exit\([0-9]{1,3}\))(?=\s|$)", str(exit_report.get("how", "")))
            reason = str(exit_report.get("reason", ""))
            category = "unclassified"
            for prefix, value in (
                ("dyld: Library not loaded", "dyld-library-not-loaded"),
                ("dyld: Symbol not found", "dyld-symbol-not-found"),
                ("dyld:", "dyld"),
                ("translator:", "translator"),
                ("namespace ", "abort-with-payload"),
            ):
                if reason.startswith(prefix):
                    category = value
                    break
            evidence["app_state"]["last_exit"] = {
                "how": how[1] if how else "other",
                "category": category,
            }
        return evidence

    def run(self):
        journeys = (
            ("original-install-launch", self.install), ("playlist-crud-cold-restart", self.playlist),
            ("playlist-background-foreground", self.playlist_lifecycle),
            ("native-journal-lifecycle", self.journal_lifecycle),
            ("private-feed-rejection", self.private_feed_rejection), ("offline-policy-local-library", self.offline_policy),
            ("audio-seek-pause-resume", self.audio), ("video-visible-frame-progression", self.video),
            ("background-and-foreground", self.background), ("now-playing-and-remote-commands", self.now_playing),
            ("av-audio-session-interruption", self.interruption), ("network-interruption-recovery", self.outage),
            ("download-offline-cold-restart", self.download), ("room-recovery", self.recovery),
        )
        self.results = {name: {"status": "unrun"} for name, _ in journeys}
        for name, case in journeys:
            self.observed = []
            try:
                details = case() or {}
                self.results[name] = {"status": "pass", **details}
            except Exception as error:
                self.results[name] = {"status": "blocked" if isinstance(error, Blocked) else "fail",
                                      "type": type(error).__name__, "detail": str(error)}
                if isinstance(error, NoIosVideoSurface):
                    self.results[name]["status"] = "not-shipped-at-pinned-commit"
                if isinstance(error, (MissingMediaRoute, NoIosVideoSurface)):
                    self.results[name]["reason"] = str(error)
                    continue
                install_failure = name == "original-install-launch"
                if install_failure:
                    self.results[name]["evidence"] = self.install_failure_evidence(error)
                try:
                    self.screen(name + "-failure")
                except Exception:
                    pass
                try:
                    tree = self.tree()
                    if install_failure:
                        visible = [node for node in tree["nodes"]
                                   if node.get("owner_app") == APP and node.get("visible", True)]
                        self.results[name]["evidence"]["ax"] = {
                            "veyra_is_foreground": tree.get("foreground_app") == APP,
                            "truncated": tree.get("truncated") is True,
                            "visible_veyra_nodes": len(visible),
                            "home_button": any(node.get("label") == "Home" and node.get("role") == "button"
                                               for node in visible),
                            "home_search": any(node.get("accessibility_id") == "home-search" for node in visible),
                        }
                    (self.output / (name + "-AX.json")).write_text(json.dumps(tree, indent=2) + "\n")
                except Exception:
                    pass
            finally:
                if self.observed:
                    self.results[name]["observed"] = self.observed
                summary = gate_summary(self.results, strict_all_gates=self.args.strict_all_gates,
                                       source_exclusions=SOURCE_EXCLUSIONS)
                dump(self.output / "results.json",
                     {"status": summary["status"], "cases": self.results, "summary": summary})
        return int(summary["status"] == "failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("connection", "token-file", "app", "receipt", "output"):
        parser.add_argument("--" + flag, type=Path, required=True)
    parser.add_argument("--media-recipe", type=Path)
    parser.add_argument("--native-state", type=Path)
    parser.add_argument("--device", required=True)
    parser.add_argument("--strict-all-gates", action="store_true")
    parser.add_argument("--origin")
    parser.add_argument("--build-source", choices=("ubuntu-option-a", "macos-reference"),
                        default="ubuntu-option-a")
    args = parser.parse_args()
    if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("RUNNER_OS") != "Linux":
        parser.error("run this acceptance suite only on the Ubuntu GitHub Actions runner")
    with LiveUI.open(args.connection, args.token_file, timeout=80, retries=0) as ui:
        raise SystemExit(Journey(args, ui).run())


if __name__ == "__main__":
    main()
