# Qualification status

Wave 0 review and Wave 1 feasibility are in progress. Wave 2 has a stock Kotlin/Native KLIB control. Wave 3 has a macOS native-accessibility workflow running.

| Configuration | Verified outcome | Evidence |
| --- | --- | --- |
| Standard Ubuntu x86-64, Ubuntu ARM64, and macOS ARM64 | Runner inventories collected. Both Ubuntu jobs recorded failed unprivileged user namespace probes. Vulkan was unmeasured because the tool was absent. | [Inventory run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47240235768) |
| Ubuntu x86-64 and ARM64 | Clang compiled original Objective-C source into arm64 iPhoneOS, arm64 iOS Simulator, and x86_64 iOS Simulator Mach-O object files without Apple SDK inputs. | [Object run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47240243894) |
| Ubuntu x86-64 | Stock Kotlin/Native 2.2.21 compiled original source into KLIBs for ios_arm64, ios_simulator_arm64 and ios_x64. | [KLIB run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47240645999) |
| macOS ARM64 | Xcode 16.4 compiled, installed and launched the SwiftUI fixture. The app wrote its view-task marker on an iOS 26.2 simulator, build 23C54. | [Reference run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47240239909) |
| Linux candidate toolchains | Pinned source review and release integrity workflow. | [Research](reports/research/upstream-pins.md) · [Integrity run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47240874123) |
| Linux iOS build and simulator paths that require proprietary Apple components | Blocked pending an authorized SDK and runtime path. | [Apple component preflight](reports/licensing/apple-components.md) |
| Production and physical devices | Blocked pending separately authorized private environments and hardware. | [Production issue](https://github.com/ios-linux/ios-linux-qualification/issues/10) |

The [smoke timings](evidence/results/smoke-timings.csv) are one observation per stage and target. The SwiftUI compile took 10.97 seconds, simulator boot took 107 seconds, install took 136 seconds, and launch through the app marker took 53 seconds. A comparable cold/warm benchmark requires equivalent workloads and repeat runs.
