# Qualification status

Wave 0 review and Wave 1 feasibility are in progress. Wave 2 has a stock Kotlin/Native KLIB control. Wave 3 has a verified XCUITest control and a verified ui-test-actions loopback reference.

| Configuration | Verified outcome | Evidence |
| --- | --- | --- |
| Standard Ubuntu x86-64, Ubuntu ARM64, and macOS ARM64 | Runner inventories collected. Both Ubuntu jobs recorded failed unprivileged user namespace probes. Vulkan was unmeasured because the tool was absent. | [Inventory run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47240235768) |
| Ubuntu x86-64 and ARM64 | Clang compiled original Objective-C source into arm64 iPhoneOS, arm64 iOS Simulator, and x86_64 iOS Simulator Mach-O object files without Apple SDK inputs. | [Object run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47240243894) |
| Ubuntu x86-64 | Stock Kotlin/Native 2.2.21 compiled original source into KLIBs for ios_arm64, ios_simulator_arm64 and ios_x64. | [KLIB run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47240645999) |
| macOS ARM64 | Xcode 16.4 compiled, installed and launched the SwiftUI fixture. The app wrote its view-task marker on an iOS 26.2 simulator, build 23C54. | [Reference run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47240239909) |
| Ubuntu x86-64 candidate packages | Verified pinned integrity for all three packages, xtool and x86Sim CLI help, and the attested xcross version. | [Package and CLI run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47242033969) |
| Ubuntu ARM64 candidate packages | Verified the xtool AppImage and the attested xcross release. Both extracted CLIs responded. | [ARM64 package run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47243750315) |
| macOS ARM64 XCUITest | A native interaction passed and an injected assertion failed through the expected test result path. | [XCUITest run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47241105421) |
| macOS ARM64 Compose | Kotlin/Native built a static framework. The linked Swift app ran and rendered the fixture on iOS 26.5. The frame check matched 360 of 400 color samples. | [Compose run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47247069556) · [Rendered fixture](evidence/screenshots/compose-macos-ios-26-5.png) |
| macOS ARM64 ui-test-actions | Verified HTTP 401 for an unauthenticated request, native AXe backend, an authenticated tap, changed app state and a screenshot. Fresh observations had a 102.3 ms median across 15 samples from one session. | [Retry](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47243479904) |
| macOS two-simulator isolation | Both devices wrote distinct markers in distinct data containers. Total observed workload was 713 seconds. Resource headroom and larger device counts are unverified. | [Two-device run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47244024087) |
| Linux iOS build and simulator paths that require proprietary Apple components | Blocked pending an authorized SDK and runtime path. | [Apple component preflight](reports/licensing/apple-components.md) |
| Production and physical devices | Blocked pending separately authorized private environments and hardware. | [Production issue](https://github.com/ios-linux/ios-linux-qualification/issues/10) |

The [smoke timings](evidence/results/smoke-timings.csv) are one observation per stage and target. The SwiftUI compile took 10.97 seconds, simulator boot took 107 seconds, install took 136 seconds, and launch through the app marker took 53 seconds. A comparable cold/warm benchmark requires equivalent workloads and repeat runs.

## Current Ubuntu tool experiments

- The pinned xtool supporting linker produced executable-format Mach-O for three targets from the same C fixture on Ubuntu x86-64 and ARM64. The first runner-provided linker failed before generating the iOS binary. [Successful link](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47255187025) · [Initial failure](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47254914158)
- The x86Sim development shim compiled original Objective-C for arm64 and x86_64 simulators against an empty sysroot. The separate runtime and UIKit jobs use the upstream preparation path and Apple's iOS 27.2 runtime. [Development shim](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47255428691) · [Runtime](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47256176025) · [UIKit](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47256895538)
- xcross discovered the original Compose module and reached toolchain resolution. It exited with errors for a missing Darwin SDK and a linker it could not use. The full xtool and xcross build jobs await authenticated access to the Xcode 27.2 archive. [xcross build attempt](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47255813647) · [Archive acquisition](reports/research/xcode-input.md)
- The repeated two-device macOS workload completed in 798 seconds. CPU idle was zero in 24 of 27 host samples and swap usage reached 786.81 MiB. That leaves higher same-host counts unqualified. [Resource run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47253355549)
