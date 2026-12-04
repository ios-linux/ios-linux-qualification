# Architecture

Each workflow runs on a clean GitHub-hosted runner. Repository fixtures and diagnostic scripts produce small evidence bundles in the runner temporary directory. Jobs publish allowlisted evidence from those directories. Workload tokens have read access. The isolated private handoff publisher and cleanup jobs receive package write permission.

- **SDK-free control** compiles one source into device ARM64, simulator ARM64 and simulator x86-64 object files and asserts the Mach-O headers. It tests a compilation stage with no SDK input.
- **Official macOS reference** compiles the original SwiftUI source with the runner's iPhoneSimulator SDK. An app-side marker verifies SwiftUI view task execution after application launch. The screenshot is captured from the synthetic fixture.
- **Independent tool paths** keep xtool, x86Sim's development toolchain, x86Sim's runtime and xcross attributable to their own pinned dependency chains. [Upstream architecture findings](reports/research/upstream-pins.md)
- **Hybrid paths** measure macOS-built iOS applications and precompiled frameworks consumed on Ubuntu. Each result identifies every host that produced an application-specific artifact.
- **Private paths** require separate approval and infrastructure before they can use production code, signing credentials or devices. The public repository can record sanitized results.

Target triples and SDK platforms are explicit. The comparison boundary includes dependency acquisition, compilation, packaging, execution and verification.

The Kotlin workflow distinguishes an original-source Ubuntu build with xcross, an original-source Ubuntu build with x86Sim's development tooling, a hosted macOS-built application tested in x86Sim, and a hosted macOS-built framework linked by Swift on Ubuntu. The evidence records compilation hosts and the Apple input handoffs for each configuration. [Kotlin and Compose results](reports/research/kotlin-compose.md)

[Workflow and dependency diagram](reports/compatibility/workflow-configurations.md#reproduce-the-dependency-boundary)
