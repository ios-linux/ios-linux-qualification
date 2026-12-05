#!/usr/bin/env python3
"""PassVault acceptance draft. Run only inside an isolated GitHub Actions simulator job."""

import argparse
from contextlib import ExitStack
import base64
import json
import os
from pathlib import Path
import plistlib
import re
import secrets
import sqlite3
import string
import subprocess
from time import monotonic, sleep

from agent import ClientError
from ui_sdk import LiveUI
from qualification_uita import Blocked, data_container


BUNDLE = "com.passvault.ios.debug"
OLD_BUILD = (1017004,)
TITLE = "Qualification Login"
USER = "pv-qa@example.invalid"
EDITED = USER + ".updated"
RECOVERY = "PassVault cannot recover or reset the master password."


class CheckFailed(Exception):
    """A constant, safe-to-report acceptance failure."""


class LeakFound(Exception):
    """Stop immediately when an observation contains a complete canary."""


def require(condition, reason):
    if not condition:
        raise CheckFailed(reason)


def marker():
    return "".join(secrets.choice(string.ascii_lowercase) for _ in range(16))


def version(value):
    return tuple(map(int, str(value).split(".")))


def focused(node):
    return node.get("focused", node.get("properties", {}).get("focused")) is True


def password(node):
    return node.get("password", node.get("properties", {}).get("password")) is True


def named(tag, *labels):
    return lambda node: node.get("accessibility_id") == tag or (
        node.get("label", "").casefold() in {label.casefold() for label in labels}
    )


class Suite:
    def __init__(self, ui, args, resources):
        self.ui = ui
        self.args = args
        self.resources = resources
        self.master, self.login, self.wrong, self.backup = (marker() for _ in range(4))
        self.canaries = [self.master, self.login, self.wrong, self.backup]
        self.results = {}
        self.frames_checked = 0
        self.capture_ready = False
        self.device = self.call("device.info")
        require(self.device.get("platform") == "ios" and
                self.device.get("form_factor_hardware") == "simulator",
                "Acceptance requires an iOS simulator session")
        require(self.device.get("driver", {}).get("name") == "ios_x86sim",
                "Expected the x86Sim adapter")

    def reject_leaks(self, data):
        for secret in self.canaries:
            raw = secret.encode()
            variants = (raw, secret.encode("utf-16le"), secret.encode("utf-16be"),
                        raw.hex().encode(), base64.b64encode(raw).rstrip(b"="))
            if any(variant.lower() in data.lower() for variant in variants):
                raise LeakFound("Plaintext canary in a session response, screenshot, or diagnostic file")

    def call(self, command, params=None):
        response = self.ui.action(command, params or {}, timeout=80)
        self.reject_leaks(json.dumps(response, ensure_ascii=False).encode())
        require(response.get("ok", True), "Session command failed")
        return response["result"]

    def tree(self, *, app_only=True):
        result = self.call("tree.snapshot", {
            "scope": "active" if app_only else "all", "force_refresh": True,
            "include_hidden": True, "limit": 2500, "max_text_len": 2048,
        })
        require(not result.get("truncated"), "Accessibility observation was truncated")
        if app_only and result.get("foreground_app") not in (None, "", BUNDLE):
            return []
        return [node for node in result["nodes"] if not app_only or node.get("owner_app") == BUNDLE]

    def find(self, predicate, *, timeout=35, visible=True, app_only=True, first=False):
        until = monotonic() + timeout
        while True:
            matches = [node for node in self.tree(app_only=app_only)
                       if (not visible or node.get("visible", True)) and predicate(node)]
            if len(matches) == 1:
                return matches[0]
            if matches and first:
                return min(matches, key=lambda node: node["bounds"]["y"])
            if monotonic() >= until:
                raise CheckFailed("Expected accessibility target did not resolve uniquely")
            sleep(0.4)

    def point(self, node):
        box = node["bounds"]
        require(box["width"] > 0 and box["height"] > 0, "Target has no actionable bounds")
        return box["x"] + box["width"] // 2, box["y"] + box["height"] // 2

    def tap(self, node):
        require(node.get("enabled", True), "Target is disabled")
        # Bind point coordinates to the backend viewport using a session screenshot.
        if not self.capture_ready:
            self.reject_leaks(self.ui.screenshot())
            self.capture_ready = True
        x, y = self.point(node)
        self.call("pointer.click", {"x": x, "y": y, "settle": "off"})

    def scroll(self):
        viewport = self.call("device.info").get("viewport", {})
        if not viewport.get("width"):
            self.reject_leaks(self.ui.screenshot())
            self.capture_ready = True
            viewport = self.call("device.info").get("viewport", {})
        require(viewport.get("width") and viewport.get("height"), "Viewport unavailable")
        x, height = viewport["width"] // 2, viewport["height"]
        self.call("pointer.swipe", {"x": x, "y": height * 7 // 10, "end_x": x,
                                    "end_y": height * 3 // 10, "settle": "off"})

    def button(self, tag, *labels, first=False, scroll=False):
        predicate = named(tag, *labels)
        for attempt in range(4 if scroll else 1):
            try:
                node = self.find(lambda node: predicate(node) and node.get("enabled", True),
                                 timeout=4 if scroll else 35, first=first)
            except CheckFailed:
                if not scroll or attempt == 3:
                    raise
                self.scroll()
            else:
                self.tap(node)
                return

    def field(self, tag, label):
        target = named(tag, label)
        return lambda node: target(node) and node.get("role") in ("textbox", "textfield", "textview")

    def plain(self, tag, label, value, *, append=False):
        predicate = self.field(tag, label)
        node = self.find(predicate)
        before = node.get("value") if append else ""
        if append:
            require(before == USER, "Edit opened with an unexpected username")
        self.tap(node)
        self.call("text.insert" if append else "text.replace",
                  {"text": value, "method": "native", "settle": "off"})
        self.find(lambda item: predicate(item) and item.get("value") == before + value)
        self.dismiss_if_present()

    def secure_node(self, wanted=None):
        # These full-width forms expose a single secure editor. The session intentionally
        # redacts its identifier as well as its label/value; unlock still has a single editor.
        return self.find(lambda node: password(node) and
                         (wanted is None or focused(node) is wanted), timeout=22)

    def keyboard_key(self, label):
        try:
            return self.find(lambda node: node.get("role") == "key" and
                             node.get("label") == label, timeout=8, app_only=False)
        except CheckFailed:
            raise Blocked("x86Sim software keyboard key is unavailable through the session") from None

    def enter_secret(self, secret, *, erase=0):
        node = self.secure_node()
        if not focused(node) or not self.keyboard_present(self.tree(app_only=False)):
            self.tap(node)
        self.secure_node(True)
        # Secure entry uses native keyboard taps. A full canary never enters a command payload.
        for character in ["delete"] * erase + list(secret):
            self.tap(self.keyboard_key(character))
        return self.secure_node(True)

    def assert_frame(self, name):
        if not self.args.ocr:
            raise Blocked("Screenshot redaction requires a runner OCR executable")
        image = self.ui.screenshot()
        self.reject_leaks(image)
        # Tesseract's stdin/stdout keeps pixels and recognized text off disk and out of job logs.
        completed = subprocess.run([self.args.ocr, "stdin", "stdout", "--psm", "11"],
                                   input=image, capture_output=True, check=False, timeout=25)
        require(completed.returncode == 0, "Screenshot OCR failed")
        self.reject_leaks(completed.stdout)
        text = completed.stdout.decode(errors="replace").lower()
        compact = re.sub(r"[^a-z]", "", text)
        if any(secret in compact for secret in self.canaries):
            raise LeakFound("Canary visible in screenshot OCR")
        # Check that OCR actually sees the target app. A black or unreadable frame is inconclusive.
        require(any(word in text for word in ("passvault", "password", "credential", "backup", "unlock")),
                "Screenshot has no readable PassVault positive control")
        self.frames_checked += 1

    def redaction(self, name, *, focus):
        def verify():
            node = self.secure_node(focus)
            require(node.get("value") in ("", None), "Secure node returned a value")
            require(node.get("label") in ("", "Secure field", None),
                    "Secure node label was not redacted")
            require(not node.get("accessibility_id"), "Secure node identifier was not redacted")
            self.assert_frame(name)
        self.stage(name, verify)

    def keyboard_present(self, nodes):
        return any(node.get("role") in ("key", "keyboard") and node.get("visible", True)
                   for node in nodes)

    def dismiss_if_present(self):
        nodes = self.tree()
        candidates = [node for node in nodes if node.get("visible", True) and
                      (node.get("accessibility_id") == "nav.dismissKeyboard" or
                       (node.get("role") == "button" and node.get("label") == "Done"))]
        if len(candidates) == 1:
            self.tap(candidates[0])

    def blur(self):
        until = monotonic() + 8
        while True:
            before = self.tree(app_only=False)
            done = [node for node in before if node.get("visible", True) and
                    node.get("enabled", True) and node.get("role") == "button"
                    and node.get("owner_app") == BUNDLE and
                    named("nav.dismissKeyboard", "Done")(node)]
            if len(done) == 1 and self.keyboard_present(before) and any(
                    password(node) and focused(node) for node in before):
                self.tap(done[0])
                break
            if monotonic() >= until:
                raise CheckFailed("Focused field, live keyboard and app Done were not jointly observable")
            sleep(0.4)
        until = monotonic() + 22
        while monotonic() < until:
            nodes = self.tree(app_only=False)
            secure = [node for node in nodes if password(node) and node.get("visible", True)]
            if len(secure) == 1 and not focused(secure[0]) and not self.keyboard_present(nodes):
                return
            sleep(0.4)
        raise CheckFailed("Done did not remove both keyboard and secure-field focus")

    def secure(self, name, secret, *, erase=0, check_blur=True):
        self.enter_secret(secret, erase=erase)
        self.redaction(name + "-focused", focus=True)
        if check_blur:
            self.stage(name + "-keyboard-dismiss", self.blur)
            self.redaction(name + "-unfocused", focus=False)

    def onboarding(self):
        self.button("onboard.next", "Get started")
        self.secure("master", self.master)
        self.button("onboard.next", "Continue", scroll=True)
        # Deliberate mismatch, then replace it with the original passphrase.
        self.enter_secret(self.wrong)
        self.find(named("onboard.mismatch", "Passwords do not match"), visible=False)
        self.find(lambda node: named("onboard.next", "Create encrypted vault")(node) and
                  not node.get("enabled", True), visible=False)
        self.secure("confirmation", self.master, erase=len(self.wrong))
        self.button("onboard.next", "Create encrypted vault", scroll=True)
        self.button("onboard.finish", "Continue", scroll=True)
        self.find(named("vault.empty", "Add credential"))

    def row(self, *, timeout=35):
        return self.find(lambda node: node.get("accessibility_id", "").startswith("vault.row.")
                         and node.get("role") in ("button", "cell", "group"), timeout=timeout)

    def detail(self, user):
        self.tap(self.row())
        self.find(lambda node: node.get("label") == TITLE)
        self.find(lambda node: user in (node.get("label"), node.get("value")))
        self.find(lambda node: "password is hidden" in node.get("label", "").casefold(), visible=False)

    def back(self):
        self.button("nav.back", "Go back", "Back")

    def create_and_edit(self):
        self.button("vault.create", "Add credential", first=True)
        self.plain("credential.title", "Title", TITLE)
        self.plain("credential.username", "Username", USER)
        self.secure("credential", self.login)
        self.button("credential.save", "Save")
        self.find(named("credential.edit", "Edit credential", "Edit"))
        self.back()
        self.detail(USER)
        self.button("credential.edit", "Edit credential", "Edit")
        self.plain("credential.username", "Username", ".updated", append=True)
        self.button("credential.save", "Save")
        self.find(lambda node: EDITED in (node.get("label"), node.get("value")))
        self.back()

    def assert_locked(self):
        self.find(named("unlock.submit", "Unlock vault", "Unlock"), visible=False)
        require(not any(node.get("label") == TITLE or
                        node.get("accessibility_id", "").startswith("vault.row.")
                        for node in self.tree()), "Credential data was available while locked")

    def unlock(self, *, wrong=False, evidence=False):
        if evidence:
            self.secure("unlock", self.master)
        else:
            self.enter_secret(self.wrong if wrong else self.master)
        self.button("unlock.submit", "Unlock vault", "Unlock", scroll=True)
        if wrong:
            self.find(named("unlock.error", "Incorrect master password. Check it and try again."))
            self.assert_locked()
        else:
            self.find(named("nav.lock", "Lock vault", "Lock"))

    def lock(self):
        self.button("nav.lock", "Lock vault", "Lock")
        self.assert_locked()

    def lock_and_recover(self):
        self.lock()
        self.button("unlock.forgot", "Forgot password?", "Forgot master password?")
        self.find(lambda node: RECOVERY in node.get("label", "") or
                  node.get("accessibility_id") == "unlock.recoveryInfo")
        self.button("dialog.close", "Close")
        self.unlock(wrong=True)
        self.unlock(evidence=True)
        self.detail(EDITED)
        self.back()

    def lifecycle(self, command):
        return self.call(command, {"id": BUNDLE})

    def terminated(self):
        previous = self.lifecycle("app.status")
        require(previous.get("running") is True, "Expected PassVault to be running")
        self.lifecycle("app.terminate")
        until = monotonic() + 30
        while monotonic() < until:
            status = self.lifecycle("app.status")
            if status.get("running") is False:
                return
            sleep(0.5)
        raise CheckFailed("PassVault was still running after termination")

    def cold_restart(self):
        self.terminated()
        self.stage("encrypted-room-database", self.check_database)
        self.lifecycle("app.launch")
        self.assert_locked()
        self.unlock()
        self.detail(EDITED)
        self.back()

    def check_database(self):
        database = self.args.database or (data_container(self.device["device_id"], BUNDLE)
                                          / "Library/Application Support/PassVault/passvault.db")
        if not database.is_file():
            raise Blocked("App-owned Room database file unavailable")
        for suffix in ("", "-wal", "-shm", "-journal"):
            file = database.with_name(database.name + suffix)
            if file.is_file():
                data = file.read_bytes()
                self.reject_leaks(data)
                require(all(item.encode() not in data for item in (TITLE, USER, EDITED)),
                        "Expected encrypted credential metadata found in database files")
        with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as connection:
            cols = connection.execute(
                "SELECT count(*) FROM credential_records WHERE typeof(summary_payload)='blob' "
                "AND length(summary_payload)>0 AND typeof(secret_payload)='blob' AND length(secret_payload)>0"
            ).fetchone()
            require(cols == (1,), "Expected one encrypted credential payload in Room")
            require(connection.execute("SELECT count(*) FROM vault_metadata").fetchone() == (1,),
                    "Expected one vault metadata row")
            cipher = connection.execute("PRAGMA cipher_version").fetchone()
            require(cipher is None, "Runner database probe did not use stock SQLite")

    def pick(self, name):
        if name not in self.args.picker:
            raise Blocked("Runner did not supply verified English Files picker selectors")
        for step in self.args.picker[name]:
            owners = set(step["owners"])
            self.tap(self.find(lambda node: node.get("owner_app") in owners and
                               node.get("label", "").casefold() == step["label"].casefold() and
                               (step.get("role") is None or node.get("role") == step["role"]),
                               app_only=False))

    def settings_backup(self, name):
        self.button("nav.settings", "Settings")
        self.button("backup." + name, "Export" if name == "export" else "Import", scroll=True)

    def delete(self):
        self.detail(EDITED)
        self.button("credential.delete", "Delete credential", "Delete")
        self.button("dialog.confirm", "Delete", "Delete credential")
        self.find(named("vault.empty", "Add credential"))
        require(not any(node.get("label") == TITLE or
                        node.get("accessibility_id", "").startswith("vault.row.")
                        for node in self.tree()), "Deleted credential remains in the vault")

    def backup_restore(self):
        self.settings_backup("export")
        self.secure("export-passphrase", self.backup, check_blur=False)
        self.dismiss_if_present()
        self.button("backup.pickDestination", "Save encrypted backup", scroll=True)
        self.pick("export")
        self.find(named("backup.success"), timeout=90)
        backup = self.args.backup_file
        if backup is None:
            documents = data_container(self.device["device_id"], BUNDLE) / "Documents"
            exports = list(documents.rglob("*.pvault"))
            if len(exports) != 1:
                raise Blocked("Expected one .pvault in the app-owned Documents export location")
            backup = exports[0]
        if not backup.is_file():
            raise Blocked("Exported .pvault file unavailable for byte inspection")
        content = backup.read_bytes()
        require(len(content) > 32 and content[:8] in (b"PVBACK\x02\x00", b"PVBACK\x03\x00"),
                "Exported backup has an invalid header or is truncated")
        self.reject_leaks(content)
        require(TITLE.encode() not in content and EDITED.encode() not in content,
                "Credential data visible in encrypted backup bytes")
        self.back()
        self.button("nav.vault", "Vault")
        self.delete()
        self.results["credential-delete"] = {"status": "pass"}
        self.settings_backup("import")
        self.button("backup.pickSource", "Choose encrypted backup")
        self.pick("import")
        self.enter_secret(self.wrong)
        self.dismiss_if_present()
        if any(named("backup.validate")(node) and node.get("enabled", True)
               for node in self.tree()):
            self.button("backup.validate")
        self.find(named("backup.error"), timeout=65)
        require(not any(node.get("accessibility_id") == "backup.restore" and node.get("enabled", True)
                        for node in self.tree()), "Wrong backup passphrase enabled restore")
        self.enter_secret(self.backup, erase=len(self.wrong))
        self.dismiss_if_present()
        if any(named("backup.validate")(node) and node.get("enabled", True)
               for node in self.tree()):
            self.button("backup.validate")
        self.find(named("backup.summary"), timeout=90)
        self.button("backup.restore", "Restore encrypted backup", scroll=True)
        self.button("dialog.confirm", "Restore backup", "Restore")
        self.assert_locked()
        self.unlock()
        self.detail(EDITED)
        self.back()

    def runner(self, operation, **params):
        if self.args.runner is None:
            raise Blocked("Runner-side simulator capability is unavailable")
        request = {"operation": operation, "bundle_id": BUNDLE,
                   "device_id": self.device["device_id"], **params}
        result = subprocess.run([str(self.args.runner)], input=json.dumps(request).encode(),
                                capture_output=True, check=False, timeout=100)
        self.reject_leaks(result.stdout + result.stderr)
        if result.returncode == 77:
            raise Blocked("Runner reports the requested simulator capability is unsupported")
        require(result.returncode == 0, "Runner-side operation failed")
        return json.loads(result.stdout)

    def upgrade(self):
        if not self.args.upgrade_app or not self.args.base_app:
            raise Blocked("Runner did not supply both trusted .app products")
        def info(product):
            with (product / "Info.plist").open("rb") as handle:
                return plistlib.load(handle)
        old, new = map(info, (self.args.base_app, self.args.upgrade_app))
        require(old["CFBundleIdentifier"] == new["CFBundleIdentifier"] == BUNDLE,
                "Upgrade must preserve bundle identity")
        require(version(old["CFBundleVersion"]) == OLD_BUILD and
                version(new["CFBundleVersion"]) > OLD_BUILD, "Upgrade build must be strictly newer")
        if self.args.upgrade_connection is None:
            raise Blocked("Upgrade requires a second UI Test Actions session mapped to the upgrade build")
        baseline = self.runner("installed-build")
        require(baseline["build"] == str(old["CFBundleVersion"]) and baseline.get("container_id"),
                "Installed baseline or container identity unavailable")
        self.terminated()
        self.ui.close_session()
        self.ui = self.resources.enter_context(
            LiveUI.open(self.args.upgrade_connection, self.args.upgrade_token_file, timeout=80)
        )
        require(self.call("device.info").get("device_id") == self.device.get("device_id"),
                "Upgrade session selected a different device")
        require(self.lifecycle("app.install")["installed"], "Upgrade installation was not verified")
        installed = self.runner("installed-build")
        require(installed["container_id"] == baseline["container_id"],
                "Upgrade did not preserve the app data container")
        require(installed["build"] == str(new["CFBundleVersion"]),
                "Installed build did not change")
        self.lifecycle("app.launch")
        self.assert_locked()
        self.unlock()
        self.detail(EDITED)
        self.back()

    def biometrics_and_keychain(self):
        self.button("nav.settings", "Settings")
        self.button("settings.security", "Security")
        availability = self.find(named("settings.biometric"), visible=False)
        if self.args.biometric == "unavailable":
            require(not availability.get("enabled", True), "Unavailable biometric control can be enabled")
            self.find(lambda node: node.get("label") in (
                "Biometric authentication is not available on this device.",
                "Set up biometrics in your device settings first."))
            self.back()
            self.lock()
            require(not any(node.get("accessibility_id") == "unlock.biometric"
                            and node.get("enabled", True) for node in self.tree()),
                    "Biometric unlock was offered without enrollment")
            self.unlock()
            self.results["keychain"] = {"status": "blocked", "reason": "Biometric policy unavailable; protected SecItem path unexercised"}
            return
        if self.args.biometric != "enrolled":
            raise Blocked("No explicit simulator biometric capability was supplied")
        require(availability.get("enabled", True), "Enrolled biometric switch unavailable")

        def stimulus(outcome):
            receipt = self.runner("biometric", outcome=outcome)
            require(receipt.get("delivered_to_pending_challenge") is True,
                    "Biometric stimulus did not target a pending challenge")
            require(receipt.get("outcome") == outcome, "Biometric stimulus returned an unexpected outcome")

        self.tap(availability)
        stimulus("match")
        self.find(lambda node: node.get("label", "").endswith("unlock is on"))
        self.terminated()
        self.lifecycle("app.launch")
        self.assert_locked()
        self.button("unlock.biometric", "Unlock with Face ID", "Unlock with Touch ID")
        stimulus("reject")
        self.assert_locked()
        self.find(lambda node: node.get("accessibility_id") == "unlock.biometric" and
                  node.get("enabled", True))
        self.button("unlock.biometric", "Unlock with Face ID", "Unlock with Touch ID")
        stimulus("match")
        self.detail(EDITED)
        self.back()
        self.button("nav.settings", "Settings")
        self.button("settings.security", "Security")
        self.button("settings.biometric")
        self.find(lambda node: node.get("label", "").endswith("unlock is off"))
        self.back()
        self.lock()
        require(not any(node.get("accessibility_id") == "unlock.biometric" and node.get("enabled", True)
                        for node in self.tree()), "Biometric UI remained enabled after disabling")
        self.unlock()
        receipt = self.runner("keychain-status")
        require(receipt.get("protected_add_read_delete") is True and
                receipt.get("data_exported") is False and receipt.get("securityd_build"),
                "Protected Keychain add/read/delete receipt incomplete")
        self.results["keychain"] = {"status": "pass"}

    def stage(self, name, callback):
        try:
            callback()
        except Blocked as error:
            self.results[name] = {"status": "blocked", "reason": str(error)}
        except CheckFailed as error:
            self.results[name] = {"status": "fail", "reason": str(error)}
        except (ClientError, OSError, ValueError, KeyError, TypeError, sqlite3.Error,
                subprocess.SubprocessError) as error:
            self.results[name] = {"status": "fail", "reason": type(error).__name__}
        else:
            self.results[name] = {"status": "pass"}
        return self.results[name]["status"] == "pass"

    def finalized_logs(self):
        if not self.args.logs_ready:
            self.logs()
            raise Blocked("Logs scanned while live; final session and runner diagnostics were not collected")
        self.ui.close_session()
        until = monotonic() + 45
        while not self.args.logs_ready.is_file():
            if monotonic() >= until:
                raise Blocked("Owning workflow did not confirm final diagnostic log collection")
            sleep(0.4)
        self.logs()

    def logs(self):
        if not self.args.log:
            raise Blocked("No session and runner diagnostic logs supplied for canary audit")
        for log in self.args.log:
            self.reject_leaks(log.read_bytes())
        require(self.frames_checked > 0, "No positive-control screenshot was checked")

    def run(self):
        self.results["sqlcipher"] = {"status": "fail", "reason": "Source pins bundled SQLite; no SQLCipher build or cipher_version gate"}
        baseline = self.stage("launch", lambda: self.lifecycle("app.launch"))
        onboarded = baseline and self.stage("onboarding-and-vault-creation", self.onboarding)
        created = onboarded and self.stage("credential-create-read-edit", self.create_and_edit)
        if created:
            unlocked = self.stage("lock-invalid-password-and-recovery-copy", self.lock_and_recover)
            restarted = unlocked and self.stage("cold-restart", self.cold_restart)
            if restarted:
                self.stage("same-container-upgrade", self.upgrade)
                # The optional upgrade can fail before or after relaunch; reestablish an unlocked state before the next case.
                self.stage("return-to-vault-after-upgrade", self.resume_vault)
                self.stage("biometric-simulator", self.biometrics_and_keychain)
                self.stage("return-to-vault-for-backup", self.resume_vault)
                self.stage("export-import-and-restore", self.backup_restore)
                if "credential-delete" not in self.results and self.stage("return-to-vault-for-delete", self.resume_vault):
                    self.stage("credential-delete", self.delete)
        for case in ("onboarding-and-vault-creation", "credential-create-read-edit", "master-focused",
                     "master-keyboard-dismiss", "master-unfocused", "confirmation-focused",
                     "confirmation-keyboard-dismiss", "confirmation-unfocused", "credential-focused",
                     "credential-keyboard-dismiss", "credential-unfocused",
                     "lock-invalid-password-and-recovery-copy", "unlock-focused", "unlock-unfocused",
                     "cold-restart", "encrypted-room-database", "same-container-upgrade",
                     "biometric-simulator", "keychain", "export-import-and-restore", "credential-delete"):
            self.results.setdefault(case, {"status": "blocked", "reason": "Required upstream state or capability was not established"})
        self.stage("canary-log-scan", self.finalized_logs)

    def resume_vault(self):
        if not self.lifecycle("app.status").get("running"):
            self.lifecycle("app.launch")
        nodes = self.tree()
        if any(named("unlock.submit", "Unlock vault", "Unlock")(node) for node in nodes):
            self.unlock()
        nodes = self.tree()
        for _ in range(4):
            nodes = self.tree()
            if any(node.get("accessibility_id", "").startswith("vault.row.") for node in nodes):
                return
            if any(named("nav.vault", "Vault")(node) for node in nodes):
                self.button("nav.vault", "Vault", first=True)
                self.row()
                return
            self.back()
        raise CheckFailed("Could not restore the main vault route")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--connection", required=True, type=Path)
    parser.add_argument("--token-file", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--ocr")
    parser.add_argument("--log", action="append", type=Path, default=[])
    parser.add_argument("--logs-ready", type=Path)
    parser.add_argument("--database", type=Path)
    parser.add_argument("--backup-file", type=Path)
    parser.add_argument("--picker-profile", type=Path)
    parser.add_argument("--runner", type=Path)
    parser.add_argument("--base-app", type=Path)
    parser.add_argument("--upgrade-app", type=Path)
    parser.add_argument("--upgrade-connection", type=Path)
    parser.add_argument("--upgrade-token-file", type=Path)
    parser.add_argument("--biometric", choices=("unknown", "unavailable", "enrolled"), default="unknown")
    args = parser.parse_args()
    if os.environ.get("GITHUB_ACTIONS") != "true" or not os.environ.get("GITHUB_RUN_ID"):
        parser.error("This draft is for a GitHub Actions simulator job")
    if os.environ.get("UI_TEST_IOS_SECURE_FIELD_IDS") != "":
        parser.error("Start the session and suite with UI_TEST_IOS_SECURE_FIELD_IDS set to the empty string")
    if args.logs_ready and args.logs_ready.exists():
        parser.error("The final-log receipt must be new for this run")
    if bool(args.upgrade_connection) != bool(args.upgrade_token_file):
        parser.error("Both upgrade session arguments are required together")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.picker = json.loads(args.picker_profile.read_text()) if args.picker_profile else {}
    try:
        with ExitStack() as resources:
            ui = resources.enter_context(LiveUI.open(args.connection, args.token_file, timeout=80))
            suite = Suite(ui, args, resources)
            suite.run()
            report = {"bundle_id": BUNDLE, "simulator_only": True,
                      "ocr_frames_checked": suite.frames_checked, "cases": suite.results}
    except LeakFound:
        report = {"status": "fail", "canary_detected": True}
    except (ClientError, CheckFailed, OSError, KeyError, TypeError, ValueError) as error:
        report = {"status": "fail", "bootstrap_error_type": type(error).__name__}
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    return int(not report.get("cases") or any(
        case["status"] != "pass" for case in report["cases"].values()
    ))


if __name__ == "__main__":
    raise SystemExit(main())
