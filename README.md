# iOS on Linux qualification

This project evaluates xtool, x86Sim and xcross independently for iOS builds, simulation and testing on standard GitHub Actions runners. Kotlin/Native, Compose Multiplatform and ui-test-actions are first-class workstreams.

[Current status](STATUS.md) · [GitHub Actions](https://github.com/ios-linux/ios-linux-qualification/actions) · [Requirements](REQUIREMENTS_TRACEABILITY.csv) · [Evidence index](EVIDENCE_INDEX.json) · [Issues](https://github.com/ios-linux/ios-linux-qualification/issues)

The workflows inventory Ubuntu and macOS runners, compile and verify SDK-free Objective-C and Kotlin/Native artifacts on Ubuntu, inspect candidate release assets, and exercise synthetic SwiftUI and accessibility fixtures on macOS ARM64. The first macOS experiment uses GitHub's runner image and a public fixture. The matched runtime and production baselines require separate evidence.

Start with [Reproducibility](REPRODUCIBILITY.md). See the [architecture and upstream paths](ARCHITECTURE.md), [benchmark methodology](BENCHMARK_METHODOLOGY.md), and [wave plan](ROADMAP.md).

[Technical acceptance criteria](reports/compatibility/decision-gates.md) · [Security findings](reports/security/initial.md) · [Runner capacity](reports/cost/initial.md) · [Engineering self-review](reports/engineering-review/initial.md)

The active scope is technical feasibility on standard GitHub-hosted runners. Formal production-readiness and licensing assessment is deferred.
