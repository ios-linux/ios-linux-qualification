# iOS-on-Linux Engineering Takeover — Live Checkpoint

**Updated:** 2026-12-05T08:45:00Z  
**Execution Policy:** **GitHub Actions Only** (standard free GitHub-hosted runners exclusively; zero local builds/tests/simulators/containers/benchmarks; zero paid runners; zero self-hosted runners).  
**Watchdog:** `scheduled-task:4f7b3f44-2f65-446a-b557-039931a38779` (`Hourly iOS-on-Linux Engineering Watchdog`, enabled, 60m interval).

---

## 1. Completed & Verified Milestones

### A. Maintained Forks & Automated Upstream Synchronization (End-to-End Verified)
- **`ios-linux/xtool`** (fork of `xtool-org/xtool`, MIT, base `27c3022a2c029a18c3ce25915b4233caf823d6a0`):
  - `default_workflow_permissions: read`, `can_approve_pull_request_reviews: true`, strict top-level `permissions: {}` with least-privilege per-job permissions.
  - **E2E Automated Sync PR + CI Validation Verified:** Run [`47497034732`](https://github.com/ios-linux/xtool/actions/runs/47497034732) (`sync`: PASS, `compatibility-check`: PASS) auto-opened PR [`ios-linux/xtool#1`](https://github.com/ios-linux/xtool/pull/1) (`upstream-sync` label), ran Linux Docker `swift build && swift test`, and posted automated pass comment [`issuecomment-7434738403`](https://github.com/ios-linux/xtool/pull/1#issuecomment-7434738403). Temp verification PR/branches cleaned up.
- **`ios-linux/x86sim`** (fork of `x86sim/x86sim`, GPL-3.0, base `a3de699718c87d5d4dfd566b34b7de32f3f148cd`):
  - `default_workflow_permissions: read`, `can_approve_pull_request_reviews: true`.
  - **E2E Automated Sync PR + CI Validation Verified:** Run [`47497064634`](https://github.com/ios-linux/x86sim/actions/runs/47497064634) (`sync`: PASS, `compatibility-check`: PASS) auto-opened PR [`ios-linux/x86sim#1`](https://github.com/ios-linux/x86sim/pull/1) (`upstream-sync` label), ran `cargo test --lib`, and posted automated pass comment [`issuecomment-7434681356`](https://github.com/ios-linux/x86sim/pull/1#issuecomment-7434681356). Temp verification PR/branches cleaned up; least-privilege `upstream-sync.yml` staged on `chore/upstream-sync-least-privilege` pending completion of cold Darling cache build [`47495934450`](https://github.com/ios-linux/x86sim/actions/runs/47495934450).

### B. Elimination of Upstream `ubuntu-on-macos` Self-Hosted Runner Dependency (End-to-End Verified!)
- Audited both forks: the ONLY self-hosted runner dependency was `ios-linux/xtool/.github/workflows/integration.yml` (`runs-on: ubuntu-on-macos`, `xtool-org/mac-actions-runner`). All `ios-linux/x86sim` workflows already use standard `ubuntu-24.04`.
- **Public PR & Push CI (`ios-linux/xtool` @ `109278c`):**
  - Replaced `runs-on: ubuntu-on-macos` with standard free GitHub-hosted `ubuntu-24.04` (x86_64) + `ubuntu-24.04-arm` (aarch64) matrix running `./integration-tests/run.sh --no-sdk` (builds `xtool`, runs `swift test`, Bats version test, and `xtool new --skip-setup` scaffolding with zero Apple inputs).
  - Updated `Tests/XToolTests/XcodeTests.swift` so Linux validates the SDK/Swift-lib layout `xtool` actually consumes instead of macOS `usr/bin/swift`.
  - Verified green on `main`: `Integration` ([`47499036995`](https://github.com/ios-linux/xtool/actions/runs/47499036995)), `build.yml` ([`47499037062`](https://github.com/ios-linux/xtool/actions/runs/47499037062)), `swiftlint.yml` ([`47499037009`](https://github.com/ios-linux/xtool/actions/runs/47499037009)).
- **Full SDK-Backed Bats Integration on Standard Free Hosted Runners (`ios-linux/ios-linux-qualification`):**
  - Added Linux ARM64 pinned `age` (`v1.4.0`, SHA-256 verified) to `scripts/setup/qualification-age.sh`, added `sdk_only` mode to `private-xcode-registry-handoff.yml`, and created `.github/workflows/xtool-integration-hosted.yml`.
  - **Run [`47499041493`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47499041493): PASSED on BOTH `ubuntu-24.04-arm` (aarch64) AND `ubuntu-24.04` (x86_64)** — full `swift build`, `swift test`, `xtool sdk install --slim`, and ALL 3 Bats tests (`can run xtool`, `can build a fresh app` + `xtool dev build` + `llvm-objdump LC_BUILD_VERSION platform ios`, `slim sdk cannot be updated`) with encrypted ephemeral private GHCR handoff and zero self-hosted runners!

### C. Native Accessibility (AX) Performance Breakthrough (45.6x p95 Reduction!)
- **Root Cause Proven (Sol 2 + Astra 2):** Unnecessary CPU OCR (`ocr::augment`) was running inside `x86sim snapshot` (~3.92 s per call) even though `ios_x86sim.py` discarded all OCR nodes!
- **Verified Hosted A/B (`X86SIM_OCR=0`, Run [`47497023438`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47497023438), 30 fresh samples across runners 3 & 4):**
  - **Fresh AX snapshot p50:** `238.2 ms` → **`71.15 ms`** (**3.3x faster; meets <100 ms target!**)
  - **Fresh AX snapshot p95:** `4,865.2 ms` → **`106.7 ms`** (**45.6x faster; meets <250 ms target!**)
  - **Fresh AX snapshot max:** `5,628.2 ms` (8,036 ms idle) → **`184.6 ms`** (**30.5x faster!**)
  - **Tap-to-verified:** `2,203 ms` → **`889.0 ms`** (runner 3).
  - Note: Runner 1 on `v0.11.0` hit a 6.0 s `EmojiPosterExtension` + SpringBoard stall (confirming need for our `feat/ax-diagnostics-and-fast-path` + `ios-linux/x86sim` HEAD).
  - Remote WireGuard HTTPS run [`47497020226`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47497020226): post-click snapshot dropped from `4,072 ms` → **`819.07 ms`** (5x faster); click #2 under opt-in `DIRECT_TAP=1` missed counter 2; hardened `private-x86sim-client.py` to persist incremental per-click traces and reverted default `DIRECT_TAP=0` for clean 5-click A/B rerun.

### D. Empirical Mesa Thread-Count & `MTLVK_VRAM_TARGETS=0` Matrix (9 Cells Completed!)
- Runs [`47496774583`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47496774583) (7 cells, `MTLVK_VRAM_TARGETS=default`) and [`47496777936`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47496777936) (2 cells, `MTLVK_VRAM_TARGETS=0`):
  - **Best single-device Compose cell:** `LP_NUM_THREADS=unset` (4 workers) + `MTLVK_VRAM_TARGETS=default` → **21.42 Hz Compose**, **16.67 ms p50** (60 Hz), **187.08 ms p95**, **22.72 Hz SIMFB**, **84.4% median CPU**, 0 crashes, 0 `dmesg` renderer faults.
  - **`MTLVK_VRAM_TARGETS=0` empirically disproven as speedup on `llvmpipe`:** dropped to **10.53 Hz** (vs 21.42 Hz default) and increased imported over-copy to 158.60 GB.
  - **Key root causes identified (Astra 1):**
    1. `v0.11.0` suffers `homed` Mach-port retry CPU burn (~1 core); `ios-linux/x86sim:main` already contains `rapportd` fix (`7092f3f7`), 2.2x faster Mach traps (`47cf7214`), 180x faster `sysctl` (`a038d31a`).
    2. `metal2vulkan-runtime` `over.rs` performed 59.44 GB (~396 MB/s) of logical imported buffer-to-image/image-to-buffer copies (next optimization target: elide leading copy-in on proven full-subresource clear).
    3. `complete.rs` per-CB timestamp query loop accrued 16.97 s cumulative handler-entry wait (next optimization target: batch adjacent query-pool timestamp reads).

---

## 2. Source-Level Feature Branches Pushed to `ios-linux/x86sim` (Astra-Reviewed)

| Branch | Head | Scope | CI Verification Run |
|---|---|---|---|
| `feat/ax-diagnostics-and-fast-path` | `1bac7241` | `--no-ocr` CLI+MCP flag (preserving canvas normalization), whole-request `ask_fg` deadline + queued reply drain, `X86SIM_AX_TIMING=1` per-endpoint stderr timings, race-free per-PID `save_refs`, `securefield` target/field matching, skip unneeded `ax::last` reads | [`47500208171`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47500208171) |
| `feat/simax-unfocused-secure-fields` | `a2e2484e` | `simax_input_privacy(e, t)` before value reads (`simax.m`, `simax_actions.m`, `simax_controls.m`, `simax_unity.m`), high-IoU (>0.5) SwiftUI `SecureField` vs `TextField` classification, DOM `<input type=password>` redaction, `axact.rs` full redaction across web/focus-loss/errors | [`47500211937`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47500211937) (includes Linux `clang+lld` arm64 `libsimax.dylib` cross-compile!) |
| `feat/mdns-discovery-fabric` | `5d57bd0a` | Pure-Rust opt-in authenticated `x86sim ctl mdnsbroker` + `mdnsresponder` TCP peer sync (`X86SIM_MDNS_BROKER`/`TOKEN`/`ADVERTISE_IP`/`NODE`), `UPDATE_RECORD` primary TXT + TTL sync, bounded lock-free `Conn` writer queue, epoch-ordered reconnect, local negative `QueryRecord`, unit tests | [`47500215734`](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47500215734) (initial) + dispatch `5d57bd0a` after 08:55 UTC reset |
| `feat/record-video-fast-encode` | pushed | `simctl.rs` software `libx264` `-preset superfast -tune zerolatency -threads 2` + opt-in `X86SIM_RECORD_VFR=1` duplicate-frame elimination; `action.yml` hardened `cache: false` + private-repo guard | Dispatch after 08:55 UTC reset |

---

## 3. Ready Workflows Committed to `ios-linux/ios-linux-qualification` (`main` @ `bc5f5f8`)

- `.github/workflows/compose-soak-30m.yml` + `scripts/qualification/x86sim-compose-qualification.sh` + updated `fixtures/compose/{GraphicsDashboard.swift,ComposeHost.swift,ComposeGraphicsProbe.kt}` (1800s active soak, 10s periodic flush, per-service CPU/RSS, 0m/15m/30m AX+screenshot+fault checkpoints, `v0.11.0` or `ios-linux-ci` AppImage selector).
- `.github/workflows/compose-multi-device.yml` (3 devices × 1 & 2 Mesa threads, 6 devices × 1 thread).
- `.github/workflows/qualify-production-apps.yml` + `scripts/qualification/qualify-production-app.py` (Parlor #1 @ `719926cb`, NativeCmpKit #2 @ `8e12f50c` — macOS build + Ubuntu x86Sim guest qualification + parallel non-blocking Ubuntu `xcross` feasibility lane).
- `.github/workflows/x86sim-branch-verify.yml` (Rust unit tests + Linux arm64 `libsimax.dylib` cross-compile verification).

---

## 4. Ephemeral Private GHCR Component Handoff State
- Active staged package: `ghcr.io/ios-linux/qualification-components-47496588984@sha256:af5d5dcdf362e7704de05a871bb612e913d1a293043599e597e6dee10d8e71a4` (needed for Parlor/NativeCmpKit, 30m soak, and `libsimax.dylib` cross-compile; **MUST delete secret, variable, and GHCR package + verify HTTP 404** once active consumers complete receipt!).

---

## 5. Immediate Next Actions (After 08:55:06 UTC GitHub API Rate-Limit Reset)
1. Check `47500208171`, `47500211937` (including Linux-built `libsimax.dylib`!), `47500215734`, and `ios-linux/x86sim` cold Darling cache build `47495934450`.
2. Dispatch:
   - `x86sim-branch-verify.yml` on `feat/mdns-discovery-fabric` (`5d57bd0a`) and `feat/record-video-fast-encode`.
   - `qualify-production-apps.yml` (`app=parlor`, `run_linux_xcross_trial=true`).
   - `linux-x86sim-runtime.yml` (`ui_latency=private-remote`) for clean 5-click + 15-inspect WireGuard A/B.
   - `compose-soak-30m.yml` (30-min active single-device Compose soak — on `ios-linux-ci` AppImage if `47495934450` is done, plus `compose-multi-device.yml` for 3 & 6 concurrent Compose!).
3. Once `47495934450` completes its Darling cache save: merge our 4 reviewed `x86sim` branches + `chore/upstream-sync-least-privilege` into `ios-linux/x86sim:main`, build a fast cached AppImage (~5 min), and run head-to-head A/B benchmarks + focused/unfocused secure-field qualification + same-host & cross-runner Bonjour/Multipeer qualification!
