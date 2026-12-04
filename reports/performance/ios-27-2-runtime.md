# iOS 27.2 simulator runtime measurements

The runs use the same original Objective-C UIKit fixture, iOS runtime build `24B8117`, and iPhone 17 Pro. The Ubuntu host used Mesa llvmpipe with x86Sim v0.10.2 and the startup watchdog disabled. The macOS ARM64 host used Xcode 27.2 and CoreSimulator. These are individual job observations. A matched build-only benchmark is available separately. [Ubuntu first pass](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47270115842) · [Ubuntu repeat](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47271433611) · [macOS reference](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47272544874) · [Matched build benchmark](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47266010284)

| Stage | Ubuntu x86-64 | macOS ARM64 | Timing endpoint |
| --- | ---: | ---: | --- |
| Runtime fetch and unpack | 243.76 s in first pass | Runtime preinstalled | Ubuntu fetches the runtime from Apple in each fresh job. |
| Device startup | 210.19 s and 226.22 s | 170 s | Ubuntu waits for the home framebuffer. macOS uses `simctl bootstatus -b`. |
| Cold installation | 15.88 s in first pass | 93 s | Wall time of the respective install command. |
| App launch | 1.53 s in first pass | 35 s | Ubuntu measures launch-command return. macOS waits for the app's startup file. |
| Native accessibility tap | 1.22 s in first pass | Pending with equivalent assertion | Ubuntu measures the accessibility tap command, which also reported the updated counter. |

At the default watchdog setting, one Mesa boot stopped at the 181-second watchdog decision and the caller waited 600.19 seconds before failing. A separate Ubuntu run passed the native `ui-test-actions` check and then spent 120.35 seconds on the second device admission check before failing. Include both outcomes when comparing end-to-end CI throughput. For direct stage comparisons, collect repeated matched startup and install observations and time app launch through the same startup file on both hosts. [Default watchdog trace](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47270538575/artifacts/15812105847) · [Native client and admission trace](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47271433611/artifacts/15812471528)
