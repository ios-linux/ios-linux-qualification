# Compatibility evidence

The public workflow records each claim only for the runner, tool release, input path and workload exercised. See the [qualification checklist](../../QUALIFICATION_CHECKPOINT.md) for pending configurations.

| Capability | Standard Ubuntu | Standard macOS ARM64 |
| --- | --- | --- |
| Objective-C compile-only Mach-O | Verified with Clang 18 on x86-64 and ARM64 | Outside this specific probe |
| Stock original-source Kotlin/Native Apple-target KLIB | Verified on Linux x86-64 for three targets without cinterop | Stock supported host; outside this specific probe |
| Stock Kotlin/Native Apple-target final binary | The stock compiler documents macOS for Apple binary production. The xcross toolchain separately built the original iPhone framework and app. | Original Kotlin/Native arm64 simulator framework linked to a Swift app. |
| xtool simulator build | xtool 1.24.0 produced an arm64 simulator app with the imported Xcode 27.2 SDK. Native end-to-end SwiftUI interaction is under test. | Synthetic SwiftUI build and execution verified on iOS 26.2. |
| x86Sim development | v0.10.2 imported Xcode 27.2 SDK resources and built `Verify.app` in its development verification. | Apple Xcode references build native arm64 simulator apps. |
| iOS 27.2 boot and UIKit | Home, Settings, original UIKit install, launch, rendered state and native touch verified with Mesa. A 420-second no-frame threshold kept the watchdog enabled. | Matched iPhone 17 Pro reference verified UIKit startup marker and rendering on iOS 27.2. |
| Original Compose | xcross v2.1.3 built the iPhone app. The macOS-built simulator artifact rendered and exposed a native button on x86Sim. The interaction check is in progress. | Original framework linked, started and rendered on the iOS 26.5 reference. |
| Native ui-test-actions | The pinned downstream patch passed authenticated lifecycle, native UIKit accessibility tap and screenshot on real iOS 27.2. | Original AXe route verified. |
| XCUITest | The longer-budget retry passed the original native SwiftUI interaction, secure-field check and expected assertion. XCTest support files were prepared privately on hosted macOS. | Native interaction, secure-field check and injected failure verified in the scoped reference. |
| Multi-device | Two devices ran simultaneous isolated UIKit workloads after a peer admission override. Larger counts and multiplayer remain open. | Two concurrent synthetic app sandboxes with distinct marker state verified. |

The verified Ubuntu inputs came from a short hosted macOS component preparation job and Apple's official iOS runtime catalogue. The Ubuntu runner performed the qualified builds and execution. The build-only benchmark and runtime measurements use separate endpoints and document their sample counts. Formal production adoption remains deferred.

[Evidence](../../EVIDENCE_INDEX.json) · [Current status](../../STATUS.md) · [Xcode input](../research/xcode-input.md) · [Runtime measurements](../performance/ios-27-2-runtime.md) · [Kotlin/Native supported hosts](https://kotlinlang.org/docs/native-target-support.html)
