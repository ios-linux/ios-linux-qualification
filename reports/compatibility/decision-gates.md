# Technical acceptance criteria

| Gate | Required evidence | Current decision |
| --- | --- | --- |
| 1. Environment | Reproducible tools on standard labels with documented privileges, memory and disk requirements | Runner inventory and CLI smoke tests pass. Full setup and runtime resources remain open. |
| 2. Build | Original source, intermediate output, final link, assets, package and binary metadata | Linux Clang object and stock KLIB stages pass. The macOS SwiftUI final executable passes its synthetic reference. |
| 3. Simulator | Verified boot, install, launch, render, interaction, persistence and cleanup | The synthetic macOS launch passes. The Linux runtime downloaded and unpacked and a direct boot started, with no home frame after 240.21 seconds. The upstream check requires Xcode simulator components. |
| 4. Linux-native KMP | Final Apple-target binary, framework, cinterop and app integration traceable to original source | Stock Linux KLIB generation passes. Final Linux linking through candidate SDK-dependent toolchains remains blocked. |
| 5. Compose | Rendering, input, native integrations and native semantics | The macOS framework link and fixture frame pass. Compose interactions, native integrations and semantics require broader qualification. Linux Compose remains unverified pending SDK access and an operational simulator. |
| 6. Tests | Assertions, observed failures, reproducible diagnostics and crash/timeout handling | The native macOS interaction and injected failure pass the scoped XCUITest control. |
| 7. ui-test-actions | Discovery, native backend, interaction, session and artifact isolation, repeated samples | The synthetic macOS loopback interaction and 15 checked observations pass. Broad concurrency and Linux backend qualification remain open. |
| 8. Multi-device | Per-count workload and concurrency evidence, isolation, communication and repeated resource measurements | Two concurrent macOS app sandboxes passed the marker isolation check in 713 seconds. Resource headroom, larger device counts and distributed tests remain open. |
| 10. Economics | Correctness-matched samples, setup/cache effects, failures, actual runner usage and current pricing | Smoke timings and runner inventory exist. The matched comparison is incomplete. |

[Requirement tracker](../../REQUIREMENTS_TRACEABILITY.csv) · [Evidence index](../../EVIDENCE_INDEX.json) · [Apple preflight](../licensing/apple-components.md)

Formal legal, commercial and production-adoption assessment is deferred. Historical findings remain available for the specific inputs they cover.
