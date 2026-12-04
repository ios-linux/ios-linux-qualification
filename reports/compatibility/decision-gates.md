# Technical acceptance criteria

| Gate | Required evidence | Current decision |
| --- | --- | --- |
| 1. Environment | Reproducible tools on standard labels with documented privileges, memory and disk requirements | Public Ubuntu SDK imports pass. A smaller private-runner allocation needed disk cleanup before runtime extraction. |
| 2. Build | Original source, intermediate output, final link, assets, package and binary metadata | xtool and x86Sim each built a simulator app on public Ubuntu. macOS compiled, installed and rendered the UIKit reference. |
| 3. Simulator | Verified boot, install, launch, render, interaction, persistence and cleanup | Public Ubuntu booted iOS 27.2 with Mesa and the watchdog disabled. It built, installed, launched and interacted with the original UIKit app. Persistence and repeatability remain open. |
| 4. Linux-native KMP | Final Apple-target binary, framework, cinterop and app integration traceable to original source | Stock Linux KLIB generation, xcross iPhone framework and app packaging, and Linux linking of a macOS-prepared C binding pass. The pinned Compose simulator build requires the macOS signing backend. |
| 5. Compose | Rendering, input, native integrations and native semantics | The original simulator app rendered and exposed a native button on the Ubuntu guest after a hosted macOS build. Its visual and accessibility state change is under test. |
| 6. Tests | Assertions, observed failures, reproducible diagnostics and crash/timeout handling | The original SwiftUI XCUITest passed native interaction, secure text and injected failure on Ubuntu after a private hosted macOS build. Swift Testing and Compose-specific suites remain open. |
| 7. ui-test-actions | Discovery, native backend, interaction, session and artifact isolation, repeated samples | The macOS loopback and 15 observations pass. The patched Linux backend passed the authenticated native UIKit interaction on real iOS 27.2. Extended input and parallel sessions remain open. |
| 8. Multi-device | Per-count workload and concurrency evidence, isolation, communication and repeated resource measurements | Two concurrent macOS sandboxes passed marker isolation. Two x86Sim guests passed independent native UI state on Ubuntu after adjusting peer admission. Parallel authenticated sessions, build pressure and higher device counts remain open. |
| 10. Economics | Correctness-matched samples, setup/cache effects, failures, actual runner usage and current pricing | Matched UIKit compile and link measurements exist for public Ubuntu and macOS ARM64. An end-to-end comparison depends on equivalent simulator execution. |

[Requirement tracker](../../REQUIREMENTS_TRACEABILITY.csv) · [Evidence index](../../EVIDENCE_INDEX.json) · [Xcode input preparation](../research/xcode-input.md)

Formal legal, commercial and production-adoption assessment is deferred. Historical findings remain available for the specific inputs they cover.
