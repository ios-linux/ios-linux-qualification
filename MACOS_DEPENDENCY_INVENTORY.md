# macOS and Xcode 27 dependency inventory

Audit date: 2026-12-05 UTC. Scope is every local `.github/workflows/*.yml` and `*.yaml` file in the four checkouts, including runner expressions, matrices, job-level reusable calls, and script entry points that handle Apple inputs. Section 4 of the engineering mandate governs parallel progress during Actions qualification. Sections 6 and 15 govern Ubuntu migration and Apple input lifecycle. Section 18 governs execution. This is a static source audit. Previously recorded Actions results are identified as historical. No builds, tests, workflow runs, or GitHub API calls were performed for this audit.

| Local checkout | Commit | Workflows | Job definitions | Direct macOS-capable jobs |
| --- | --- | ---: | ---: | ---: |
| `cross-mac` | `f3d131f9520b062513173f5e62d59b9f18c8d735` | 57 | 112 | 34 |
| `repos/xtool` | `024d088d53a8015779ee181a0cbf9d7562d37517` | 6 | 12 | 3 |
| `repos/x86sim` | `7f6430a26a6fe6a4b68159817554d8c0b96872cb` | 5 | 8 | 0 |
| `repos/metal2vulkan` | `dd56e12fe118e7a0171c78d5904edbbdd80821bc` | 1 | 1 | 1 |
| **Total** | | **69** | **133** | **38** |

Counts are YAML job definitions before matrix expansion. The 38 direct macOS-capable jobs comprise **3 Ubuntu-default migrations, 25 genuine Apple/native checks, 4 portable producers with a draft patch, and 6 still-required producers with an unmet replacement gate**. The final group distinguishes the current dependency from an inherent Apple-host requirement. A manual workflow can still have a macOS default for its selected workload.

No active self-hosted or paid larger runner labels or runner groups appear in these four local workflow trees. The local docs identify `xcode-27` as the standard GitHub-hosted Apple ARM64 image. `ubuntu-on-macos` is historical commentary in xtool integration and `--deny-self-hosted-runners` is an attestation filter. The inspected labels resolve to `ubuntu-24.04`, `ubuntu-24.04-arm`, `ubuntu-latest` (xtool lint), `ubuntu-26.04` (metal2vulkan), `macos-15`, `macos-26`, and `xcode-27`. The xtool Docker release calls `docker/github-builder/.github/workflows/build.yml@v1` for Linux images. The external workflow implementation and org runner routing are outside the local audit.

**SDK cleanup is incomplete.** Several consumers trap cleanup of the input archive but retain an extracted SDK, toolchain installation, or simulator support tree across steps. Some use a job-final `always()` cleanup. The cleanup table distinguishes these cases.

## A. Ubuntu default with explicit macOS comparison (3 jobs)

Workflow names in this table and the next three tables are relative to the named repo's `.github/workflows/`. The line number refers to the job declaration.

| Repository / workflow / job | Default and opt-in behavior |
| --- | --- |
| cross-mac `compose-soak-30m.yml:65` `compose-fixture` | Dispatch and reusable call both default to Ubuntu. Selecting `build_platform=macos-reference` uses `xcode-27`. The Ubuntu branch builds the original graphics fixture through the pinned xcross bridge. |
| cross-mac `mtlvk-paired-ab.yml:36` `compose-fixture` | Ubuntu by default. `macos-reference` supplies a comparison archive. The A/B cells share the selected fixture. |
| cross-mac `x86sim-capabilities-qualify.yml:120` `fixture-macos` | Gated on `build_platform=macos-reference`. The default schedules `fixture-ubuntu` with the xtool AppImage and encrypted SDK. The recorded run `47542162675` produced the Ubuntu fixture. The local checkpoint records failures in the local and WireGuard runtime cells. |

`compose-multi-device.yml:27` calls the reusable soak without overriding `build_platform`. It forwards the age secret and grants package read. The separate `compose-multidevice-soak.yml` uses Ubuntu for fixture and consumer jobs. `linux-x86sim-runtime.yml` uses Ubuntu on a bare dispatch, with mixed dependencies when specific Compose or Apple comparison modes are selected.

## B. Genuine Apple reference, native check, or cross-platform CI (25 jobs)

| Repository / workflow / job | Apple runner and coverage |
| --- | --- |
| cross-mac `linux-hosted-xcode-sdk.yml:301` `macos-workspace-reference` | `xcode-27`, explicit `tool=x86sim-dev` and `x86sim_project=workspace`. Native Xcode workspace baseline. |
| cross-mac `linux-hosted-xcode-sdk.yml:332` `macos-reference` | `xcode-27`, `tool=uikit-benchmark`. Native UIKit build-time baseline. |
| cross-mac `linux-hosted-xcode-sdk.yml:351` `macos-incremental-reference` | `xcode-27`, explicit incremental Xcode container baseline. `incremental_reference_only` can skip the Linux half. |
| cross-mac `linux-x86sim-runtime.yml:121` `macos-overlay-peer` | `xcode-27`, `peer_network=overlay-macos`. Real Apple Simulator network peer. Ubuntu-only topologies are `overlay` and `overlay-room`. |
| cross-mac `linux-x86sim-runtime.yml:230` `compose-resources-reference` | `xcode-27`, `compose_app_jit=resources`. Matched Apple resource behavior. `resources-ubuntu` is the Linux qualification selector. |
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
| cross-mac `release-crash-symbolication.yml:8` `original-crash` | `xcode-27`, fresh Apple Simulator crash, original Apple `.ips` and Apple `atos`. Ubuntu consumes that artifact. A future Ubuntu-only replay can use a provenance-bound retained synthetic app/report pair. |
| cross-mac `ui-test-actions-reference.yml:9` `native-ios` | `macos-15`, manual native UITA transport and UI parity. |
| cross-mac `xcode-27-input-probe.yml:23` `installed-xcode` | `xcode-27`, manual diagnostic of the hosted installed Xcode 27.2 image, package and SDK inventory. Linux cold-ingest diagnostics can cover file layout and trust after an authorized archive is supplied. The Ubuntu sibling probes anonymous access. |
| xtool `build.yml:29` `build-macos` | `xcode-27` on push/PR. Executes the native Darwin CLI and Swift test suite against the macOS runtime. |
| xtool `build.yml:41` `build-ios` | `xcode-27` on push/PR. Native `xcodebuild` validation of the real XKit package graph, macros and plugins for generic physical iOS. An authenticated Ubuntu cross-build could add coverage. Existing synthetic IPA/device evidence does not establish XKit parity or provide SDK access on external PRs. |
| xtool `release.yml:38` `build-mac` | `xcode-27` on release-tag pushes. Native app bundle, Fastlane/XcodeGen, Developer ID, dSYM, notarization and stapling. The aggregate release waits for both Linux and Mac products. |
| metal2vulkan `ci.yml:14` `test` | `macos-26` and `ubuntu-26.04` on push/PR. The Apple leg compiles Darwin/Metal-gated paths and includes native suites. The Ubuntu leg covers Linux/lavapipe and Windows-target compilation. The repository documents both pinned lanes. |

## C. Portable producers with an Ubuntu migration draft (4 jobs)

| Workflow / job (cross-mac) | Current behavior | Draft in `migrations.patch` |
| --- | --- | --- |
| `private-container-transfer-probe.yml:8` `publish` | Every eligible main dispatch publishes synthetic text on `xcode-27`. | Ubuntu publisher by default with an explicit `macos_reference` cross-host probe. Keeps the private visibility, digest, anonymous denial, read-only consumer, and per-run cleanup. |
| `runner-inventory.yml:17` `inventory` | Pushes matching its path filter and manual runs schedule both Ubuntu architectures and `macos-15`. | Automatic and default manual matrices contain only the two Ubuntu architectures. Explicit `macos_reference` adds the native inventory leg. |
| `linux-x86sim-runtime.yml:256` `compose-fixture` | A fresh `hybrid_compose` run uses `xcode-27` even for plain or graphics fixture production. Graphics mode also runs a native Apple observation. Prior-run reuse bypasses the producer. | Default fresh producer to Ubuntu. Extend the existing graphics exporter for plain Compose and its simulator C binding, preserving original Swift host, checksum and tar member paths. Gate native graphics recording on `compose_build_platform=macos-reference`. Keep prior-run reuse and the existing standalone replay workflow. |
| `linux-hosted-xcode-sdk.yml:45` `cinterop-fixture` | Dormant on a bare dispatch. Explicit `xcross_prebuilt_cinterop` with `tool=xcross` schedules an Apple synthetic iPhone KLIB producer and makes Ubuntu poll it. This producer supplies a build input. | Generate the same C header binding in the existing Ubuntu xcross iPhone framework cell using the iPhoneOS sysroot and `ios_arm64`. Check KLIB target plus framework platform and export, inject the binding as `qualificationCInteropKlib`, and remove the polling job. Validate the required `xcross_target=iphone` and framework selection before fetching the SDK. |

The runtime and C interop draft uses the pinned xcross bridge already present in these workflows. This is transitional under Option A. The device KLIB draft still uses the workflow's existing short-lived SDK handoff, whose provenance is a separate dependency from the KLIB producer. The draft adds final cleanup of the hosted workflow's staged Xcode tree and known xtool/xcross SDK install paths. The patch was checked against the checkout and applied to scratch copies for static YAML and shell parsing. Actions execution remains pending for all four migrations.

## D. Current production or cold-ingest dependencies awaiting a replacement gate (6 jobs)

| Workflow / job (cross-mac) | Why the Mac currently runs | Required evidence before rewiring |
| --- | --- | --- |
| `qualify-production-apps.yml:41` `parlor-build-macos` | Default dispatch selects Parlor. Both guest consumers need its Xcode-built app. | Option A artifact from the original Swift host with Compose resources and correct framework IDs. Verify launch without the historical generated-host trap, then eight UI checkpoints and the independent 2/3/4/6-device roster/reconnect gates. Historical Ubuntu trial `47533233397` installed and trapped after 5.9 s. |
| `qualify-production-apps.yml:772` `nativecmpkit-build-macos` | Selected app or `all` supplies the guest journey. | Original Swift host, linked `nskeyvalueobserving` Objective-C cinterop, typing, sheet dismissal, WKWebView navigation and JS with the same Ubuntu artifact. Historical stock Linux compilation skipped the Apple binding. |
| `qualify-production-apps.yml:835` `passvault-build-macos` | Selected app or `all` supplies the secured-input journey. | Link the actual `rawSodium` and Room BundledSQLite paths, qualify secure focus, canary redaction and strict onboarding/backup gates. Historical Gradle result skipped Apple cinterop. |
| `qualify-production-apps.yml:899` `veyra-build-macos` | Selected app or `all` supplies the existing guest journey. | Closest to promotion. Historical Ubuntu xcross run `47507512619` produced an arm64 simulator bundle. The seven-checkpoint runtime receipt `47513922059` came from the Mac-built artifact. Verify Option A original host and assets, native media/download state, Room/SQLite reopen and persistence with the Ubuntu-built app before changing the default. |
| `qualify-production-apps.yml:963` `kira-build-macos` | Selected app or `all` supplies the guest journey and SQLite3MC link proof. | Option A original host with the real SQLite3MC archive and cinterop. Verify symbol/archive-member linkage, tabs, live theme change, Keychain readback and the provider flow. Historical Apple link/runtime run `47517870556` left protected-storage and other strict gates unresolved. |
| `private-xcode-registry-handoff.yml:116` `stage` | Warm `ensure` skips staging. Explicit `stage`, `rotate`, a cache miss or forced restage can schedule `xcode-27`. Native XCUITest staging optionally builds an Apple comparison input. | Supply authorized `Xcode_27.2.xip` build `27B52` via the protected `xcode-ingest` environment's HTTPS input or the supported private encrypted GHCR/artifact sources. Set the trusted XIP SHA-256. Run `linux-native-xcode-store.yml` on Ubuntu with version, XAR integrity, Apple package trust, payload and disk checks. Qualify the candidate with its real consumers before promotion. |

The Linux ingest workflow and script already exist. Their `sealed-ios-xctrunner` payload is deliberately iOS-only. It includes the iPhoneOS and iPhoneSimulator SDKs, the signed `XcodeSystemResources.pkg`, a toolchain subset and the Apple XCTest runner template. That does not cover the macOS SDK used by `x86sim-branch-verify.yml` for simax compilation or the optional native-built XCUITest executable. Keep their current verified input until each dependency has its own Linux replacement or explicit Apple oracle. The iOS runtime `27.2 (24B8117)` is fetched separately. Historical cold store seed: 91 s wall, 79 s Apple job, 68 s staging. Warm ensure: 10 s wall, 7 s Ubuntu job, 2 s check, zero Apple jobs. [Cold run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47539808916) · [Warm run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47540319175)

## Option A qualification and promotion

- `qualify-option-a-apps.yml` already runs entirely on Ubuntu for Veyra, Parlor, NativeCmpKit, PassVault and KiraBot. At the audited commit the app phase exports `<app>-ubuntu-sim-app` with `simulator-app.tar`, `app.sha256` and `build-receipt.json`. The framework phase exports a separate receipt. `qualify-apps-uita.yml` defaults to `ubuntu-option-a` and resolves each producer from `QUALIFICATION_UITA_HANDOFFS`. It has an explicit `macos-reference` input and operates on Ubuntu in every mode. Parlor multiplayer also defaults to Option A. The inspected source demonstrates wiring. It does not confirm live handoff configuration or successful original-host acceptance.
- Capture the exact xtool/x86Sim image digest and revision, private SDK digest, app source commit, original host and resource hashes, linked Mach-O and app signing facts alongside the UITA result. Confirm each per-app promotion gate independently. Keep experimental xcross results labeled transitional. The Linux cinterop matrix is Kotlin 2.4.10/2.4.20/2.4.21 × `ios_arm64`/`ios_simulator_arm64`. A successful task invocation alone does not establish KLIB ABI, final linkage, or simulator behavior.
- Verify the four patch proposals in GitHub Actions. Check ordinary and explicitly opted-in inventory/transfer dispatches. For runtime, cover fresh plain, C interop, graphics, two-runner shared-artifact and prior-run reuse, checking the exact archive hash and runtime evidence. Verify the C marker and graphics telemetry where enabled. For the device fixture, use `tool=xcross`, `xcross_target=iphone`, `xcross_product=framework`, and `xcross_prebuilt_cinterop=true`. Compare KLIB target, packaged framework platform, and `qualificationCSeed` to the recorded Xcode contract. Capture runner labels, component prep, build, runtime and wall-clock durations. Continue the independent app/SDK gates while those runs execute.

## Linux SDK and decrypted Apple component cleanup

A shell `EXIT` trap applies to its own process. An `always()` workflow step provides job-final cleanup for inputs intentionally shared between steps. An input archive trap cannot cover a separate extracted installation. The helper `scripts/setup/receive-xcode-registry.sh` removes the age identity, registry config, and ciphertext on exit, deliberately leaving the decrypted `artifact.zip` for its caller. The table includes extracted Apple simulator support even where it does not contain a compiler SDK. Workflows without an Apple SDK or encrypted component input have no corresponding directory to remove.

| Ubuntu workflow or path (cross-mac) | Static cleanup finding |
| --- | --- |
| `compose-soak-30m.yml`, `mtlvk-paired-ab.yml`, `compose-multidevice-soak.yml` fixture producers, and inherited `compose-multi-device.yml` | `build-compose-graphics-fixture-ubuntu.sh` traps its whole temp root, including the SDK, config, private input, and project. Runtime steps trap the component input directory. The separate multi-device soak also explicitly removes its job-owned simulator tree. The soak and paired A/B runtime steps extract to `X86SIM_APPLESIM` and do not explicitly remove that output tree. |
| `linux-native-xcode-store.yml` | The ingest script traps its private working directory and any allocated ephemeral storage, with INT and TERM handlers that exit. The persistent encrypted output is kept. |
| `qualify-option-a-apps.yml` | `integrations/option-a/qualify.sh` traps a private root containing the decrypted handoff, Xcode tree, installed SDK config, compiler working state and app source. Only the allowlisted app artifact and receipt leave that root. |
| `x86sim-branch-verify.yml`, `xtool-integration-hosted.yml`, `xtool-ipa-signing-qualify.yml` | SDK staging and private scratch use EXIT cleanup. The xtool Bats SDK path runs inside a `docker compose run --rm` Actions container and the IPA script scopes installed SDK config to the cleanup root. |
| `linux-x86sim-runtime.yml` | EXIT removes the receive archive and the extraction step removes its input directory. The final `always()` step removes raw Xcode and XCTest staging. It does not explicitly remove all installed SDK copies. The development path references `$HOME/.config/swiftpm/swift-sdks/darwin.artifactbundle`, and the XIP path traps the downloaded archive while `dev setup sdk` can install components separately. `X86SIM_APPLESIM` also survives that explicit cleanup. |
| `linux-hosted-xcode-sdk.yml` | **Gap.** EXIT removes `$RUNNER_TEMP/sdk-input.*` while the extracted `/mnt/qualification/Xcode.app` and installer outputs persist across steps with no final cleanup in the audited source. The draft covers the staged directory and known SDK install paths. |
| `linux-apple-sdk-builds.yml` | **Gap.** The downloaded XIP is removed only after SDK installation succeeds. The build script uses `/mnt/qualification/home` for the installed SDK and lacks EXIT or job-final removal of that tree. An install failure can also leave the XIP. |
| `x86sim-capabilities-qualify.yml` | The fixture trap removes raw SDK staging and helper build scratch, but the helper runs `xtool sdk install --slim` without a private `XDG_CONFIG_HOME` or explicit removal of its SwiftPM SDK install. Runtime traps its component archive directory and leaves extracted `X86SIM_APPLESIM`. |
| `linux-cinterop-qualify.yml`, `x86sim-keychain-probe.yml` | EXIT removes raw SDK, temp input, and compile scratch. The simulator support output lives under `X86SIM_APPLESIM` across steps and lacks explicit deletion. |
| `remote-endurance-1000.yml`, `remote-interaction-benchmark.yml` | EXIT covers archive staging and Xcode.app after the build step. Their `always()` cleanup removes residual raw SDK even when the build is skipped or fails. The installed simulator support directory is separate and lacks explicit deletion. |
| `qualify-production-apps.yml` | The shared xcross Linux trial scopes config/cache under `/mnt/qualification` and explicitly removes and checks that root in `always()`. The shared guest cleanup removes the component input directory and app handoff. The extracted `X86SIM_APPLESIM` support tree is outside that cleanup. |
| `qualify-apps-uita.yml`, `parlor-multiplayer-qualify.yml` | Component staging is trapped. Acceptance has an `always()` cleanup for `/mnt/x86sim` and private handoff state. Multiplayer stops its guests and removes the job-owned `X86SIM_ROOT`, which contains the extracted support. |
| `linux-x86sim-official-action.yml` | EXIT and `always()` cover the archive and input directory. The job deliberately retains components past preparation for the action/pool tests. The final removal of the input directory does not cover all installed support destinations. |
| `mesa-root-cause-ab.yml`, `mesa-thread-matrix.yml` | Extraction traps the component input directory. Both leave `X86SIM_APPLESIM` to runner teardown. In the thread matrix the initial receive step traps files only. A failure before extraction may still leave the unpacked package and checksum without a final-stage removal. |
| `private-xcode-registry-handoff.yml` Ubuntu jobs, `private-container-transfer-probe.yml` Ubuntu jobs, `xcode-27-input-probe.yml` Ubuntu job | No decrypted SDK tree on these jobs. They respectively check/delete encrypted inventory, handle synthetic text, or probe anonymous access. |

For the cleanup follow-up, scope each compiler installation to a workflow-owned root. Put same-step consumers and their directory under one EXIT handler. For cross-step SDK and simulator data, add an unconditional final cleanup after guest stop/diagnostics, independent of optional reporting, and verify absence of each raw and installed path on failure as well as success. Retain the verified encrypted GHCR component store.

## Complete workflow census

`A` = Ubuntu default with opt-in Apple reference. `B` = Apple reference or native CI. `C` = portable draft. `D` = blocked cutover. `Linux` covers locally defined Ubuntu runner paths. The job count includes reusable calls and excludes matrix replication.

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
| `linux-hosted-xcode-sdk.yml` | `workflow_dispatch` | 5 | B, C, Linux |
| `linux-link-control.yml` | `workflow_dispatch` | 1 | Linux |
| `linux-native-xcode-store.yml` | `workflow_dispatch` | 1 | Linux |
| `linux-resources-qualify.yml` | `workflow_dispatch` | 1 | Linux |
| `linux-sdk-free.yml` | `workflow_dispatch`, `push` | 1 | Linux |
| `linux-swift-bootstrap.yml` | `workflow_dispatch` | 1 | Linux |
| `linux-ui-test-actions.yml` | `workflow_dispatch` | 2 | Linux |
| `linux-x86sim-development.yml` | `workflow_dispatch` | 1 | Linux |
| `linux-x86sim-jit.yml` | `workflow_dispatch` | 1 | Linux |
| `linux-x86sim-official-action.yml` | `workflow_dispatch` | 1 | Linux |
| `linux-x86sim-runtime.yml` | `workflow_dispatch` | 6 | B, C, Linux |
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
| `private-container-transfer-probe.yml` | `workflow_dispatch` | 3 | C, Linux |
| `private-xcode-registry-handoff.yml` | `workflow_dispatch` | 3 | D, Linux |
| `qualify-apps-uita.yml` | `workflow_dispatch` | 1 | Linux |
| `qualify-option-a-apps.yml` | `workflow_dispatch` | 2 | Linux |
| `qualify-production-apps.yml` | `workflow_dispatch` | 21 | D, Linux |
| `release-crash-symbolication.yml` | `workflow_dispatch` | 2 | B, Linux |
| `remote-endurance-1000.yml` | `workflow_dispatch` | 2 | Linux |
| `remote-interaction-benchmark.yml` | `workflow_dispatch` | 2 | Linux |
| `runner-inventory.yml` | `workflow_dispatch`, `push` | 1 | C, Linux |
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

### xtool

| Workflow | Events | Jobs | Runner coverage |
| --- | --- | ---: | --- |
| `build.yml` | `push`, `pull_request` | 3 | B, Linux |
| `homebrew.yml` | `release` | 1 | Linux |
| `integration.yml` | `push`, `pull_request`, `workflow_dispatch` | 1 | Linux |
| `release.yml` | `push` | 4 | B, Linux, external Docker call |
| `swiftlint.yml` | `push`, `pull_request` | 1 | Linux |
| `upstream-sync.yml` | `schedule`, `workflow_dispatch` | 2 | Linux |

### x86sim

| Workflow | Events | Jobs | Runner coverage |
| --- | --- | ---: | --- |
| `build.yml` | `workflow_call` | 1 | Linux |
| `ci-action.yml` | `pull_request`, `push` | 1 | Linux |
| `ci.yml` | `push`, `pull_request`, `workflow_dispatch` | 2 | Linux, including local build call |
| `release.yml` | `push`, `workflow_dispatch` | 2 | Linux, including local build call |
| `upstream-sync.yml` | `schedule`, `workflow_dispatch` | 2 | Linux |

### metal2vulkan

| Workflow | Events | Jobs | Runner coverage |
| --- | --- | ---: | --- |
| `ci.yml` | `push`, `pull_request` | 1 | B, Linux |

