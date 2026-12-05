# iOS-on-Linux Engineering Takeover — Live Engineering Checkpoint

**Updated:** 2026-12-05T12:46:00Z  
**Execution Policy:** **GitHub Actions Only** (standard free GitHub-hosted runners exclusively — `ubuntu-24.04`, `ubuntu-24.04-arm`, and `xcode-27` only where unavoidable; zero local builds/tests/simulators/containers/benchmarks; zero paid runners; zero self-hosted runners).  
**Watchdog:** `scheduled-task:4f7b3f44-2f65-446a-b557-039931a38779` (`Hourly iOS-on-Linux Engineering Watchdog`, enabled).

---

## 1. Maintained Forks, Automated Upstream Sync & Self-Hosted Runner Elimination

| Fork | Head | Status | Verified Actions Runs |
|---|---|---|---|
| `ios-linux/xtool` | `109278c` | Automated upstream sync PR + CI verified; `ubuntu-on-macos` self-hosted runner **100% eliminated** (replaced with free `ubuntu-24.04` + `ubuntu-24.04-arm`); Linux SDK validation fixed in `XcodeTests.swift`. | Sync PR: [`47497034732`](https://github.com/ios-linux/xtool/actions/runs/47497034732) · Integration (`--no-sdk`): [`47499036995`](https://github.com/ios-linux/xtool/actions/runs/47499036995) · Full SDK-backed Bats on `ubuntu-24.04` + `ubuntu-24.04-arm`: [`47499041493`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47499041493) (**PASSED**) |
| `ios-linux/x86sim` | `4b9051b7` | Automated upstream sync PR + CI verified; merged all 4 engineering feature branches + `mdns.rs` `REMOVE+ADD` TXT update fix; Linux-cross-compiled arm64 `libsimax.dylib` (`a820ed10...`); published repo-owned OCI AppImage to `ghcr.io/ios-linux/qualification-x86sim-ci:main` with all 5 component caches warm (~4–5 min rebuilds!). | Sync PR: [`47497064634`](https://github.com/ios-linux/x86sim/actions/runs/47497064634) · `libsimax.dylib` Linux cross-compile: [`47502160778`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47502160778) · `x86sim` CI (`4b9051b7`): [`47517162201`](https://github.com/ios-linux/x86sim/actions/runs/47517162201) (**PASSED**) · CI AppImage publish: [`47503923214`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47503923214) & [`47517166810`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47517166810) (**PASSED**) |
| `ios-linux/metal2vulkan` | Arm A `7df0bee47` · Arm B `761d9106f` | Forked `x86sim/metal2vulkan`; Arm A adds directional imported copy & timestamp query telemetry; Arm B adds safe full-subresource clear copy-in elision + batched contiguous timestamp query reads (both passed CI & AppImage builds; preserved on feature branches pending further FPS optimization). | Arm A CI: [`47505649332`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47505649332) (**PASSED**) · Arm B CI: [`47505653746`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47505653746) (**PASSED**) · AppImages: [`47510377435`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47510377435) & [`47510381678`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47510381678) (**PASSED**) |

---

## 2. Merged `ios-linux/x86sim` Source Upgrades — Live Hosted Qualification Results

### A. Native Accessibility (AX) Performance (45.6× p95 Reduction)
- **Hosted A/B (`X86SIM_OCR=0`, [`47497023438`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47497023438)):**
  - Fresh AX p50: `238.2 ms → 71.15 ms` (**3.3× faster**, beats `<100 ms` target)
  - Fresh AX p95: `4,865.2 ms → 106.7 ms` (**45.6× faster**, beats `<250 ms` target)
  - Fresh AX max: `5,628.2 ms → 184.6 ms` (**30.5× faster**)
- **Merged `--no-ocr` + `X86SIM_AX_TIMING=1` (`47514646438`, `Qualify (local)`):** **PASSED** — verified `ocr=0ms` and per-endpoint stderr timing breakdowns.

### B. Unfocused + Focused Secure Field Redaction (SwiftUI & UIKit, `UI_TEST_IOS_SECURE_FIELD_IDS=""`)
- **Synthetic Probe (`47514646438`, `Qualify (local)` — **PASSED**):**
  - Linux-cross-compiled `libsimax.dylib` emitted `role: "securefield"` with **`value: null`** for both SwiftUI `SecureField` and UIKit `UITextField(isSecureTextEntry=true)` across **all 3 states** (`uikit-focused`, `swiftui-focused`, and **unfocused**), while keeping plain `TextField` readable (`"VisibleProbe2468"`).
  - Verified across `snapshot --json`, `ax-inspect`, `ax-refs.json`, and **493** scanned host/guest log files (**0** canary fragments leaked).
- **Real Production Password Manager (`PassVault`, [`47510871472`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47510871472) & [`47517175571`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47517175571)):**
  - Verified **`value: null` + `0` plaintext canary occurrences** on `onboard.password` (`role: "securefield"`) in **both** `master-passphrase-focused` (`focused: true`) and `master-passphrase-blurred` (`focused: false`).

### C. Fast `recordVideo` Software Encoding (`libx264`)
- **Verified (`47514646438`, `Qualify (local)` — **PASSED**):**
  - `-c:v libx264 -preset superfast -threads 2 -tune zerolatency` achieved **`28.90 FPS` wall-clock** (`300/300` decoded frames in `10.38 s` for `10.0 s` video) at only **`32%` of one CPU core** (`~8%` of a 4-vCPU runner; down from saturating all 4 cores).

### D. Multi-Device Bonjour Discovery Fabric (`x86sim ctl mdnsbroker`) & MultipeerConnectivity
- **Same-Host Dual-Device (`47517779849`, `Qualify (same-host)` on `4b9051b7` — **PASSED**):**
  - Authenticated broker (`wrong_token_rejected: true`, `valid_token_received_service` verified).
  - Bidirectional `NSNetService` + `NWBrowser` discovery (`phase=init`).
  - Bidirectional live `NSNetService.setTXTRecord` (`UPDATE_RECORD reg_index=0xffffffff`, `err=0`) with `REMOVE+ADD` (`F_MORE_COMING` + `F_ADD`) propagated `phase=init → phase=updated` both ways!
  - Full encrypted `MultipeerConnectivity` (`.required`) handshake & payload exchange: `dev-a` received `ping-...`, `dev-b` received `pong-...`.
- **Cross-Runner WireGuard (2 Separate Ubuntu VMs, `10.204.0.1` ↔ `10.204.0.2`, `47517779849`):**
  - **PASSED** bidirectional cross-VM Bonjour discovery (`phase=init`), live bidirectional cross-VM `UPDATE_RECORD` TXT mutation (`phase=updated` observed by `NWBrowser` on both VMs!), and `_x86sim-mc._tcp` Multipeer service discovery & resolution across VMs in `1 s` (`12:22:34 → 12:22:35`).
  - **Root-caused boundary:** `MCSession` DTLS/ICE disconnected (`MC_ERROR:disconnected`) across the `IFF_POINTOPOINT` WireGuard interface because `MCSession` exchanges `eth0` ICE UDP candidates instead of WireGuard L3 candidates.

---

## 3. Graphics, Soak, Multi-Device Scaling & Paired `mtlvk` A/B Benchmarks

| Benchmark | Run | x86Sim / Config | Key Measured Results | Verdict |
|---|---|---|---|---|
| **9-Cell Empirical Mesa Matrix** | [`47496774583`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47496774583), [`47496777936`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47496777936) | `v0.11.0`, `LP_NUM_THREADS` × `MTLVK_VRAM_TARGETS` | Best single-device cell: `LP=unset` + `MTLVK_VRAM_TARGETS=default` (`21.42 Hz` Compose, `16.67 ms` p50, `22.72 Hz` SIMFB). `MTLVK_VRAM_TARGETS=0` regressed to `10.53 Hz` (`158.6 GB` over-copy). | **Completed** |
| **30-Min Active Compose Soak (`v0.11.0`)** | [`47504529387`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47504529387) | `v0.11.0`, `LP=unset`, 1,800s active | **0–5m:** `25.95 FPS` · **10–15m:** `32.77 FPS` · **25–30m:** `25.12 FPS` (`-0.83 FPS` drift) · `46,630` Compose frames (`23.53 Hz`, `16.67 ms` p50) · Compose mem `626.7 → 436.2 MB`, `mtlvk` RSS `705.4` med / `836.9 MiB` peak · **0 OOMs, 0 crashes, 0 faults**. | **PASSED (100%)** |
| **30-Min Active Compose Soak (`main` `ed085f4b`)** | [`47511432260`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47511432260) | `ios-linux/x86sim:main`, `LP=unset`, 1,800s | Hit **2 Mesa `llvmpipe` NULL-deref segfaults** (`segfault at 0`) at `t≈5m` (`[1196.77s]` & `[1209.55s]`), restarting `mtlvk` and terminating Compose. Preserved honestly as an upstream `main`/`metal2vulkan` stability regression vs `v0.11.0`. | **Failed (Real Regression)** |
| **6-Device Concurrent Compose (`main`)** | [`47511436693`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47511436693) | `ios-linux/x86sim:main`, 6 devices, `LP=1`, 150s | **ALL 6 simultaneous Compose iOS 27.2 simulators passed** `+0s/+75s/+150s` AX, non-blank screenshots, PID stability, CSV growth, completion markers, **0 OOMs, 0 crashes, 0 faults** on one 4-vCPU 16 GB runner! `homed` `0.1%` CPU, `rapportd` `0.0%` CPU, `mtlvk` `46.0%` med CPU / `1,710 MiB` peak RSS, 6-device Compose `3,830 MiB` peak RSS. | **PASSED (100%)** |
| **3-Device Concurrent Compose (`main`)** | [`47511436693`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47511436693) | `ios-linux/x86sim:main`, 3 devices, `LP=1` & `LP=2` | Passed all `+0s/+75s/+150s` AX/screenshots/PIDs/markers/0 faults (`LP=2`: `compose-1` climbed `3.84 → 5.30 FPS` +38%, `compose-3` `1.50 → 2.62 FPS` +75%, SpringBoard peak CPU `73.9% → 21.7%` vs `v0.11.0`); only slow devices (`~1 FPS`) missed an animation-cycle row between 75s checkpoints. | **Partial (All 3 Healthy)** |
| **Paired Same-Runner `mtlvk` A/B (`ABBA`)** | [`47517171253`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47517171253) (plus Arm A telemetry [`47510926856`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47510926856), [`47514641926`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47514641926)) | Arm A (`7df0bee47`) vs Arm B (`761d9106f`), Xeon 6975P-C | Clean back-to-back legs **Leg 3 (Arm B)** vs **Leg 4 (Arm A)**: Arm B elided **`1,865` full-clear copy-ins** (`-7.95%` copy-in bytes/SIMFB frame: `10.51` vs `11.42 MB/frame`, pixel-identical `start.png` screenshots, 0 faults) and coalesced `2.2%` of timestamp queries (`0.9781` vs `1.0000` calls/pair). However, `simfb_hz` was `12.22 Hz` (Leg 3 B) vs `21.73 Hz` (Leg 4 A), and Leg 1 (A) hit 1 `llvmpipe` `segfault at 0`. **Decision:** Keep Arm A/B on `ios-linux/metal2vulkan` feature branches; do not merge Arm B to `x86sim:main` without resolving the remaining 92% non-full-clear copy-in traffic and upstream `llvmpipe` segfault. | **Measured Honestly (No Premature Merge)** |

---

## 4. Real Production iOS / KMP / Compose Application Qualification

| # | Application (Pinned Commit) | macOS `xcode-27` Build | Pure-Ubuntu `xcross` Feasibility Trial | Ubuntu `x86Sim` Native AX Qualification (`ios-linux/x86sim:main`) |
|---|---|---|---|---|
| 1 | **Parlor** (`parlor-game/parlor` @ `719926cb`, Kotlin 2.4.10) | **PASSED** (`47513916892`) | **Compiled all KMP/Compose modules + 40+ konan caches** all the way to final `ld64.lld` link (`47510863355`); blocked only by missing Swift runtime link flags (`-L.../usr/lib/swift -lswiftCore -lswiftFoundation`) for `whyoleg/cryptography` `DwcHmac.swift.o`. | **100% PASSED** ([`47513916892`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47513916892)) — all 8 checkpoints & 8 non-blank screenshots (Last Light pass-and-play + player entry + Whodunit room code entry), `22.8s` launch-to-AX, `36.7s` journey, `660 MiB` peak RSS, 0 crashes/faults! |
| 2 | **Veyra** (`Apdelrahman1911/veyra` @ `6d0e26f4`, Kotlin 2.4.20, Compose + Room + SQLite) | **PASSED** (`47513922059`) | **15/15 STAGES PASSED ON PURE `ubuntu-24.04` WITH ZERO macOS!** ([`47507512619`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47507512619)) — produced verified Mach-O `arm64` `iossimulator` `Veyra.app` (`SDK 27.2`) via `xcross 2.1.3` + `-adhoc_codesign` patch. | **100% PASSED** ([`47513922059`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47513922059)) — all 7 checkpoints & non-blank screenshots (Home, create `"QA Offline Playlist"`, detail/empty state, Search → Podcasts, Library, reopen persisted Room/SQLite playlist), `836 MiB` peak RSS, 0 crashes/faults! |
| 3 | **PassVault** (`passvault-app/passvault` @ `476a0b6c`, Kotlin 2.4.21, SQLCipher) | **PASSED** (`47517175571`) | Gradle `BUILD SUCCESSFUL` (`1m39s`, `47510871472`) on Ubuntu with Kotlin `2.4.21` digests; stock Kotlin/Native skipped `:shared` KLIB on `linuxX64` due to Apple cinterop. | **Partial (Security Proven, 0 Faults)** ([`47510871472`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47510871472), [`47517175571`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47517175571)) — launched in `22.5s`, passed **`master-passphrase-focused`** (`focused: true`, `value: null`, `0` canary leaks) AND **`master-passphrase-blurred`** (`focused: false`, `value: null`, `0` canary leaks) on `onboard.password` (`role: "securefield"`), `crash_fault_check: passed`; remaining vault creation/lock steps hit keyboard-dismiss / slide-ref timing. |
| 4 | **Kira** (`kira-ai/kira` @ `0184323f`, Kotlin 2.4.21, SQLite3MC) | **PASSED** (`47517870556`, `_sqlite3_open_v2` & `sqlite3mc.o` link-map verified) | Gradle `BUILD SUCCESSFUL` (`1m58s`, `47510880057`) on Ubuntu (compiled `core:net` iosMain); stock Kotlin/Native skipped `:app:shared` KLIB due to Apple cinterop. | **Partial (UI & Theme Toggle Proven, 0 Faults)** ([`47510880057`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47510880057), [`47517870556`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47517870556)) — launched in `25–28s`, verified all 4 tabs (`Chats`, `Memory`, `Agents`, `Inbox`), tab navigation, `More options`, and **live Dark → Light Mode toggle** (visually confirmed in `47510880057/0093-failure.png`!), `crash_fault_check: passed`. **Platform finding:** surfaced iOS Keychain unavailable/locked banner (handled gracefully by Kira); reopening `More options` menu after theme switch did not expose `Dark mode` label. |
| 5 | **NativeCmpKit** (`Apdelrahman1911/NativeCmpKit` @ `8e12f50c`) | **PASSED** (`47513927401`) | Gradle `BUILD SUCCESSFUL` (207 tasks, `47504753066`); stock Kotlin/Native skipped iOS simulator KLIB on `linuxX64` due to `nskeyvalueobserving` Obj-C cinterop. | **Partial (Compose Typing & Native Sheet Proven, 0 Faults)** ([`47513927401`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47513927401)) — launched in `21.0s`, typed `"Adaptive Bottom Sheet"` via Compose's hidden `ComposeTextInputView`, opened demo (`Sheet dismissals: 0`), tapped `Show Bottom Sheet` and visually presented native iOS sheet (`Close`, `Item 0..4`). **Platform finding:** surfaced real `simax` bug where presenting a native `UISheetPresentationController` over Compose causes `front` to report `com.apple.springboard`. |
| 6 | **KMP POS** (`ukkera/kmp-apps`, `apps/pos`) | **Not Accessed (Private Repo)** | **Blocked by Confidentiality Policy** | `ukkera/kmp-apps` is private; per strict confidentiality rules it was never accessed, cloned, or exposed to public repositories/artifacts. Requires explicit user authorization in a private repo/runner. |

---

## 5. Security & Ephemeral Artifact Hygiene

- Ephemeral private GHCR component package `ghcr.io/ios-linux/qualification-components-47496588984` deleted via [`47521316760`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47521316760) (`completed: success`) and verified absent (`HTTP 404 Package not found`).
- Actions secret `QUALIFICATION_COMPONENT_AGE_IDENTITY` and repository variable `QUALIFICATION_COMPONENT_REGISTRY_REF` deleted (`gh secret list` and `gh variable list` both confirmed empty).
- Zero secrets, tokens, private keys, Apple proprietary binaries/SDKs, or private production code were committed, logged, or published into public repositories, caches, or artifacts.
