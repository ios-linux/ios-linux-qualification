# Technical qualification roadmap

| Wave | Required outcome | Technical prerequisite |
| --- | --- | --- |
| 0 | Pin upstream revisions, isolate synthetic fixtures, and track reproducible CI evidence | Repository access |
| 1 | Verify Ubuntu runner constraints, exercise each tool independently, and boot and run an iOS fixture when the required runtime is available for that runner | iOS 27.2 runtime and Xcode 27.2 simulator components |
| 2 | Compile original Kotlin and Compose source, inspect final framework output, and verify visible rendering | Working compiler, SDK and runtime for the tested target |
| 3 | Verify native accessibility, UI interactions, XCTest and ui-test-actions | Reproducible app launch and test backend |
| 4 | Measure one- and two-device usage, then expand progressively to larger counts and test peer flows | Resource headroom and repeatable isolation |
| 5 | Reserved for the deferred production phase | Outside the active scope |
| 6 | Run correctness-matched macOS ARM64 and Ubuntu benchmarks where both configurations can execute the workload | Matching artifacts, runtime and assertions |
| 7 | Publish results, errors, limitations and reproducible evidence | Reviewed run artifacts |

Formal licensing, commercial assessment, and adoption decisions belong to a separate later phase. Apple SDK and simulator-runtime rows record the specific input restriction where it applies. Independent experiments continue in standard hosted GitHub Actions with synthetic source and data.

[Milestones](https://github.com/ios-linux/ios-linux-qualification/milestones) · [Requirements](REQUIREMENTS_TRACEABILITY.csv)

The component-based Xcode 27.2 route uses the hosted macOS ARM64 `xcode-27` image to stage Apple inputs in private Actions. The public qualification jobs consume those inputs on standard Ubuntu through an expiring Actions secret. [Acquisition and evidence](reports/research/xcode-input.md)

Ubuntu built and ran the original SwiftUI and Compose applications through the separate xtool, x86Sim and xcross paths. The patched ui-test-actions verified native interaction, including a synchronized workload on six standard runners. A single software-composited guest retained native state for 30 minutes. The screenshot benchmark now separates capture from PNG retrieval on both host platforms. [Current status](STATUS.md) · [Runtime benchmarks](reports/performance/ios-27-2-runtime.md)

The active work covers three guests on one bounded runner, eight distributed guests after the transient handoff failure, the xcross appearance comparison, and the remaining matched framework cases. The precompiled Kotlin configuration transfers only the original synthetic Kotlin framework and links the Swift host on Ubuntu. The video comparison uses the same hashed synthetic clip in both guests. [Section checklist](QUALIFICATION_CHECKPOINT.md) · [Cost and capacity](reports/cost/initial.md)
