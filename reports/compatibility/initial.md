# Compatibility evidence

The public workflow records each claim only for the runner, tool release, input path and workload exercised. See the [qualification checklist](../../QUALIFICATION_CHECKPOINT.md) for pending configurations.

| Capability | Standard Ubuntu | Standard macOS ARM64 |
| --- | --- | --- |
| Objective-C compile-only Mach-O | Verified with Clang 18 on x86-64 and ARM64 | Outside this specific probe |
| Stock original-source Kotlin/Native Apple-target KLIB | Verified on Linux x86-64 for three targets without cinterop | Stock supported host; outside this specific probe |
| Stock Kotlin/Native Apple-target final binary | The stock compiler documents macOS for Apple binary production. The xcross toolchain separately built the original iPhone framework and app. | Original Kotlin/Native arm64 simulator framework linked to a Swift app. |
| xtool simulator build | xtool 1.24.0 built the original SwiftUI app from source on Ubuntu with privately staged Xcode 27.2 inputs. x86Sim installed it and a native tap changed its state. | The earlier SwiftUI baseline passed on iOS 26.2. |
| x86Sim development | The SwiftPM verification app and an Xcode project built. The default Swift Build engine failed at `CreateBuildOperation`; `xcbuild` linked an arm64 simulator executable after the fixture added a Frameworks phase. Unchanged workspaces remain open. | Xcode 27.2 built and executed the native UIKit reference. |
| iOS 27.2 boot and UIKit | Home, Settings, original UIKit install, launch, rendered state and native touch verified with Mesa. A 420-second no-frame threshold kept the watchdog enabled. | Matched iPhone 17 Pro reference verified UIKit startup marker and rendering on iOS 27.2. |
| Original Compose | xcross v2.1.3 built the iPhone app and the original SwiftUI scene host. x86Sim converted it and verified rendering and native interaction. UIKit rejects the older generated Objective-C host. The hosted macOS-built app also returned the expected C value through Kotlin to Swift in an Ubuntu guest. | The native Compose framework linked and rendered in the baseline. The original Kotlin/Native test executable passed two tests and propagated an injected failure on iOS 27.2. |
| Native ui-test-actions | The pinned downstream patch passed native UIKit interaction, two same-runner authenticated clients, and redaction of the configured SwiftUI secure field. One matched solo session provided 15 fresh observations and screenshot timing. | AXe passed the matched native iOS 27.2 workload with 15 observations. |
| XCUITest | The longer-budget retry passed the original native SwiftUI interaction, secure-field check and expected assertion. XCTest support files were prepared privately on hosted macOS. | Native interaction, secure-field check and injected failure verified in the scoped reference. |
| SwiftPM XCTest and Swift Testing | The renamed fixture compiled on Ubuntu, passed one case per framework, skipped one case and recorded the injected assertion in JUnit with exit 1. Uses the private simulator SDK and test support. | The same source passed one XCTest and one Swift Testing case, skipped the disabled case and recorded the injected assertion with exit 65. |
| Multi-device | Two devices ran simultaneous, isolated authenticated UIKit workloads after a peer admission override. Two guests also completed checked TCP exchanges on the same runner. Coordinated interactions across runners, discovery, and six- and twelve-device counts remain open. | Two concurrent synthetic app sandboxes with distinct marker state verified. |

Ubuntu performed the verified native builds and execution. The SDK and selected simulator components came from short private hosted macOS preparation jobs, and Ubuntu downloaded the runtime from Apple's catalogue. Hybrid runs also depended on the build host that produced their specific application or test binary. Current coverage includes both ARM64 Linux CLI checks, with app builds and simulator runtime on that host still open. Physical devices, distribution, production application replacement and formal production adoption remain deferred.

| Decision | Current evidence |
| --- | --- |
| Linux iOS build coverage | Swift, SwiftUI, Objective-C and UIKit simulator binaries were built from source on Ubuntu with the privately staged SDK. Unchanged Xcode projects and workspaces remain open. |
| Linux final KMP and Compose products | xcross produced and packaged an arm64 iPhone app from the original Kotlin source and the SwiftUI scene host. x86Sim verified simulator conversion, rendering and native interaction. The direct simulator build and stock Kotlin/Native Apple executable support on Linux remain separate. |
| Artifact and release scope | Valid simulator metadata and execution were observed in the passing native app runs. xcross produced an arm64 iPhone-target build. Stock iPhone installation, physical signing, and distribution archives are deferred. |
| Linux CI replacement | The tests qualify a synthetic subset of PR jobs. Repeated full-pipeline timing, reliability, actual workload cost, and larger simulator counts remain open. Production verification and release decisions are deferred. |

[Compatibility CSV](matrix.csv) · [Compatibility JSON](matrix.json) · [Evidence](../../EVIDENCE_INDEX.json) · [Current status](../../STATUS.md) · [Xcode input](../research/xcode-input.md) · [Runtime measurements](../performance/ios-27-2-runtime.md) · [Kotlin/Native supported hosts](https://kotlinlang.org/docs/native-target-support.html)
