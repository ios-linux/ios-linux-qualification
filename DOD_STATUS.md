# Definition of Done audit

**Wave 15 · 2026-12-05, 21:31 UTC. Overall Section 20 verdict: OPEN.** App exports, toolchain fixtures and branch regressions have scoped passes. Production UITA, integrated graphics/endurance, recurring macOS migration and authorized release still have open gates. [Mandate §20](ENGINEERING_MANDATE.md#20-definition-of-done) · [Exact sources, digests and receipts](ENGINEERING_CHECKPOINT.md#source-to-receipt-ledger) · [Parity matrix](PARITY_MATRIX.md)

## 1. Line 207 · Unified Option A architecture implemented and qualified

**Partial.** xtool PRs [#7](https://github.com/ios-linux/xtool/pull/7) and [#8](https://github.com/ios-linux/xtool/pull/8) merged as `00b2a79` and `99b2acd`. Qualification v5 published from #7 and passed 13 SDK and simulator-host assertions plus offline Release/IPA. Executable xcross paths retired at `047c93d`. [v5 publish](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47564816877) · [Parity](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47565760125) · [IPA](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47565765563)

**Close when** the maintained toolchain covers both applicable producer modes, complete production native links, resources and bundle identities, stable guest launch and reviewed upstream regressions. Items 4–6 and 9 cover producer, guest and device/release evidence.

## 2. Line 208 · Linux-hosted Kotlin/Native and Apple cinterop comprehensively solved

**Partial.** All three overlays and all six fixture cells passed for Kotlin 2.4.10/2.4.20/2.4.21 × `ios_simulator_arm64`/`ios_arm64`. All simulator cells emitted `XTOOL_PROBE=27` and `XTOOL_STANDALONE=27`. ARM64 device results cover compile/link. The previous four-cell attempt failed both 2.4.20 cells. [Six-cell pass](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47564165600) · [Earlier failure](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47561960644)

**Close when** real consumers qualify Foundation, UIKit, WebKit/KVO, MapKit, Security, AVFoundation, Swift/CryptoKit, rawSodium, SQLite3MC and applicable SQLCipher, with safe change invalidation/cache reuse and a maintained integration record.

## 3. Line 209 · Removable recurring macOS dependencies eliminated and store active and measured

**Partial.** Warm encrypted reuse passed (91 s cold Apple seed, 10 s warm Ubuntu ensure), and the synthetic cleanup/rotation proof passed. Ubuntu Compose fixture producers passed in Wave 15. The production entry point ran the Ubuntu Parlor producer and skipped Apple references, with UITA queued at cutoff. Hosted Ubuntu cross-built the generic XKit ARM64 iPhoneOS graph in 142 s of build time. The free-runner policy passed across 63 qualification workflows and 14 hosted controls. [Warm reuse](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47540319175) · [Store controls](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47562912061) · [Production entry point](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47569429587) · [XKit](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47567282030) · [Runner policy](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47571349558)

**Close when** exact runtime receipts and matched timing/resource comparisons cover the portable migrations, protected failure/cancellation cleanup, native XKit reference and iOS-only XCTest, Ubuntu crash replay and safe CI reuse. Keep justified native Apple reference, signing and platform-specific jobs. [macOS inventory](MACOS_DEPENDENCY_INVENTORY.md)

**Externally blocked for cold Linux seed.** The authorized input owner must provide `Xcode_27.2.xip` (27B52) by protected transfer and independently populate `XCODE_27_2_27B52_XIP_SHA256`. Require verified signatures, disk/timing, encrypted private candidate, cleanup and both SDK/runtime consumers before promotion. [Linux-native store](docs/LINUX_NATIVE_XCODE_STORE.md)

## 4. Line 210 · Production applications build on Ubuntu wherever achievable

**Five ARM64 simulator producer exports verified across two runs.** Veyra, KiraBot, PassVault and NativeCmpKit passed the initial v5 matrix. The matrix failed overall when Parlor's `Packs` compatibility archive check rejected the build. The separate Parlor retry passed and exported the original SwiftUI host. Earlier all-failed matrices remain historical. [Initial matrix](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47565971342) · [Parlor retry](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47567653534) · [Five handoffs](ENGINEERING_CHECKPOINT.md#option-a-app-producers-and-stage-2-uita)

**Remaining scope.** Verify repeatability at maintained pins, both applicable producer modes and the default end-to-end production route. The next item governs each matching consumer.

## 5. Line 211 · Actual Ubuntu-built applications install and run stably on x86Sim

**Partial.** NativeCmpKit tablet reached live UI and Veyra's diagnostic retry verified installation before the guest process exited on SIGPIPE. Strict readiness and lifecycle acceptance for all five handoffs remains open. The legacy Parlor-generated UIKit host trapped at `BRK #0` after the UIScene rejection. The exact shared-cache fault symbol is open. [Stage 2 receipts](ENGINEERING_CHECKPOINT.md#option-a-app-producers-and-stage-2-uita) · [Legacy Parlor diagnosis](docs/PARLOR_SIGTRAP_ANALYSIS.md)

**Close when** the exact Ubuntu artifacts install, reach native AX readiness and pass repeated launch, background/foreground, recovery and fault checks on the pinned guest, with all producer and consumer identities recorded.

## 6. Line 212 · Comprehensive production UITA feature coverage including authorized POS work

**Partial.** The downstream secured Linux adapter and live two-guest lease isolation passed. Upstream #85/#86 and live lease lifecycle coverage beyond the measured two-guest check remain open. Each Stage 2 receipt below has its own runtime scope. [Backend and lease receipt](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47564215373)

| App | Wave 15 strict acceptance | Required closure |
| --- | --- | --- |
| Parlor | Standalone UITA active and production UITA queued at cutoff. Same-runner two-seat multiplayer failed the journey. Distributed two-seat qualification active. [Stage 2](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47569425485) · [Production](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47569429587) · [Same-runner](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47569499532) · [Distributed](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47569503996) | Complete Mafia, Last Light, Whodunit, Word Impostor, Egyptian Dominoes and Ghamza across applicable same-host/distributed 2/3/4/6-seat rosters with encrypted transfer, reconnect and terminal gameplay. |
| Veyra | `original-install-launch` failed, blocking dependent gates. Diagnostic retry installed, then recorded SIGPIPE before native Home readiness. [Initial](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47567557760) · [Retry](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47569789947) | Verify real decoded media progression, interruption/recovery, system controls, offline download/reopen and Room CRUD/persistence. |
| NativeCmpKit | Phone provisioning failed. Tablet passed action sheet and scaffold tabs, then recorded bottom-sheet frame and Home filter failures. Matrix failed on missing phone viewport. [Run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47567569919) | Review and pass complete Showcase inventory with phone/tablet native stimuli and behavior witnesses. |
| PassVault | Controller failed to publish before app installation. Historical keyboard dismissal remains open. [Strict phone](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47567565714) · [Dossier](docs/PRODUCTION_DEFECTS_AND_BLOCKERS.md#open-upstream-issues-and-production-defects) | Verify both onboarding editors, known-answer crypto, encrypted vault, denied/allowed Keychain, Files and upgrade/recovery, and simulator biometry where supported. Resolve the product-pin SQLCipher applicability gate. |
| KiraBot | Phone provisioning failed with `ClientError` before the journey. [Run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47567561713) | Verify SQLite3MC/FTS and keys, protected Keychain, fixture provider/SSE/reconnect, Agents/Memory, recording and playback, stable menu reopen and theme persistence. |
| Authorized POS | **Externally blocked in qualification scope.** An exact authorized private `apps/pos` revision and acceptance receipts are missing. | Use private `ukkera/kmp-apps` for source and POS issues and existing `kira-manga/test` workflow/artifact infrastructure. Publish approved sanitized outcomes only. |

## 7. Line 213 · Graphics, accessibility, networking and Keychain defects resolved

**Partial.** The scene-aware simulator Keychain control passed. Production identity/access-group, protected storage and restart require product receipts. The merged capabilities workflow failed secure SwiftUI typing, same-host failed before the required TXT update on dev-b, and both WireGuard roles stopped before the encrypted payload witness. [Keychain control](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47561179005) · [Capabilities](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47566450800)

Metal2Vulkan branch tests passed through AB (26/26) and the x86Sim broker fixture passed negotiated direct imports across four Compose extents. Vulkan validation diagnostics remain and exact-image live pixel and copy proof is pending. The eight-cell Mesa experiment was active at cutoff. Require system NULL/warm fault and bundled stall/active-fault attribution independently. [AB](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47570535367) · [Broker/shims](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47570234581) · [Mesa](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47565755016)

## 8. Line 214 · Toward-60-FPS and long-running single/multi-device stability measured

**Partial.** Historical 100/100 and 1,000/1,000 verified actions passed without errors/retries. Wave 15 surface diagnostics passed with approximately 2.6 GB of pre-broker copies over 30 s. The single soak collected 120/120 checkpoints over 1,800 s (visible interval p50 31.595 ms, zero observed faults/crashes/OOMs). Four AX misses failed the gate. All four ABBA legs ran and cleaned up. Pre-zero-copy Arm B showed 205 MB less over-copy and 788 ms lower Compose p99, but missing Arm A counters failed the contract. The three-guest soak failed initial readiness (0/40 samples); the six-guest result was pending. [Action endurance](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47544097560) · [Surface](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47566752500) · [Single soak](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47565744492) · [ABBA](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47565740064) · [Concurrent](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47565749783)

**Close when** accepted-image runs meet active AX/frame and stability gates for ≥30 minutes and sustained simultaneous 3/6 guests, with matched ABBA, actual workloads and recovery, CPU/RSS and startup/frame/latency distributions. Evaluate higher-count feasibility separately.

## 9. Line 215 · IPA, signing, physical-device deployment and release feasibility

**Partial.** v5 passed unsigned ARM64 iPhoneOS IPA layout/CRC and offline synthetic signatures, entitlements, seals, tamper/UUID negatives and ASC JWT. Matching Release dSYM resolved `ProbeApp.swift:14`. Ubuntu original-host runtime capture separately failed the exact Swift symbol gate, even after the retry produced the expected file/line. The demangling retry had no terminal receipt at cutoff. [Offline v5](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47565765563) · [Runtime retry](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47569688816) · [Next retry](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47571350682)

| External gate | Required input and final check |
| --- | --- |
| Development provisioning and real signing | Authorized Apple Developer certificate and key, eligible device profile, team/bundle identifiers and entitlements. Validate the exact original-host development IPA. |
| Device install, launch and upgrade | Registered iPhone/iPad, approved Actions-operated deployment and matching profiles. Verify install, foreground launch, data-preserving upgrade and device-only services. |
| Distribution signing and ASC/TestFlight | Authorized distribution certificate/key and profile, scoped ASC team/app/key and explicit upload/distribution approval. Verify the exact signed distribution IPA through processing and TestFlight eligibility. |

## 10. Line 216 · Every genuine remaining blocker individually documented

**Dossier delivered and refreshed.** The dossier records the owner, evidence and closure for the remaining source, runtime, authorization and hardware gates. Review and refresh it as exact hosted evidence arrives. [Blocker dossier](docs/PRODUCTION_DEFECTS_AND_BLOCKERS.md)

## 11. Line 217 · Maintained repositories have CI, regression tests, docs and upstream maintenance

**Partial.** xtool main manually passed an up-to-date sync and Linux compatibility check after PR #8. The no-change run skipped the report path and Xcode validation was cancelled for missing input. The qualification free-runner policy passed. Metal2Vulkan and x86Sim graphics passes are branch-scoped and the maintained upstream UITA pin remains open. [xtool sync](https://github.com/ios-linux/xtool/actions/runs/47566687622) · [Free-runner gate](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47571349558) · [Maintenance record](docs/UPSTREAM_MAINTENANCE_AND_CI.md)

**Close when** maintained CI has exact-head default-branch regressions, scheduled sync and exercised changed-head/conflict/blocked-report cases where applicable, licensing disposition, reviewed UITA pin refresh plus operation-level exceptions, and complete safe-cache/reusable graph receipts. P1-12 still needs successful watchdog invocation evidence.
