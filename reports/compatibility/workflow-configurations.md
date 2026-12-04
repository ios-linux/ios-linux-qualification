# Workflow qualification by configuration

Standard Ubuntu can build and test selected original iOS, Kotlin/Native and Compose workloads. The qualified Linux paths use Xcode 27.2 SDK or simulator support prepared on a standard hosted Mac. For the tested runtime, Ubuntu retrieves iOS 27.2 build `24B8117` directly from Apple. Retain the Apple reference for deployment, distribution, production validation and any simulator behavior still missing from the Linux evidence. [Input provenance](../research/xcode-input.md) · [Requirement ledger](../../REQUIREMENTS_TRACEABILITY.csv)

| Configuration from the brief | Build, run and evidence | Remaining dependency or limitation |
| --- | --- | --- |
| A. Current production | Deferred. Existing production workflows and applications were outside the authorized technical phase. | Requires a separately authorized private workload and a deployment baseline. |
| B. Matched Apple reference | Standard macOS ARM64, Xcode 27.2 and native iOS 27.2 build `24B8117`. Original UIKit, SwiftUI, Kotlin and Compose ran in CoreSimulator. AXe provided native tree, tap, and capture measurements. [Matched performance](../performance/ios-27-2-runtime.md) | Several long-run AXe observations failed. Python and Pillow dependency drift also caused two known setup failures. |
| C. Independent xtool | xtool 1.24.0 on Ubuntu x86-64 and ARM64 generated original arm64 iOS Simulator Mach-O executables with a private Xcode 27.2 SDK. The x86-64 binary independently verified a UIKit/SwiftUI path and native frameworks. [x86-64 xtool](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47346920973) · [ARM64 xtool](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47304783554) | Stable xtool reports SDK 17.0 in some `LC_BUILD_VERSION` commands. The 2.0 beta comparison corrected the metadata in two build-only fixtures. Release and device credentials are deferred. |
| D. Independent x86Sim development and runtime | v0.11.0 built original SwiftUI, Xcode workspaces, assets, extensions, and an arm64 simulator Compose app on Ubuntu x86-64. It verified rendering and native input. [SwiftUI project](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47324313972) · [Integrated Kotlin and Compose](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47364248114) | Swift Build failed at `CreateBuildOperation`; the qualified Xcode project path uses xcbuild. The runtime release is x86-64 only. |
| E. Independent xcross compilation | Patched xcross v2.1.3 produced the original arm64 simulator and iPhone targets from Kotlin source on Ubuntu x86-64. It built native Swift interop and original local and third-party C or Objective-C inputs. [Kotlin and Compose stages](../research/kotlin-compose.md) | The direct simulator path uses the compiler overlay and ad-hoc simulator linker-signing changes. The pinned Compose host implementation rejects Linux ARM64. |
| F. xtool plus x86Sim | xtool built the original SwiftUI simulator app on Ubuntu. x86Sim installed it and verified a native tap and state change. The authenticated integration also verified real native secure-field behavior on an original xtool app. [Combined SwiftUI run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47281418208) · [Secure field](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47294952563) | XCTest support and XCUITest build provenance vary by fixture. Refer to the recorded configuration before attributing those results to xtool. |
| G. xcross plus x86Sim | The Ubuntu-built direct arm64 simulator app verified Compose frames, semantics, animations, gestures and native input. The separate iPhone-target build also ran after simulator conversion and the scene-host correction. [Direct simulator build](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47316608374) · [Converted device app](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47290209385) | The render driver matters. The previous bundled Mesa appearance fixture faulted. The runner Mesa retry passed the original appearance workload. |
| H. macOS Kotlin framework, Ubuntu app link | Standard macOS compiled the original Kotlin static and dynamic framework variants. Standard Ubuntu compiled the original Swift host and linked each framework into a working arm64 simulator app. Both passed native taps and pixel checks. [Hybrid evidence and timings](../research/kotlin-compose.md) | The static SwiftPM route using `-all_load` failed on duplicate Skia symbols. The explicit xcbuild target links the exact same static archive. The dynamic route uses bundled xtool. |
| I. macOS application build, Ubuntu testing | Native macOS built one original Compose app archive. Two independent standard Ubuntu runners verified its digest, installed it, and passed authenticated native 42-to-43 taps and both frames. A separate macOS-built test bundle passed a positive XCUITest and reported an injected failure in the Ubuntu guest. [Hybrid Compose on two runners](../../evidence/results/ios-27-2-hybrid-compose-two-ubuntu-runners.json) · [Hybrid XCUITest](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47277343954) | Reproduce with `hybrid_compose=true`, `compose_app_jit=hybrid-two-runners`, `component_package=registry`, `software_vulkan=true` and `boot_experiment=v0.11.0-no-watchdog`. The Ubuntu job intervals overlapped. Each app executed its UI workload as soon as it was ready. |
| J. Evidence-supported configuration | One software-composited Ubuntu UIKit guest passed the `ui-test-actions` 30-minute workload. Twelve hosted runners passed coordinated native taps and screenshots. Separate Compose workloads passed with Mesa, and the pinned Swift fallback now verifies signatures on both Ubuntu architectures. [Soak](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47357382475) · [Fanout](../performance/simulator-fanout.md) · [Swift bootstrap](../../evidence/results/swift-6-4-3-signed-hosted-bootstrap.json) | Software compositing qualifies the tested UIKit workloads. Metal-dependent tests require their separately verified rendering setup. Twelve-runner repeatability and long-duration load remain open. |

## Reproduce the dependency boundary

```mermaid
flowchart LR
    Config[Original application source] --> Apple[Xcode and CoreSimulator on macOS ARM64]
    Apple --> AppleTests[Reference native assertions and AXe]
    Mac[Hosted macOS Xcode components] --> Staged[Private encrypted handoff]
    Staged --> Swift[Ubuntu xtool or x86Sim development build]
    Staged --> Kotlin[Ubuntu xcross Kotlin and Swift build]
    Config --> Swift
    Config --> Kotlin
    Apple --> Hybrid[Hybrid synthetic app or framework]
    Hybrid --> Swift
    Hybrid --> Guest
    Swift --> Guest[x86Sim arm64 iOS guest on Ubuntu x86-64]
    Kotlin --> Guest
    CDN[Apple runtime catalogue] --> Guest
    Guest --> Tests[Native test assertions and authenticated ui-test-actions]
```

## Version changes

Pin every comparison to its exact tool release, source revision, SDK build, runtime build, runner architecture and application fixture hash. For a version change, repeat the signed archive and dependency checks before promotion. Verify a simulator Mach-O binary, a native positive and negative test, and stage the original Compose app through render and a native state transition. Replay the selected workload with the previous verified version as a comparison. Keep the prior workflow inputs and artifact paths reproducible until the candidate has passed its workload and the measured end-to-end criteria. [Current release pins](../research/upstream-pins.md) · [Artifact and input procedure](../research/xcode-input.md)
