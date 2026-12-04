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

The first Ubuntu runtime reached iOS 27.2 home and passed the native UIKit interaction with the watchdog disabled. The next gates are repeat boot, native `ui-test-actions` and XCUITest, original Compose rendering, two-device isolation and matched runtime timing. [Section checklist](QUALIFICATION_CHECKPOINT.md) · [Upstream findings](reports/research/upstream-triage.md)
