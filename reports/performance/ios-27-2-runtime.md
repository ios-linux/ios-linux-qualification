# iOS 27.2 simulator runtime measurements

The runs use the same original Objective-C UIKit fixture, iOS runtime build `24B8117`, and iPhone 17 Pro. The Ubuntu host used Mesa llvmpipe with x86Sim v0.10.2 and the startup watchdog disabled. The macOS ARM64 host used Xcode 27.2 and CoreSimulator. These are individual job observations. A matched build-only benchmark is available separately. [Ubuntu first pass](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47270115842) · [Ubuntu repeat](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47271433611) · [macOS reference](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47272544874) · [Matched build benchmark](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47266010284)

| Stage | Ubuntu x86-64 | macOS ARM64 | Timing endpoint |
| --- | ---: | ---: | --- |
| Runtime fetch and unpack | 243.76 s in first pass | Runtime preinstalled | Ubuntu fetches the runtime from Apple in each fresh job. |
| Device startup | 210.19 s and 226.22 s with watchdog disabled. 194.17 s with extended threshold. | 170 s | Ubuntu waits for the home framebuffer. macOS uses `simctl bootstatus -b`. |
| Cold installation | 15.88 s and 15.18 s | 93 s | Wall time of the respective install command. |
| App launch to startup file | 4 s | 35 s | Each host checks for the same file and marker content after launching. One observation per host. |
| Native accessibility tap | 1.22 s and 1.05 s | Pending with equivalent assertion | Ubuntu measures the accessibility tap command, which also reported the updated counter. |

At the default watchdog setting, one Mesa boot stopped at the 181-second watchdog decision and the caller waited 600.19 seconds before failing. A separate Ubuntu run passed the native `ui-test-actions` check and then spent 120.35 seconds on second-device admission before failing. The extended-threshold run also measured 0.72 seconds through the launch command and 4 seconds through the startup file. Include failures when comparing end-to-end CI throughput, and collect repeated matched measurements before summarizing performance differences. [Default watchdog trace](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47270538575/artifacts/15812105847) · [Native client and admission trace](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47271433611/artifacts/15812471528) · [Extended threshold trace](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47273026017/artifacts/15813216029)

## Warm restarts

Each host completed three restarts on one standard runner and preserved the unchanged startup file in the original app container. On Ubuntu, start command plus home wait took 80.22, 104.28 and 104.28 seconds, with a median of 104.28 seconds. Shutdown took 0.42 to 0.48 seconds. On macOS ARM64, boot through `simctl bootstatus` took 86, 67 and 74 seconds, with a median of 74 seconds. Shutdown took 4 to 14 seconds. Both hosts relaunched the app afterward. Readiness endpoints and measurement precision differ. [Ubuntu observations](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47274104136/artifacts/15813641517) · [macOS observations](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47275414751/artifacts/15813508741)

## Authenticated UIKit interaction

Both runs used iPhone 17 Pro, iOS 27.2 build `24B8117`, the same UIKit source and the pinned `ui-test-actions` client. The assertion required a native counter change from 0 to 1. The client timed a tap through the first verified transition, then made 15 successive requests for fresh native observations and timed one screenshot. Driver internals differ between x86Sim and AXe. Each configuration contributed one session. [Ubuntu x86Sim](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47286227923/artifacts/15817229794) · [macOS ARM64 AXe](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47284962267/artifacts/15817262205)

| Client operation | Ubuntu x86Sim | macOS ARM64 AXe |
| --- | ---: | ---: |
| Median fresh observation | 666 ms | 98.9 ms |
| Slowest of 15 fresh observations | 5.817 s | 483.9 ms |
| Tap through observed state change | 9.163 s | 811 ms |
| Screenshot request | 3.3312 s | 1.2906 s |
| Verified observations per second | 0.753 | 7.204 |

An earlier Ubuntu run skipped the solo client timing after the optional Settings check failed, then hit a 600.87-second second-device wait. The completed solo retry runs the native client independently of the Settings check. Concurrent client performance and repeated independent samples remain open. [First Ubuntu benchmark attempt](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47282304430/artifacts/15817607535)
