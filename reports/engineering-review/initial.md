# Initial engineering self-review

This is a self-review of the published qualification evidence.

- Treat GitHub job conclusions and experiment evidence as separate inputs. The first UI loopback attempt was green with only the SwiftUI baseline outputs. The later workflow requires the UI-specific report and screenshot.
- Verify target metadata instead of trusting filenames. The Clang probe asserts CPU, file type and the device or simulator build platform. The Kotlin record contains KLIB inspection output and checksums for each target.
- Distinguish SwiftUI app launch evidence, native test assertion results, and screenshot evidence. The acceptance criteria for Compose and future comparisons require their own behavior evidence.
- Keep the ordinary macOS synthetic reference and matching-runtime qualification separate. The first SwiftUI control used the default Xcode 16.4 toolchain and an installed iOS 26.2 runtime. Runner labels alone cannot reproduce this pairing after an image change.
- Retain the first Compose heap failure as an observation. Increasing the Gradle heap on the same standard runner is a testable correction. Include failed attempts in any subsequent baseline resource summary.
- Keep proprietary Apple component acquisition, private source, device provisioning and credential workflows gated separately. Early source and package inspection can proceed. [Apple preflight](../licensing/apple-components.md)

[Evidence index](../../EVIDENCE_INDEX.json) · [Requirements](../../REQUIREMENTS_TRACEABILITY.csv)

The Compose fixture initially omitted `CADisableMinimumFrameDurationOnPhone` from its application plist. JetBrains documents this property as required for iOS rendering. The assembly now sets it for the Compose host, and the live frame check verified the expected screenshot after the correction. [JetBrains UIKit integration](https://kotlinlang.org/docs/multiplatform/compose-uikit-integration.html)
