# Decision gates

| Gate | Required evidence | Current decision |
| --- | --- | --- |
| 0. Authorization and security | Authorization for every SDK, runtime and service, reviewed supply chain and acceptable credential boundary | Public SDK-free controls and synthetic macOS experiments can run. Proprietary Linux inputs and private deployments are blocked. |
| 1. Environment | Reproducible tools on standard labels with documented privileges, memory and disk requirements | Runner inventory and CLI smoke tests pass. Full setup and runtime resources remain open. |
| 2. Build | Original source, intermediate output, final link, assets, package and binary metadata | Linux Clang object and stock KLIB stages pass. The macOS SwiftUI final executable passes its synthetic reference. |
| 3. Simulator | Verified boot, install, launch, render, interaction, persistence and cleanup | The synthetic macOS launch passes. The Linux runtime gate is blocked. |
| 4. Linux-native KMP | Final Apple-target binary, framework, cinterop and app integration traceable to original source | Stock Linux KLIB generation passes. Final Linux linking through candidate SDK-dependent toolchains remains blocked. |
| 5. Compose | Rendering, input, native integrations and native semantics | The macOS framework link and fixture frame pass. Compose interactions, native integrations and semantics require broader qualification. Linux runtime testing is blocked. |
| 6. Tests | Assertions, observed failures, reproducible diagnostics and crash/timeout handling | The native macOS interaction and injected failure pass the scoped XCUITest control. |
| 7. ui-test-actions | Discovery, native backend, interaction, session and artifact isolation, repeated samples | The synthetic macOS loopback interaction and 15 checked observations pass. Broad concurrency and Linux backend qualification remain open. |
| 8. Multi-device | Per-count workload and concurrency evidence, isolation, communication and repeated resource measurements | Two concurrent macOS app sandboxes passed the marker isolation check in 713 seconds. Resource headroom, larger device counts and distributed tests remain open. |
| 9. Production applications | Existing functional coverage and performance on original application source | Blocked on separately authorized private infrastructure and inputs. |
| 10. Economics | Correctness-matched samples, setup/cache effects, failures, actual runner usage and current pricing | Smoke timings and runner inventory exist. The matched comparison is incomplete. |
| 11. Adoption | Applicable gates, maintainer and rollback plans, reviewed risks and supporting evidence | Retain the existing production iOS workflow. Public smoke data supports only the verified stage-specific checks. |

[Requirement tracker](../../REQUIREMENTS_TRACEABILITY.csv) · [Evidence index](../../EVIDENCE_INDEX.json) · [Apple preflight](../licensing/apple-components.md)
