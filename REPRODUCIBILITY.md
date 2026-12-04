# Reproducibility

Use GitHub Actions for all installations, builds, checks, tests and measurements. From the repository's Actions tab, choose the workflow and dispatch it on the desired revision. For example, use `gh workflow run runner-inventory.yml -R ios-linux/ios-linux-qualification --ref main`.

| Workflow | Runner labels | Evidence |
| --- | --- | --- |
| Runner inventory | ubuntu-24.04, ubuntu-24.04-arm, macos-15 | Image, OS, CPU, memory, disk, namespace and graphics observations |
| Linux SDK-free object feasibility | ubuntu-24.04, ubuntu-24.04-arm | Clang provenance, compile measurements, Mach-O records and synthetic object files |
| Stock Kotlin Native Apple-target KLIB | ubuntu-24.04 | Original Kotlin source, compiler provenance, KLIB inspection and checksums |
| Upstream package integrity | ubuntu-24.04 | Release digest verification, archive inventory, unprivileged CLI and xcross build attestation |
| macOS native accessibility reference | macos-15 | Passing XCUITest and captured injected failure |
| macOS Kotlin and Compose reference | macos-26 | Static framework provenance, Swift app build and simulator observations |
| ui-test-actions macOS loopback reference | macos-15 | Native backend identity, authenticated interaction assertions and synthetic screen |
| macOS simulator reference | macos-15 | Xcode, SDK and runtime provenance, build log, Mach-O inspection, app marker and screenshot |
| Ubuntu iOS 27.2 build and runtime | ubuntu-24.04 | x86Sim home frame, UIKit install and launch, native accessibility snapshots, frame timestamps, guest diagnostics and cleanup |
| ui-test-actions Ubuntu contract | ubuntu-24.04 | Pinned upstream session, patched backend, HTTP authentication and deterministic CLI fixture |
| Hosted Xcode SDK builds on Ubuntu | ubuntu-24.04 | Independent xtool, xcross and x86Sim development logs and binary provenance |
| Xcode 27.2 matched UIKit reference | xcode-27 ARM64 | Same source and iPhone 17 Pro with the iOS 27.2 runtime, stage timings and app marker |

Download the run artifact and match its run ID, attempt, source commit and image to the evidence index. Runner images may roll between dispatches. The macOS reference selects the latest installed compatible iPhone pairing and records the runtime and build that it actually used. Pin the Xcode and runtime pairing before using it in a matched benchmark.

## Verified Ubuntu simulator configuration

The working iOS 27.2 path uses x86Sim v0.10.2, Mesa llvmpipe and `boot_experiment=extended-watchdog`. Enable `component_package`, `software_vulkan` and `early_frame_capture` after configuring the expiring signed package handoff. The extended configuration allows 420 seconds before the watchdog's no-frame decision. It preserves the watchdog's idle and input checks. The workflow builds the original UIKit fixture on Ubuntu and captures native screenshots and accessibility. [Input preparation](reports/research/xcode-input.md) · [Verified run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47273026017)

The same runtime workflow runs the patched `ui-test-actions` session after the UIKit interaction. Enable the optional hybrid Compose, XCUITest, two-device, xtool or restart experiment to collect evidence for those scopes. Start from the [checkpoint](QUALIFICATION_CHECKPOINT.md) to see the latest tested outcome and avoid duplicating active experiments. [Patched automation reproduction](integrations/ui-test-actions/README.md)

For the Ubuntu-built Compose app, dispatch `linux-x86sim-runtime.yml` with `component_package=true`, `software_vulkan=true`, `early_frame_capture=true`, `xcross_app=true`, `xcross_swift_host=true`, `compose_app_jit=true`, and `boot_experiment=no-watchdog`. Use the private signed simulator and SDK handoff. xcross discovers the original SwiftUI scene host and builds the original Kotlin controller for the iPhone target. x86Sim converts that build to the simulator platform at install. Check the original and installed Mach-O records, the Compose startup marker, and both captured frames and native trees. [Verified run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47290209385/artifacts/15820359637)

Set `compose_app_jit=interaction` on that configuration to exercise the additional Compose surface. The workflow checks native list rows after a swipe, dialog open and close, intermediate animation callbacks and initial and final drawing colors. The reference semantics test uses `macos-kmp-tests.yml` with `kmp_test_suite=compose-ui` and `kmp_source_info=noop`.

With the private simulator and SDK handoff, set `swiftpm_tests=true` to build the SwiftPM XCTest and Swift Testing fixture. Set `swiftpm_tests=failure-modes` for crash, timeout and empty-selection checks. Select `swiftpm_tests=guarded-selection` to verify that CI rejects an empty JUnit run while accepting an explicitly selected passing test. Select `swiftpm_tests=xcode-project` or `swiftpm_tests=xcode-workspace` to try the default Swift Build engine and its xcbuild fallback, then run the resulting SwiftUI executable in the same Ubuntu job. The latter publishes build engine logs, Mach-O metadata and runtime observations. Set `xtool_app=mixed` for the Swift, Objective-C and C++ fixture.

Dispatch `linux-hosted-xcode-sdk.yml` with `tool=xtool-arm64` and the private SDK handoff to build the original SwiftUI app on `ubuntu-24.04-arm`. The workflow records the host, native Swift target and output Mach-O. [ARM64 build](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47304783554)

For coordinated UI workloads, set `distributed=true` for two runners or `distributed=3` for three, with one guest per runner and `boot_experiment=no-watchdog`. The artifact barrier verifies distinct run-scoped runner hashes and identical fixture source hashes before authenticated interactions start. Each runner downloads the private input in its setup step. [Verified two-runner trial](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47299179311)

Use `distributed=3-fresh` to synchronize after installing the original fixture on each guest. The authenticated client sends the first launch after the barrier and verifies a native counter change. This mode measures coordination and the first interaction. The `distributed=3` mode adds an app restart before the authenticated interaction.

Use `distributed=4-recover`, `6-recover`, `8-recover` or `12-recover` with `boot_experiment=v0.11.0-no-watchdog-software-compositing` for a one-guest-per-runner progression. Use `ui_latency=3-colocated` or `4-colocated` instead for single-runner density, with the same software compositor. The co-resident trial uses a 13 GiB guest memory cap, a 5 GiB admission floor and a bounded load wait. [Fanout evidence](reports/performance/simulator-fanout.md)

The `12-retry-recover` mode gives each authenticated client 180 seconds from the latest guest readiness marker and permits two bounded relaunch attempts. It still checks the native zero state before a synchronized tap and requires the exact result and screenshot. [First twelve-guest run](evidence/results/x86sim-twelve-ready-nine-native-interactions.json)

Use `xtool_app=storage` with the private simulator and SDK handoff to run the original Swift storage fixture on x86Sim. Set `storage=true` on `macos-xcode-27-reference.yml` to run the same Swift source on macOS ARM64. Both publish per-launch observations and checked outcomes for persistence and hashing.

For two-guest networking, use the private simulator handoff and set `peer_staged_boot=true`. Use `peer_network=true` for checked request and reply frames on a supplied TCP endpoint. Use `peer_network=bonjour` to test publication and lookup by service name from both guests. [Direct TCP run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47295464997/artifacts/15822719752)

Use `peer_network=multipeer` with the v0.11.0 software-compositing boot experiment for discovery, invitation and a reliable encrypted state exchange in two x86Sim guests. Use `multipeer=true` in `macos-two-devices.yml` for the same source on the matched Apple simulators. Use `peer_network=android` for the distinct same-runner TCP route. The job installs the platform tools, emulator and API 35 image before checking KVM acceleration. It compiles the original Android client and checks four exchanges with the iOS app over the emulator's host loopback alias. [Apple local-network guidance](https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy) · [Android SDK package installer](https://developer.android.com/tools/sdkmanager) · [Android network addresses](https://developer.android.com/studio/run/emulator-networking-address)

For the verified v0.11.0 idle configuration, set `ui_latency=soak` and `boot_experiment=v0.11.0-no-watchdog-bundled-lavapipe` with `software_vulkan=true`. The runner selects the AppImage's bundled Mesa CPU Vulkan driver and limits llvmpipe to one thread. The job saves all 12 per-stage snapshots and the final screenshot. [Verified six-minute run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47341538823/artifacts/15845792561)

Use `ui_latency=soak-30m` with the software-compositing boot experiment for the verified Ubuntu 60-sample series. Use `soak=true` and `axe_one_shot=true` in `macos-xcode-27-reference.yml` for the matched Apple series. The optional `soak_stabilize=true` starts a separate Apple trial, records preflight latency and waits for three consecutive native counter observations before the 30-minute clock starts. [Ubuntu series](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47357382475/artifacts/15854479548) · [Apple series](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47388980755/artifacts/15872683780)

Use `ui_latency=background` with the signed simulator handoff and the software-compositing boot experiment. The Apple companion uses `background_probe=true` in `macos-xcode-27-reference.yml`. The UIKit fixture acquires a background task assertion while active, opens Settings through the simulator, writes an exact synthetic payload at least seven seconds after entering the background, then checks same-process foreground resume and native accessibility. [UIKit background execution](https://developer.apple.com/documentation/uikit/extending-your-app-s-background-execution-time)

For the matched Compose pipeline, use `xcross_app=simulator` and `compose_app_jit=benchmark` with the signed SDK and simulator handoff and the v0.11.0 Mesa boot experiment. The Apple companion is `macos-compose.yml` with `benchmark=true`. Both workflows build the original source, require native Compose counter values 42 and 43 around an authenticated tap, check the two frames with the same pixel checker, and retain 15 fresh native observations and the source hashes.

Use the combined private SDK and simulator handoff for the original `swiftpm_tests=xcode-network` fixture. Its positive test requires both the negative default trust result and a successful HTTPS request with the fixture CA and the exact body. The `xtool_app=network-before-boot` mode compiles the same application source with xtool before the guest starts. [Independent x86Sim development result](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47339817311/artifacts/15846563845)

Use `xtool_app=network-websocket` or `xtool_app=network-udp` with the private SDK and simulator handoff for the two runner-loopback transport fixtures. Use `network_websocket=true` or `network_udp=true` in `macos-xcode-27-reference.yml` for the Apple comparison. The WebSocket path retains the original HTTPS trust checks. UDP logs the 16-, 240- and 1200-byte datagrams and round-trip times from the iOS client.

Use `xtool_app=frameworks-audio` with the same handoff for the synthetic microphone experiment. The Ubuntu workflow injects a 733 Hz input through x86Sim's local audio tap, records with `AVAudioRecorder` and publishes sample counts and frequency measurements. Use `hardware_inventory=true` in `macos-xcode-27-reference.yml` to compare the camera and Core Motion availability markers. [x86Sim audio architecture](https://github.com/x86sim/x86sim/blob/v0.11.0/docs/ARCHITECTURE.md#audio-simaudio) · [Apple AVAudioRecorder](https://developer.apple.com/documentation/avfaudio/avaudiorecorder)

Use `xtool_app=frameworks-video`, `compose_fixture_run=47377168515`, `software_vulkan=true` and `boot_experiment=v0.11.0-no-watchdog-one-render-thread` to rerun the verified Ubuntu playback check. On Apple, `video=true` builds the same original two-color H.264 fixture using the checked encoder and verifies its decoded frames. [Matched decoding evidence](evidence/results/matched-h264-decoding-and-rendering.json)

The same Ubuntu workflow exposes `swiftpm_tests=xcode-interface-builder` for the original storyboard and XIB, `xcode-extension` for the stock Share extension embed phase, and `xcode-extension-script` for the xcbuild directory dependency workaround. Reproduce the Apple checks with `macos-interface-builder.yml` or `macos-xcode-27-reference.yml` and `share_extension_ui=true`. The Share sheet trial reports screenshot text recognition separately from app accessibility.

Dispatch `upstream-packages.yml` with `stable_audit=true` to check release commits, GitHub release metadata, downloaded digests, archive inventories and available attestations on standard Ubuntu. That mode runs the checks without launching the downloaded tool binaries.
