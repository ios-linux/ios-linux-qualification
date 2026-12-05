# macOS and Xcode 27 dependency inventory

Audit date: 2026-12-05 UTC. Scope is every local `.github/workflows/*.yml` and `*.yaml` file in the four checkouts, including runner expressions, matrices, job-level reusable calls, and script entry points that handle Apple inputs. Section 4 of the engineering mandate governs parallel progress during Actions qualification. Sections 6 and 15 govern Ubuntu migration and Apple input lifecycle. Section 18 governs execution. This is a static source audit. Previously recorded Actions results are identified as historical. The audit used local source and saved receipts. Hosted execution of the new replay mode is pending.

| Local checkout | Commit | Workflows | Job definitions | Direct macOS-capable jobs |
| --- | --- | ---: | ---: | ---: |
| `cross-mac` | `4e5ffc03d292669f009c3882ca262fcf79981390` + crash replay patch | 58 | 112 | 33 |
| `repos/xtool` | `5fb04aed3057a432c35343628f7bd9db219b8095` | 6 | 13 | 3 |
| `repos/x86sim` | `592dfa86fc1c9be5e85f6fb26e732dce3f5fd454` | 5 | 9 | 0 |
| `repos/metal2vulkan` | `05f1caa39d513ade31e000983a222fca79284770` | 1 | 1 | 1 |
| **Total** | | **70** | **135** | **37** |

Counts are YAML job definitions before matrix expansion. After the crash replay change, 7 macOS-capable jobs require a reference opt-in in Ubuntu-default workflows, 24 perform Apple reference or native checks, and 6 provide production or cold-ingest inputs whose Linux replacement still awaits qualification. The synthetic iPhone C KLIB producer runs on Ubuntu and is excluded from the 37.

No active self-hosted or paid larger runner labels or runner groups appear in these four local workflow trees. The local docs identify `xcode-27` as the standard GitHub-hosted Apple ARM64 image. `ubuntu-on-macos` is historical commentary in xtool integration and `--deny-self-hosted-runners` is an attestation filter. The inspected labels resolve to `ubuntu-24.04`, `ubuntu-24.04-arm`, `ubuntu-latest` (xtool lint), `ubuntu-26.04` (metal2vulkan), `macos-15`, `macos-26`, and `xcode-27`. The xtool Docker release calls `docker/github-builder/.github/workflows/build.yml@v1` for Linux images. The external workflow implementation and org runner routing are outside the local audit.

## A. Ubuntu default with explicit macOS comparison (7 jobs)

Workflow paths are relative to each repo's `.github/workflows/`. Line numbers point to the job declaration.

| Repository / workflow / job | Default and opt-in behavior |
| --- | --- |
| cross-mac `compose-soak-30m.yml:65` `compose-fixture` | Dispatch and reusable call default to Ubuntu and the shared xtool fixture exporter. Selecting `build_platform=macos-reference` uses `xcode-27`. |
| cross-mac `mtlvk-paired-ab.yml:36` `compose-fixture` | Ubuntu and the shared xtool fixture exporter by default. `macos-reference` supplies a comparison archive. The A/B cells share the selected fixture. |
| cross-mac `x86sim-capabilities-qualify.yml:126` `fixture-macos` | Gated on `build_platform=macos-reference`. The default schedules `fixture-ubuntu` with the xtool AppImage and encrypted SDK. A saved run produced the Ubuntu fixture. The local checkpoint records failures in local and WireGuard runtime cells. [Run 47542162675](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47542162675) |
| cross-mac `private-container-transfer-probe.yml:13` `publish` | `dda45e5` moved the synthetic publisher to `ubuntu-24.04`. Only `macos_reference=true` selects `xcode-27`. The repository and `refs/heads/main` gates, private visibility checks, digest and cleanup stay in place. |
| cross-mac `runner-inventory.yml:22` `inventory` | `dda45e5` limits push and default manual dispatch to `ubuntu-24.04`. `macos_reference=true` adds `macos-15`. The current matrix contains one Ubuntu architecture. |
| cross-mac `linux-x86sim-runtime.yml:257` `compose-fixture` | `dda45e5` moved fresh `hybrid_compose=true` fixtures to Ubuntu for the plain, C interop and graphics modes. `hybrid_compose=macos-reference` keeps native fixture and graphics recording available. A supplied `compose_fixture_run` bypasses the producer. Ubuntu staging retains the `refs/heads/main` gate. |
| cross-mac `release-crash-symbolication.yml:17` `original-crash` | The patch defaults to `ubuntu-replay`. `macos-reference` captures the fresh Apple Simulator crash and resolves the selected frame with Apple `atos`; Ubuntu then replays that capture. |

`5e9e5c0` replaced the Ubuntu xcross/Dart producer with the unified Option A xtool v2 pipeline at `f9bbb99` in `compose-multidevice-soak.yml`, `compose-soak-30m.yml`, `linux-x86sim-runtime.yml` and `mtlvk-paired-ab.yml`. The shared exporter uses the original Swift host and staged encrypted SDK inputs. `compose-multi-device.yml` inherits the reusable soak's Ubuntu default, forwards the age secret and grants package read. The later `4e5ffc0` removes the duplicate Compose source entry. Fresh hosted producer and measurement receipts are pending. The runtime workflow remains at 25 dispatch inputs because the earlier migration used the existing `hybrid_compose` selector.

Ubuntu crash replay uses `replay_fixture` or the repository variable `QUALIFICATION_RELEASE_CRASH_REPLAY` in the form `<same-repo run ID>:<inputs.sha256 SHA-256>`. Copy the selector from the intended Apple capture's step summary and refresh it before that artifact's 14-day retention expires. Ubuntu verifies the pinned manifest, the fixture file hashes and the x86Sim AppImage hash before resolving the symbol and exercising the wrong-UUID control. A missing or expired capture fails the Ubuntu run. Only an explicit `macos-reference` dispatch starts Xcode.

## B. Genuine Apple reference, native check, or cross-platform CI (24 jobs)

| Repository / workflow / job | Apple runner and coverage |
| --- | --- |
| cross-mac `linux-hosted-xcode-sdk.yml:286` `macos-workspace-reference` | `xcode-27`, explicit `tool=x86sim-dev` and `x86sim_project=workspace`. Native Xcode workspace baseline. |
| cross-mac `linux-hosted-xcode-sdk.yml:317` `macos-reference` | `xcode-27`, `tool=uikit-benchmark`. Native UIKit build-time baseline. |
| cross-mac `linux-hosted-xcode-sdk.yml:336` `macos-incremental-reference` | `xcode-27`, explicit incremental Xcode container baseline. `incremental_reference_only` can skip the Linux half. |
| cross-mac `linux-x86sim-runtime.yml:122` `macos-overlay-peer` | `xcode-27`, `peer_network=overlay-macos`. Real Apple Simulator network peer. Ubuntu-only topologies are `overlay` and `overlay-room`. |
| cross-mac `linux-x86sim-runtime.yml:231` `compose-resources-reference` | `xcode-27`, `compose_app_jit=resources`. Matched Apple resource behavior. `resources-ubuntu` is the Linux qualification selector. |
| cross-mac `macos-compose.yml:58` `compose` | `macos-26` basic dispatch, `xcode-27` for selected input, rendering, framework and architecture modes. Apple simulator behavior and Xcode-linked fixture references. Some optional Linux comparisons still request these framework artifacts. |
| cross-mac `macos-graphics-replay.yml:19` `apple-graphics` | `xcode-27`, manually replays a source-run artifact on Apple Simulator. |
| cross-mac `macos-interface-builder.yml:13` `interface-builder` | `xcode-27`, manual Apple `ibtool` nib/storyboard, localization and `atos`/dSYM baselines. |
| cross-mac `macos-kmp-tests.yml:21` `kmp-tests` | `xcode-27`, native Kotlin test link and execution. Its precompiled test executable is an explicitly requested Linux cross-check input. `kmp-source-tests` is the Linux source route. |
| cross-mac `macos-metal-reference.yml:15` `metal` | `xcode-27`, native Apple Metal/framework semantics and graphics evidence. |
| cross-mac `macos-reference.yml:9` `swiftui` | `macos-15`, manual SwiftUI CoreSimulator baseline. |
| cross-mac `macos-swiftpm-tests.yml:15` `swiftpm-tests` | `xcode-27`, manual native SwiftPM/iOS testing baseline. |
| cross-mac `macos-two-devices.yml:18` `two-devices` | `macos-15` or `xcode-27` when native concurrency is selected. Exercises two Apple Simulator devices. |
| cross-mac `macos-two-devices.yml:50` `multipeer` | `xcode-27`, explicit Apple two-device MultipeerConnectivity comparison. |
| cross-mac `macos-ui-test.yml:22` `exercise-xcuitest` | `macos-15` or `xcode-27` for matched iOS 27, attachments, or plans. Native XCUITest verdict. |
| cross-mac `macos-xcode-27-reference.yml:141` `reference` | `xcode-27`, default Apple reference and selected UI, lifecycle, input, soak, assets and background gates. |
| cross-mac `macos-xcode-27-reference.yml:214` `storage` | `xcode-27`, selected storage, frameworks, hardware, networking, mixed-source and media. Its optional synthetic video producer uses Ubuntu. |
| cross-mac `macos-xcode-27-reference.yml:258` `share-extension` | `xcode-27`, selected native Share Sheet / host-extension packaging and behavior. |
| cross-mac `ui-test-actions-reference.yml:9` `native-ios` | `macos-15`, manual native UITA transport and UI parity. |
| cross-mac `xcode-27-input-probe.yml:23` `installed-xcode` | `xcode-27`, manual diagnostic of the hosted installed Xcode 27.2 image, package and SDK inventory. Linux cold-ingest diagnostics can cover file layout and trust after an authorized archive is supplied. The Ubuntu sibling probes anonymous access. |
| xtool `build.yml:29` `build-macos` | `xcode-27` on push/PR. Executes the native Darwin CLI and Swift test suite against the macOS runtime. |
| xtool `build.yml:41` `build-ios` | `xcode-27` on push/PR. Native `xcodebuild` validation of the real XKit package graph, macros and plugins for generic physical iOS. An authenticated Ubuntu cross-build could add coverage. Existing synthetic IPA/device evidence does not establish XKit parity or provide SDK access on external PRs. |
| xtool `release.yml:38` `build-mac` | `xcode-27` on release-tag pushes. Native app bundle, Fastlane/XcodeGen, Developer ID, dSYM, notarization and stapling. The aggregate release waits for both Linux and Mac products. |
| metal2vulkan `ci.yml:14` `test` | `macos-26` and `ubuntu-26.04` on push/PR. The Apple leg compiles Darwin/Metal-gated paths and includes native suites. The Ubuntu leg covers Linux/lavapipe and Windows-target compilation. The repository documents both pinned lanes. |

## C. Synthetic device KLIB migrated in `dda45e5`

`linux-hosted-xcode-sdk.yml` removed the `cinterop-fixture` Mac job and artifact polling. The existing Ubuntu xcross cell stages the short-lived SDK on `refs/heads/main` and generates the binding locally when `tool=xcross`, `xcross_target=iphone`, `xcross_product=framework` and `xcross_prebuilt_cinterop=true`. The standalone generator uses the iPhoneOS sysroot and `ios_arm64`, checks the KLIB target, and injects it through `qualificationCInteropKlib`. The framework check requires the device Mach-O platform and the `qualificationCSeed` Swift export. This remains a transitional xcross lane outside the four Compose workflow migrations in `5e9e5c0`. The SDK handoff still comes from a separate producer. Record the hosted receipt for the KLIB target, framework platform and export when qualifying this lane.

## D. Current production or cold-ingest dependencies awaiting a qualified replacement (6 jobs)

The five legacy pairs of Ubuntu guest consumers in `qualify-production-apps.yml` download their app's same-run `<app>-sim-app` artifact from the matching Xcode producer. The independent xcross trials have a different artifact contract. `qualify-apps-uita.yml` already selects Option A by default. The saved Wave 10 run failed all five Option A producer cells and yielded zero downloadable app handoffs, so switching the legacy consumers would remove their build inputs. `1635b36` includes follow-up toolchain and app build fixes. The saved record predates those fixes. [Wave 10 producer run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47550393435)

| Workflow / job (cross-mac) | Current Xcode dependency | Evidence required for Ubuntu cutover |
| --- | --- | --- |
| `qualify-production-apps.yml:41` `parlor-build-macos` | The default Parlor dispatch needs the pinned original SwiftUI app and Compose framework for both guest runner variants. | Option A original-host artifact, correct framework IDs and Compose resources. Qualify install and launch past the prior UIKit UIScene trap, the eight UI checkpoints and 2/3/4/6-device roster and reconnect. [Earlier Ubuntu launch failure](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47533233397) |
| `qualify-production-apps.yml:788` `nativecmpkit-build-macos` | On NativeCmpKit or `all`, both native showcase consumers require the Xcode-built original host and Objective-C binding. | Qualify the Ubuntu bundle with `nskeyvalueobserving` linked, typing, sheet dismissal, WKWebView navigation and JS. The saved Option A build encountered Clang builtin-header errors in the WebView KVO binding. |
| `qualify-production-apps.yml:851` `passvault-build-macos` | On PassVault or `all`, the secured-input journeys require the Xcode-built app with PassVaultShared and its native dependencies. | Verify linkage of the actual `rawSodium` and Room BundledSQLite paths, strict onboarding and backup, wrong-password handling and secure focus/redaction. The saved Option A build could not link the libsodium configure probe. |
| `qualify-production-apps.yml:915` `veyra-build-macos` | On Veyra or `all`, the existing seven-checkpoint guest receipt used the Xcode-built artifact. | Qualify the Option A original host, assets, native media/download state, Room/SQLite reopen and persistence with the same Ubuntu artifact. The older xcross run supplied an arm64 simulator bundle. [Ubuntu build](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47507512619) · [Xcode artifact guest run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47513922059) |
| `qualify-production-apps.yml:979` `kira-build-macos` | On KiraBot or `all`, the Xcode link map establishes the actual SQLite3MC archive member and the executable supplies the guest journey. | Verify symbol and archive-member linkage in the Option A app, tabs, live theme change, Keychain readback and the provider flow. The saved Option A SQLite3MC build hit an Apple Clang builtin-header mismatch. [Earlier link/runtime run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47517870556) |
| `private-xcode-registry-handoff.yml:116` `stage` | Warm `ensure` skips Xcode. An ensure miss, forced restage, `stage` or `rotate` uses the installed Xcode image to seed the legacy full/SDK-only store and can build the original XCUITest fixture. The stage job is restricted to the canonical repository and `refs/heads/main`. | Supply authorized `Xcode_27.2.xip` build `27B52` via the protected `xcode-ingest` environment's HTTPS input or the supported private encrypted GHCR/artifact sources. Set the trusted XIP SHA-256, validate Apple trust and payload on the Ubuntu ingest path, and qualify the replacement with each current consumer. |

The Linux ingest workflow and script already exist. Their `sealed-ios-xctrunner` payload is deliberately iOS-only. It includes the iPhoneOS and iPhoneSimulator SDKs, the signed `XcodeSystemResources.pkg`, a toolchain subset and the Apple XCTest runner template. `d27ff9e` retains adjacent XCTest frameworks, libraries and the standalone launcher when present, and verifies the SDK layout and required Clang headers. The macOS SDK needed by `x86sim-branch-verify.yml` for simax compilation and the optional native-built XCUITest executable are outside that payload. Keep their current verified input until each dependency has its own Linux replacement or explicit Apple oracle. The iOS runtime `27.2 (24B8117)` is fetched separately. Historical cold store seed: 91 s wall, 79 s Apple job, 68 s staging. Warm ensure: 10 s wall, 7 s Ubuntu job, 2 s check, zero Apple jobs. [Cold run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47539808916) · [Warm run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47540319175)

## Option A qualification and promotion

- `qualify-option-a-apps.yml` already runs entirely on Ubuntu for Veyra, Parlor, NativeCmpKit, PassVault and KiraBot. At the audited commit the app phase exports `<app>-ubuntu-sim-app` with `simulator-app.tar`, `app.sha256` and `build-receipt.json`. The framework phase exports a separate receipt. `qualify-apps-uita.yml` defaults to `ubuntu-option-a` and resolves each producer from `QUALIFICATION_UITA_HANDOFFS`. It has an explicit `macos-reference` input and operates on Ubuntu in every mode. Parlor multiplayer also defaults to Option A. The inspected source demonstrates wiring. Live handoff configuration and successful original-host acceptance still need verification.
- Capture the exact xtool/x86Sim image digest and revision, private SDK digest, app source commit, original host and resource hashes, linked Mach-O and app signing facts alongside the UITA result. Confirm each per-app promotion gate independently. Keep experimental xcross results labeled transitional. The Linux cinterop matrix is Kotlin 2.4.10/2.4.20/2.4.21 × `ios_arm64`/`ios_simulator_arm64`. Verify KLIB ABI, final linkage and simulator behavior independently.
- For hosted qualification of the Ubuntu cutovers, compare both manual inventory/transfer selections, cover fresh plain, C interop and graphics Compose fixtures plus shared and prior-run artifacts, and verify the device KLIB contract. For the crash replay change, capture once with `macos-reference`, then replay the same artifact on Ubuntu using the published selector. Check matching-UUID resolution, mismatched-UUID rejection, selector rejection and the runner labels across both modes.

## Linux SDK and decrypted Apple component cleanup

`168faaa` hardened 15 Ubuntu workflows. An `EXIT` handler removes files owned by its shell step. Job-final `always()` cleanup covers SDK installations and simulator support that span steps. `scripts/setup/receive-xcode-registry.sh` removes the age identity, registry config and ciphertext; callers own the decrypted `artifact.zip` and any extracted data. These findings describe the named paths in source. Hosted cancellation and failure-path deletion receipts are still needed.

| Ubuntu workflow or path (cross-mac) | Cleanup in source |
| --- | --- |
| `compose-soak-30m.yml`, `mtlvk-paired-ab.yml`, `compose-multidevice-soak.yml` and inherited `compose-multi-device.yml` | The shared xtool fixture exporter traps its private root with SDK staging and install config. The soak and paired A/B gained `always()` cleanup for the corresponding simulator tree, retired tree and partial extractions. The separate multi-device soak removes its job-owned simulator root. |
| `linux-apple-sdk-builds.yml`, `linux-hosted-xcode-sdk.yml` and `linux-x86sim-runtime.yml` | Archive/staging shell cleanup plus job-final removal of the staged Xcode and named installed SDK/config roots. The runtime also removes named AppleSim, Xcode tools and device-model outputs. |
| `linux-cinterop-qualify.yml` and `x86sim-keychain-probe.yml` | The SDK build uses disposable input and compiler scratch. `always()` stops the dedicated guest and removes AppleSim output and input staging. |
| `linux-x86sim-official-action.yml` | Input handling covers failure via `EXIT` and removes staged components plus both named AppleSim destinations in the final `always()` step. |
| `mesa-root-cause-ab.yml` and `mesa-thread-matrix.yml` | Final cleanup covers named AppleSim outputs and staging inputs, including the thread matrix's receive directory if preparation fails. |
| `qualify-apps-uita.yml` and `qualify-production-apps.yml` | UITA removes `/mnt/x86sim` and private inputs. The legacy trial removes and checks the staged SDK root. Its Ubuntu guest jobs also clean simulator support and handoffs in `always()`. |
| `remote-endurance-1000.yml` and `remote-interaction-benchmark.yml` | EXIT and final cleanup cover raw SDK/build staging. Final cleanup also removes installed AppleSim and partial extraction paths. |
| `x86sim-capabilities-qualify.yml` | The fixture helper scopes installed SDK config to its disposable root. The fixture and runtime jobs have final steps for residual SDK staging and simulator support respectively. |
| `linux-native-xcode-store.yml`, `qualify-option-a-apps.yml` and `parlor-multiplayer-qualify.yml` | These workflows were outside the 15-workflow change. Ingest and Option A trap private roots, and multiplayer removes its job-owned simulator root. Ingest retains the encrypted persistent output. |
| `x86sim-branch-verify.yml`, `xtool-integration-hosted.yml`, `xtool-ipa-signing-qualify.yml` and `xtool-v2-parity-qualify.yml` | The SDK-backed paths use disposable staging and shell cleanup. The xtool Bats workflow also scopes its Actions container to `docker compose run --rm`. |
| `private-xcode-registry-handoff.yml` Ubuntu jobs, `private-container-transfer-probe.yml` Ubuntu jobs, `xcode-27-input-probe.yml` Ubuntu job and `release-crash-symbolication.yml` Ubuntu job | These paths handle encrypted inventory, synthetic files, anonymous access probes or the retained synthetic crash files. The crash replay step traps the input directory and extracted AppImage. |

## Complete workflow census

`A` = Ubuntu default with opt-in Apple reference. `B` = Apple reference or native CI. `D` = legacy producer awaiting a qualified replacement. `Linux` covers locally defined Ubuntu runner paths. The job count includes reusable calls and excludes matrix replication.

### cross-mac

| Workflow | Events | Jobs | Runner coverage |
| --- | --- | ---: | --- |
| `compose-multi-device.yml` | `workflow_dispatch` | 1 | Linux via local A default |
| `compose-multidevice-soak.yml` | `workflow_dispatch` | 2 | Linux |
| `compose-soak-30m.yml` | `workflow_dispatch`, `workflow_call` | 2 | A, Linux |
| `distributed-fanout-report.yml` | `workflow_dispatch` | 1 | Linux |
| `evidence.yml` | `workflow_dispatch`, `push` | 1 | Linux |
| `graphics-report.yml` | `workflow_dispatch` | 2 | Linux |
| `kotlin-klib.yml` | `workflow_dispatch` | 1 | Linux |
| `linux-apple-sdk-builds.yml` | `workflow_dispatch` | 1 | Linux |
| `linux-cinterop-qualify.yml` | `workflow_dispatch` | 2 | Linux |
| `linux-compose-control.yml` | `workflow_dispatch` | 1 | Linux |
| `linux-hosted-xcode-sdk.yml` | `workflow_dispatch` | 4 | B, Linux |
| `linux-link-control.yml` | `workflow_dispatch` | 1 | Linux |
| `linux-native-xcode-store.yml` | `workflow_dispatch` | 1 | Linux |
| `linux-resources-qualify.yml` | `workflow_dispatch` | 1 | Linux |
| `linux-sdk-free.yml` | `workflow_dispatch`, `push` | 1 | Linux |
| `linux-swift-bootstrap.yml` | `workflow_dispatch` | 1 | Linux |
| `linux-ui-test-actions.yml` | `workflow_dispatch` | 2 | Linux |
| `linux-x86sim-development.yml` | `workflow_dispatch` | 1 | Linux |
| `linux-x86sim-jit.yml` | `workflow_dispatch` | 1 | Linux |
| `linux-x86sim-official-action.yml` | `workflow_dispatch` | 1 | Linux |
| `linux-x86sim-runtime.yml` | `workflow_dispatch` | 6 | A, B, Linux |
| `macos-compose.yml` | `workflow_dispatch` | 1 | B |
| `macos-graphics-replay.yml` | `workflow_dispatch` | 1 | B |
| `macos-interface-builder.yml` | `workflow_dispatch` | 1 | B |
| `macos-kmp-tests.yml` | `workflow_dispatch` | 1 | B |
| `macos-metal-reference.yml` | `workflow_dispatch` | 1 | B |
| `macos-reference.yml` | `workflow_dispatch` | 1 | B |
| `macos-swiftpm-tests.yml` | `workflow_dispatch` | 1 | B |
| `macos-two-devices.yml` | `workflow_dispatch` | 2 | B |
| `macos-ui-test.yml` | `workflow_dispatch` | 1 | B |
| `macos-xcode-27-reference.yml` | `workflow_dispatch` | 4 | B, Linux |
| `mesa-root-cause-ab.yml` | `workflow_dispatch` | 1 | Linux |
| `mesa-thread-matrix.yml` | `workflow_dispatch` | 2 | Linux |
| `metal2vulkan-branch-verify.yml` | `workflow_dispatch` | 1 | Linux |
| `mtlvk-paired-ab.yml` | `workflow_dispatch` | 2 | A, Linux |
| `native-accessibility-report.yml` | `workflow_dispatch` | 1 | Linux |
| `native-pipeline-report.yml` | `workflow_dispatch` | 1 | Linux |
| `parlor-multiplayer-qualify.yml` | `workflow_dispatch` | 2 | Linux |
| `private-container-transfer-probe.yml` | `workflow_dispatch` | 3 | A, Linux |
| `private-xcode-registry-handoff.yml` | `workflow_dispatch` | 3 | D, Linux |
| `qualify-apps-uita.yml` | `workflow_dispatch` | 1 | Linux |
| `qualify-option-a-apps.yml` | `workflow_dispatch` | 2 | Linux |
| `qualify-production-apps.yml` | `workflow_dispatch` | 21 | D, Linux |
| `release-crash-symbolication.yml` | `workflow_dispatch` | 2 | A, Linux |
| `remote-endurance-1000.yml` | `workflow_dispatch` | 2 | Linux |
| `remote-interaction-benchmark.yml` | `workflow_dispatch` | 2 | Linux |
| `runner-inventory.yml` | `workflow_dispatch`, `push` | 1 | A, Linux |
| `ui-test-actions-reference.yml` | `workflow_dispatch` | 1 | B |
| `upstream-packages.yml` | `workflow_dispatch` | 1 | Linux |
| `x86sim-branch-verify.yml` | `workflow_dispatch` | 3 | Linux |
| `x86sim-capabilities-qualify.yml` | `workflow_dispatch` | 4 | A, Linux |
| `x86sim-ci-image.yml` | `workflow_dispatch` | 1 | Linux |
| `x86sim-keychain-probe.yml` | `workflow_dispatch` | 1 | Linux |
| `xcode-27-input-probe.yml` | `workflow_dispatch` | 2 | B, Linux |
| `xtool-ci-image.yml` | `workflow_dispatch` | 1 | Linux |
| `xtool-integration-hosted.yml` | `workflow_dispatch` | 1 | Linux |
| `xtool-ipa-signing-qualify.yml` | `workflow_dispatch` | 1 | Linux |
| `xtool-v2-parity-qualify.yml` | `workflow_dispatch` | 1 | Linux |

### xtool

| Workflow | Events | Jobs | Runner coverage |
| --- | --- | ---: | --- |
| `build.yml` | `push`, `pull_request` | 3 | B, Linux |
| `homebrew.yml` | `release` | 1 | Linux |
| `integration.yml` | `push`, `pull_request`, `workflow_dispatch` | 1 | Linux |
| `release.yml` | `push` | 4 | B, Linux, external Docker call |
| `swiftlint.yml` | `push`, `pull_request` | 1 | Linux |
| `upstream-sync.yml` | `schedule`, `workflow_dispatch` | 3 | Linux |

### x86sim

| Workflow | Events | Jobs | Runner coverage |
| --- | --- | ---: | --- |
| `build.yml` | `workflow_call` | 1 | Linux |
| `ci-action.yml` | `pull_request`, `push` | 1 | Linux |
| `ci.yml` | `push`, `pull_request`, `workflow_dispatch` | 2 | Linux, including local build call |
| `release.yml` | `push`, `workflow_dispatch` | 2 | Linux, including local build call |
| `upstream-sync.yml` | `schedule`, `workflow_dispatch` | 3 | Linux |

### metal2vulkan

| Workflow | Events | Jobs | Runner coverage |
| --- | --- | ---: | --- |
| `ci.yml` | `push`, `pull_request` | 1 | B, Linux |

