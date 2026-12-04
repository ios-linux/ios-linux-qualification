# Technical acceptance criteria

| Gate | Required evidence | Current decision |
| --- | --- | --- |
| 1. Environment | Reproducible tools on standard labels with documented privileges, memory and disk requirements | Public Ubuntu SDK imports pass. A smaller private-runner allocation needed disk cleanup before runtime extraction. |
| 2. Build | Original source, intermediate output, final link, assets, package and binary metadata | xtool and x86Sim each built a simulator app on public Ubuntu. macOS compiled, installed and rendered the UIKit reference. |
| 3. Simulator | Verified boot, install, launch, render, interaction, persistence and cleanup | UIKit boot through interaction, three warm restarts, upgrade state and clone isolation passed. Clone and erase required cleanup of the fixture's device-tagged orphan. Cold startup still varies. |
| 4. Linux-native KMP | Final Apple-target binary, framework, cinterop and app integration traceable to original source | Stock Linux KLIB generation, xcross iPhone framework and app packaging, and Linux linking of a macOS-prepared C binding pass. The pinned Compose simulator build requires the macOS signing backend. |
| 5. Compose | Rendering, input, native integrations and native semantics | The xcross SwiftUI scene host passed Ubuntu build, simulator conversion, rendering and native state change. The hybrid app additionally passed a Swift call through Kotlin to C. The generated legacy host still hits the iOS 27 scene lifecycle assertion. |
| 6. Tests | Assertions, observed failures, reproducible diagnostics and crash/timeout handling | A private macOS build passed XCUITest on Ubuntu. Ubuntu built and ran SwiftPM XCTest and Swift Testing with an observed skip and failure. The hosted macOS-built Kotlin logic and Compose UI suites passed their positive and expected negative cases in Ubuntu guests. |
| 7. ui-test-actions | Discovery, native backend, interaction, session and artifact isolation, repeated samples | Matched native macOS and Ubuntu UIKit sessions passed. Two Ubuntu guests passed simultaneous authenticated clients. The original SwiftUI secure field passed redaction with its configured identifier. Native UIKit swipe and long press passed. Text entry, repeated samples and concurrent timing remain open. |
| 8. Multi-device | Per-count workload and concurrency evidence, isolation, communication and repeated resource measurements | Two same-runner Ubuntu guests passed independent UIKit state and direct TCP. Two distributed runners each passed the readiness barrier and UIKit interaction. Peer Bonjour discovery timed out. Larger workloads remain open. |
| 10. Economics | Correctness-matched samples, setup/cache effects, failures, actual runner usage and current pricing | Build, warm restart, usage windows and one matched native UI session per host are recorded. Full-pipeline repeatability and higher device counts remain open. |

[Requirement tracker](../../REQUIREMENTS_TRACEABILITY.csv) · [Evidence index](../../EVIDENCE_INDEX.json) · [Xcode input preparation](../research/xcode-input.md)

Formal legal, commercial and production-adoption assessment is deferred. Historical findings remain available for the specific inputs they cover.
