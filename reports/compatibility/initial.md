# Initial compatibility and adoption

This report records the initial probes. The [current qualification status](../../STATUS.md) includes the Xcode 27.2 input handoff and the completed Ubuntu builds.

| Capability | Standard Ubuntu | Standard macOS ARM64 |
| --- | --- | --- |
| Objective-C compile-only Mach-O | Verified with Clang 18 on x86-64 and ARM64 | Outside this specific probe |
| Stock original-source Kotlin/Native Apple-target KLIB | Verified on Linux x86-64 for three targets without cinterop | Stock supported host; outside this specific probe |
| Stock Kotlin/Native Apple-target final binary | JetBrains documents macOS as required | Full final binary qualification pending |
| iOS SwiftUI app execution | Apple SDK and runtime paths blocked | Verified synthetic build and execution on iOS 26.2 |
| Linux candidate Apple SDK extraction and simulator runtime | Authorization blocker for the reviewed upstream paths | Use the provided SDK and installed runtime for authorized reference workloads |
| Compose, ui-test-actions and multiplayer | Dependent on verified app builds, runtime and automation | Independently qualify synthetic baselines and obtain authorized access for production integration |

Use Ubuntu for independently scoped KLIB and SDK-free object checks with explicit artifact types. Keep final iOS app packaging, simulation and production execution on the existing macOS workflow until a candidate passes the same functional and operational gates. The smoke timings are insufficient for a replacement or cost recommendation.

[Evidence](../../EVIDENCE_INDEX.json) · [Kotlin/Native supported hosts](https://kotlinlang.org/docs/native-target-support.html) · [Apple component preflight](../licensing/apple-components.md)
