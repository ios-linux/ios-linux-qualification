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
| macOS ARM64 Compose | With a 3 GiB Gradle heap, the framework linked and the launched Swift host wrote its Compose effect marker. The screenshot showed the home screen. The first frame-check helper failed to compile. The corrected workflow builds the helper first and applies the required iOS frame duration setting. | [Link and launch](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47243558742) · [Frame check](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47247069556) |
| macOS ARM64 ui-test-actions | Verified HTTP 401 for an unauthenticated request, native AXe backend, an authenticated tap, changed app state and a screenshot. Fresh observations had a 102.3 ms median across 15 samples from one session. | [Retry](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47243479904) |
| macOS two-simulator isolation | Both devices wrote distinct markers in distinct data containers. Total observed workload was 713 seconds. Resource headroom and larger device counts are unverified. | [Two-device run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47244024087) |
| Linux iOS build and simulator paths that require proprietary Apple components | Blocked pending an authorized SDK and runtime path. | [Apple component preflight](reports/licensing/apple-components.md) |
| Production and physical devices | Blocked pending separately authorized private environments and hardware. | [Production issue](https://github.com/ios-linux/ios-linux-qualification/issues/10) |

The [smoke timings](evidence/results/smoke-timings.csv) are one observation per stage and target. The SwiftUI compile took 10.97 seconds, simulator boot took 107 seconds, install took 136 seconds, and launch through the app marker took 53 seconds. A comparable cold/warm benchmark requires equivalent workloads and repeat runs.
