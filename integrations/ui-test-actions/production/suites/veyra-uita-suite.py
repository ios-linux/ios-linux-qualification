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
import time
from urllib.request import Request, urlopen

from PIL import Image, ImageChops, ImageStat
from ui_sdk import LiveUI
from qualification_uita import Blocked, data_container, dump, gate_summary, reply_result

APP = "dev.veyra.app"
COMMIT = "6d0e26f47befb14a035cfa8bd6e6020369c63808"
TITLE = "QA Offline Playlist"
EDIT = " Renamed"
RESOURCE_ROOT = "compose-resources/composeResources/dev.veyra.generated.resources"
RESOURCE_FILES = tuple(
    f"font/ibm_plex_sans_arabic_{weight}.ttf" for weight in ("regular", "medium", "semibold")
) + ("files/licenses/font_manifest.json", "files/legal/index.json")


class MissingMediaRoute(Blocked):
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
        self.results = {}
        self.ready = False
        self.playlist_ready = False

    def command(self, name, params=None):
        if name not in self.commands:
            raise Blocked(f"ui-test-actions backend lacks {name}")
        return reply_result(self.ui.action(name, params or {}, timeout=80), name)

    def tree(self):
        return self.ui.inspect(scope="active", include_hidden=False, force_refresh=True,
                               limit=500, ref_all=True)["result"]

    def nodes(self, *, owner=APP, label=None, identifier=None, role=None, prefix=None):
        tree = self.tree()
        require(not tree.get("truncated"), "AX snapshot is truncated")
        nodes = [node for node in tree["nodes"]
                 if node.get("owner_app") == owner and node.get("visible", True)
                 and (label is None or node.get("label") == label)
                 and (identifier is None or node.get("accessibility_id") == identifier)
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
        self.seen(identifier="home-search")
        require(self.status()["running"], "App lacks a running process")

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
        if self.args.db is None:
            try:
                home = data_container(self.args.device, APP)
            except Blocked:
                pass  # Cold-restart UI remains useful and storage-specific checks will report blocked.
            else:
                self.args.db = home / "Library/Application Support/Veyra/veyra.db"
        if self.args.db:
            until(self.args.db.is_file, description="Room database creation")
            with closing(self.db()) as db:
                require(db.execute("PRAGMA user_version").fetchone() == (3,), "Expected Room schema v3")
        self.ready = True
        return {"install_route": route}

    def db(self):
        if self.args.db is None:
            raise Blocked("A dedicated app-container database path is needed for direct Room evidence")
        return sqlite3.connect(self.args.db.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)

    def row(self, name):
        with closing(self.db()) as conn:
            return conn.execute("SELECT id FROM playlists WHERE name = ?", (name,)).fetchall()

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
        self.tap(identifier="home-new-playlist")
        self.submit_playlist_name(TITLE, "Create")
        self.seen(label=TITLE, role="heading")
        self.seen(label="This playlist is empty")
        identifier = None
        if self.args.db:
            [(identifier,)] = until(lambda: self.row(TITLE), description="committed playlist row")
        self.tap(label="Playlist options")
        self.tap(label="Rename playlist")
        self.submit_playlist_name(TITLE + EDIT, "Rename")
        self.seen(label=TITLE + EDIT, role="heading")
        if self.args.db:
            until(lambda: self.row(TITLE + EDIT) == [(identifier,)] and not self.row(TITLE),
                  description="in-place persisted rename")
        self.restart()
        self.by_name(TITLE + EDIT)
        self.tap(label="Playlist options")
        self.tap(label="Delete playlist")
        self.tap(label="Delete")
        self.seen(label="Library", role="button")
        self.restart()
        self.tap(label="Library", role="button")
        self.absent(prefix=f"{TITLE + EDIT},", role="button")
        if not self.args.db:
            raise Blocked("UI create, rename, delete and cold restart passed; direct SQLite proof needs --db")
        require(not self.row(TITLE + EDIT), "Deleted row survived a cold restart")
        self.playlist_ready = True

    def recovery(self):
        if not self.playlist_ready:
            raise Blocked("Need passing playlist flow and a dedicated disposable database")
        self.restart()
        self.tap(identifier="home-new-playlist")
        self.submit_playlist_name(TITLE, "Create")
        self.seen(label=TITLE, role="heading")
        [(identifier,)] = until(lambda: self.row(TITLE), description="committed recovery seed")
        self.stop()
        # Work only in the explicit disposable Veyra data directory on the dedicated CI phone.
        db = self.args.db.resolve()
        require(db.name == "veyra.db" and db.parent.name == "Veyra", "Unexpected Veyra database path")
        backup = db.with_name("veyra.backup.db")
        seed = db.with_name("qa-seed.db")
        require(not seed.exists(), "Recovery test requires an unused fixture slot")
        with closing(self.db()) as source, closing(sqlite3.connect(seed)) as target:
            source.backup(target)
            require(target.execute("PRAGMA integrity_check").fetchone() == ("ok",), "Invalid recovery seed")
        # Preserve an app-generated backup if present; use a verified CI backup for deterministic recovery.
        preserved = db.with_name("qa-preserved")
        preserved.mkdir(exist_ok=False)
        for path in (db, db.with_suffix(".db-wal"), db.with_suffix(".db-shm"), backup):
            if path.exists():
                path.replace(preserved / path.name)
        seed.replace(backup)
        db.write_bytes(b"Veyra synthetic corrupt database\n")
        self.command("app.launch", {"id": APP})
        self.seen(label="Restore last valid backup")
        self.tap(label="Restore last valid backup")
        self.seen(prefix="Restore the last valid backup?")
        self.tap(label="Restore last valid backup", role="button")
        self.seen(identifier="home-search")
        self.by_name(TITLE)
        require(self.row(TITLE) == [(identifier,)], "Recovery changed playlist identity")
        require(any(db.parent.glob("veyra.corrupt-*")), "App failed to preserve damaged data")
        self.restart()
        self.by_name(TITLE)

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
        baseline = self.fixture("status")["seq"]
        url = self.args.origin + "/media/tone.mp3"
        self.command("text.replace", {"text": url, "selector": field | {"owner_app": APP},
                                      "method": "native", "verify_text": True})
        until(lambda: (hit := self.unique(role="textfield")) and hit[1].get("value") == url,
              description="exact feed URL in native field")
        self.tap(label="Add feed", role="button")
        self.seen(prefix="This source is not supported.")
        self.tap(label="Cancel", role="button")
        self.absent(**field)
        self.seen(label="Add RSS feed", role="button")
        events = self.fixture("status")["events"]
        require(not any(event["seq"] > baseline and event.get("name") == "tone.mp3"
                        for event in events), "Rejected private feed reached the media origin")

    def media_config(self, key):
        if not self.ready:
            raise Blocked("Install/launch did not pass")
        if key not in self.recipe:
            raise MissingMediaRoute(f"{key} requires a recorded UITA route for the pinned app and synthetic fixture")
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
        with urlopen(request, timeout=5) as response:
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

    def run(self):
        journeys = (
            ("original-install-launch", self.install), ("playlist-crud-cold-restart", self.playlist),
            ("playlist-background-foreground", self.playlist_lifecycle),
            ("private-feed-rejection", self.private_feed_rejection),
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
                try:
                    self.screen(name + "-failure")
                    (self.output / (name + "-AX.json")).write_text(json.dumps(self.tree(), indent=2) + "\n")
                except Exception:
                    pass
            finally:
                if self.observed:
                    self.results[name]["observed"] = self.observed
                summary = gate_summary(self.results, strict_all_gates=self.args.strict_all_gates)
                dump(self.output / "results.json",
                     {"status": summary["status"], "cases": self.results, "summary": summary})
        return int(summary["status"] == "failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("connection", "token-file", "app", "receipt", "output"):
        parser.add_argument("--" + flag, type=Path, required=True)
    for flag in ("db", "media-recipe", "native-state"):
        parser.add_argument("--" + flag, type=Path)
    parser.add_argument("--device", required=True)
    parser.add_argument("--strict-all-gates", action="store_true")
    parser.add_argument("--origin")
    parser.add_argument("--build-source", choices=("ubuntu-option-a", "macos-reference"),
                        default="ubuntu-option-a")
    args = parser.parse_args()
    if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("RUNNER_OS") != "Linux":
        parser.error("run this acceptance suite only on the Ubuntu GitHub Actions runner")
    if args.db and (args.db.name != "veyra.db" or args.db.parent.name != "Veyra"):
        parser.error("--db must name the dedicated CI phone's Veyra/veyra.db")
    with LiveUI.open(args.connection, args.token_file, timeout=80, retries=0) as ui:
        raise SystemExit(Journey(args, ui).run())


if __name__ == "__main__":
    main()
