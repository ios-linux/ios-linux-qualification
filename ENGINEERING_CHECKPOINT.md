# iOS on Linux Engineering Execution Checkpoint

Last updated: `2026-12-05T07:52:00Z`

## Governance & Active Policies

- **Primary Mandate:** `/root/.t3/userdata/attachments/33491219-157f-4313-b184-32b54d03bfca-3f03db68-42f3-4022-a5f5-e0df643e9652-txt.txt`
- **Handoff Baseline:** `ios-linux/ios-linux-qualification@d612a3e3875ae5f1eb3efe222b696244b5a649fa` (`HANDOFF.md`)
- **Execution Boundary:** All builds, simulator runs, recordings, benchmarks, and qualifications run exclusively on standard GitHub-hosted Actions runners (public repos for public/synthetic work; no local builds or paid runners).
- **Mandatory Non-Blocking Policy (Section 23):** Active. Individual blockers are documented in GitHub Issues and never halt unrelated engineering work.
- **Mandatory Hourly Watchdog (Section 24):**
  - **ID:** `scheduled-task:4f7b3f44-2f65-446a-b557-039931a38779`
  - **Title:** `Hourly iOS-on-Linux Engineering Watchdog`
  - **Frequency:** Every 1 hour (`everyMs: 3600000`)
  - **Status:** `enabled: true` (bound to thread `33491219-157f-4313-b184-32b54d03bfca`, next run `2026-12-05T08:43:42.737Z`)

## Maintained Repositories & Verified Commits

| Repository | Upstream | Branch | Latest Verified SHA | Role |
|---|---|---|---|---|
| `ios-linux/ios-linux-qualification` | N/A (canonical) | `main` | `d612a3e3875ae5f1eb3efe222b696244b5a649fa` | Consolidated evidence, benchmarks, qualification workflows |
| `ios-linux/xtool` | `xtool-org/xtool` (fork) | `main` | `202779a` (upstream base `27c3022a2c029a18c3ce25915b4233caf823d6a0`) | Maintained xtool improvements + automated daily/manual upstream sync PR workflow |
| `ios-linux/x86sim` | `x86sim/x86sim` (fork) | `main` | `0e7f4d18` (upstream base `a3de699718c87d5d4dfd566b34b7de32f3f148cd`) | Maintained x86Sim improvements + automated daily/manual upstream sync PR workflow |

### Local Clones

- Qualification repo: `/root/.t3/scratch/2026-12-04-make-a-new-folder-in-4d03bfca/cross-mac`
- Maintained xtool fork: `/root/.t3/scratch/2026-12-04-make-a-new-folder-in-4d03bfca/repos/xtool`
- Maintained x86Sim fork: `/root/.t3/scratch/2026-12-04-make-a-new-folder-in-4d03bfca/repos/x86sim`

## Active Agent Collaboration Roster

Concurrency limits: 1 primary + max 2 Astra 6.2 High + max 4 Sol 6.2 Extra High.

| Role | Model / Effort | Task | Status |
|---|---|---|---|
| Primary | Gemini 4 Neon (High) | Fork setup, source-level architecture/investigation, fixes, integration, verification | Active |
| Astra #1 | `gpt-6.2-astra` (`high`) | Deep source review: Compose graphics pipeline toward 60 FPS, Metal2Vulkan, SIMFB, llvmpipe/renderer faults | Running |
| Astra #2 | `gpt-6.2-astra` (`high`) | Deep source review: Native AX p95 spikes, 9.551s remote latency, unfocused secure fields in `simax.m`, Bonjour/mDNS/Multipeer in `mdns.rs` | Running |
| Sol #1 | `gpt-6.2-sol` (`xhigh`) | Verify fork `upstream-sync.yml` + `ci.yml` cache-warming runs; design Mesa thread-count (1,2,3,4,6,8,default) & 30-min Compose soak workflows | Running |
| Sol #2 | `gpt-6.2-sol` (`xhigh`) | Artifact forensics on run `47404131830` (9.551s remote) and runs `47337863829`/`47325575337` (AX spikes); read-only production repo inventory | Running |
| Sol #3 | `gpt-6.2-sol` (`xhigh`) | Available for parallel CI experiment dispatch | Standby |
| Sol #4 | `gpt-6.2-sol` (`xhigh`) | Available for parallel CI experiment dispatch | Standby |

## Completed Tasks (This Phase)

1. Created persistent hourly watchdog `scheduled-task:4f7b3f44-2f65-446a-b557-039931a38779` (removed stale disabled 30m task).
2. Created proper GitHub forks `ios-linux/xtool` and `ios-linux/x86sim` preserving full git history, tags, licenses, and attribution.
3. Implemented conflict-aware automated upstream synchronization (`upstream-sync.yml`, `.github/scripts/upstream-sync.py`, `FORK_MAINTENANCE.md`, `.github/upstream-sync-state.json`) on both forks and dispatched live verification runs.
4. Triggered initial `ci.yml` build on `ios-linux/x86sim` (`0e7f4d18`) to warm all 5 component caches (`darling`, `arm64jit`, `mtlvk`, `launcher`, `lavapipe`) and build a fresh AppImage incorporating major post-v0.11.0 upstream improvements (`47cf7214` Darling IPC spin/wait, `a038d31a` `sysctl KERN_PROC_PID`, `e459b727` 1s input focus guard removal, `7092f3f7` `rapportd` Mach-port leak fix, `91da8ebf` `mtlvk` shared VRAM render target, `0868e576` frame pacing).
5. Completed initial primary-agent source review of `simax.m`, `simax_actions.m`, `ax.rs`, `services/mdns.rs`, `simfb.c`, `mtlvk/src/{gpus,hang}.rs`, and `ios_x86sim.py`.

## Current Blockers & Actionable Mitigations

1. **Org Actions PR creation policy (`ios-linux`):** GitHub returned HTTP 409/403 (`The organization does not allow GitHub Actions to create or approve pull requests`). Our `gh` token lacks `admin:org` scope.
   - **Mitigation:** `upstream-sync.yml` supports `secrets.UPSTREAM_SYNC_TOKEN || github.token`, pushes `sync/upstream-main` cleanly, runs compatibility checks, and falls back to an `upstream-sync` tracking issue with the exact `gh pr create` command when blocked by org policy. Requires org admin toggle: *Org Settings → Actions → General → Workflow permissions → Allow GitHub Actions to create and approve pull requests* (or `UPSTREAM_SYNC_TOKEN` secret).

## Next Actionable Tasks (Priority Order)

1. **P0 — Remote 9.551s interaction & Native AX spikes:** Combine Sol #2 forensics + Astra #2 review -> implement end-to-end correlated stage instrumentation, eliminate per-call `x86sim` CLI spawn / stale `.fg` 6s timeout / redundant snapshots -> qualify before/after on Ubuntu Actions.
2. **P0 — Mesa thread-count matrix (1, 2, 3, 4, 6, 8, default) & Compose 60 FPS optimization:** Dispatch controlled unrecorded Compose Mesa thread matrix immediately via Sol agents while Astra #1 + Primary design and implement source-level `mtlvk`/`simfb`/`arm64jit` optimizations and test `ios-linux/x86sim` HEAD vs `v0.11.0`.
3. **P0 — Fix renderer faults with Metal enabled & qualify 30-min active Compose soak:** Validate post-v0.11.0 `rapportd` + `mtlvk` fixes, isolate remaining llvmpipe segfault/stall causes, and run reproducible 30-min active single-device Compose soak.
4. **P1 — Unfocused secure text field classification:** Fix `host/simax/simax.m` (`role_of` + `emit` redaction) + verify focused & unfocused SwiftUI/UIKit secure fields on Ubuntu.
5. **P1 — Bonjour, mDNS, and native Multipeer discovery:** Implement cross-guest / cross-runner mDNS/DNS-SD discovery fabric and `UPDATE_RECORD` TXT support in `repos/x86sim/tools/launcher/core/src/services/mdns.rs` and qualify same-host + cross-runner Multipeer.
6. **P1 — 3-device and 6-device concurrent Compose qualification** + **Real production apps (NativeCmpKit, Parlor, POS, KiraBot, PassVault, Veyra)** based on Sol #2 repo inventory and authorization.
7. **P2 — Operational speedup (boot <60s, warm launch <3s), macOS dependency elimination, signing/IPA, Linux ARM64 & Windows.**
