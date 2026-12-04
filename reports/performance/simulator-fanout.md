# Simulator fanout smoke results

## macOS ARM64 and iOS 26.2

The one-device and two-device jobs used the same source revision `7f48b134d0cf3b3324bd302941a5129a6a1830a2`, runner image `20261130.0572.1`, Xcode 16.4 and iOS 26.2 runtime build `23C54`. Each device compiled and ran the synthetic SwiftUI fixture. The two-device path added a per-device nonce to verify which app process wrote each marker.

| Per-device stage | One device | Two devices |
| --- | ---: | ---: |
| Swift compilation | 8.63 s | 9.67 s each |
| Boot | 104 s | 239 s each |
| Install | 31 s | 164–165 s |
| Launch through app marker | 104 s | 230 s each |

The two-device workload elapsed 713 seconds and produced two distinct marker values and app-container hashes. There is one job for each configuration. The observations surface latency and contention risk, while repeated runs and host resource sampling are still required to estimate headroom or advance to larger counts.

[Sample data](../../evidence/results/simulator-fanout-smoke.csv) · [One-device run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47244023771) · [Two-device run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47244024087)

## Ubuntu x86-64 and iOS 27.2

Both iPhone 17 Pro guests used the same original UIKit app on a four-CPU hosted runner. The second boot started while the first guest was up. The runner admitted it with the `4x` load override after an earlier dispatch hit the default `2x` limit. [Admission failure](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47271433611/artifacts/15812471528) · [Two-device evidence](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47273665924/artifacts/15814381264)

| Observed stage | First guest | Peer while first ran |
| --- | ---: | ---: |
| Home-screen wait | 340.31 s | 468.64 s |
| Native UIKit tap | 1.16 s | 3.06 s |

Both guests rendered independent UIKit state. A tap on the first guest left the peer counter at zero. The peer changed to one after its own tap. Simultaneous snapshot requests returned separately. With both active, x86Sim reported one-minute host load of 19.59, 9,990 MiB available host memory and 11,510,910,976 bytes charged to the device slice. The admission check denied another boot under its default limit. These measurements support a two-guest functional pass and identify CPU load as the next scaling constraint on this runner. Concurrent authenticated sessions, larger counts and P2P remain open. [Machine-readable evidence](../../evidence/results/x86sim-ubuntu-two-devices.json)
