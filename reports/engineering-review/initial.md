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

## Recheck of the iOS 27.2 evidence

- The Kotlin source provenance separates fully Ubuntu-built xcross apps from app-specific artifacts built on macOS. Both workflows still depend on the documented hosted macOS preparation of selected Apple components. The xcross overlay and its compiler archive digests are part of the reproducible configuration. [Build input procedure](../research/xcode-input.md) · [Original simulator app run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47316608374)
- The software-compositing claim depends on per-device launcher settings and an empty Metal helper record. An earlier attempt set an environment variable and inadvertently ran Metal. The six-runner result has matching fixture hashes and unique runner identities, six successful native transitions and actual overlapping intervals. [Six-runner evidence](../../evidence/results/x86sim-six-software-guests-authenticated-overlap.json)
- A green process or simulator launch supplies a PID. The appearance retry shows why the rendering and native layout assertions must also pass. The framebuffer was black in the app area and the expected native fixture state never arrived. The nearby renderer fault is an observation whose causal role still needs a successful comparative retry. [Appearance evidence](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47356791967/artifacts/15855699824)
- The parallel XCTest job contains a verified native test step and a failed Settings observation. The successful step covered two distinct processes and verified the result artifacts. The unrelated failure remains visible in the full workflow verdict. [Test and Settings evidence](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47355002993/artifacts/15855629577)
- Authenticated API response, the first native state and full hosted-job occupancy are three distinct timings. The warm launch result uses five repetitions per session, with one session per host. The measured distributed test repeats one guest per host. Neither dataset estimates private-runner capacity or same-host density. [Benchmark methodology and samples](../performance/ios-27-2-runtime.md) · [Cost observations](../cost/initial.md)
