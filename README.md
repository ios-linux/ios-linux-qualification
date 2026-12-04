# iOS on Linux qualification

This project evaluates xtool, x86Sim and xcross independently for iOS builds, simulation and testing on standard GitHub Actions runners. Kotlin/Native, Compose Multiplatform and ui-test-actions are first-class workstreams.

[Current status](STATUS.md) · [GitHub Actions](https://github.com/ios-linux/ios-linux-qualification/actions) · [Requirements](REQUIREMENTS_TRACEABILITY.csv) · [Evidence index](EVIDENCE_INDEX.json) · [Issues](https://github.com/ios-linux/ios-linux-qualification/issues)

Ubuntu built and ran the original UIKit and SwiftUI fixtures using privately staged Xcode 27.2 components. The hosted macOS-built Compose app also rendered and responded to native input on Ubuntu. The xcross iPhone build passed, and its generated Objective-C host hit the iOS 27 scene lifecycle requirement after conversion. The [compatibility matrix](reports/compatibility/initial.md) records the evidence for each configuration, including what still depends on macOS.

The public workflows build synthetic iOS code on Ubuntu and run the macOS ARM64 reference. A short hosted macOS job prepares selected Xcode 27.2 files for private transfer. Ubuntu fetches the iOS 27.2 runtime directly from Apple. [Input acquisition](reports/research/xcode-input.md)

Start with [Reproducibility](REPRODUCIBILITY.md). See the [architecture and upstream paths](ARCHITECTURE.md), [benchmark methodology](BENCHMARK_METHODOLOGY.md), and [wave plan](ROADMAP.md).

[Technical acceptance criteria](reports/compatibility/decision-gates.md) · [Security findings](reports/security/initial.md) · [Runner capacity](reports/cost/initial.md) · [Engineering self-review](reports/engineering-review/initial.md)

The active scope is technical feasibility on standard GitHub-hosted runners. Formal production-readiness and licensing assessment is deferred.
