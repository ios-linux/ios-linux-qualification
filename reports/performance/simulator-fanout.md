# Simulator fanout smoke results

The one-device and two-device jobs used the same source revision `7f48b134d0cf3b3324bd302941a5129a6a1830a2`, runner image `20261130.0572.1`, Xcode 16.4 and iOS 26.2 runtime build `23C54`. Each device compiled and ran the synthetic SwiftUI fixture. The two-device path added a per-device nonce to verify which app process wrote each marker.

| Per-device stage | One device | Two devices |
| --- | ---: | ---: |
| Swift compilation | 8.63 s | 9.67 s each |
| Boot | 104 s | 239 s each |
| Install | 31 s | 164–165 s |
| Launch through app marker | 104 s | 230 s each |

The two-device workload elapsed 713 seconds and produced two distinct marker values and app-container hashes. There is one job for each configuration. The observations surface latency and contention risk, while repeated runs and host resource sampling are still required to estimate headroom or advance to larger counts.

[Sample data](../../evidence/results/simulator-fanout-smoke.csv) · [One-device run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47244023771) · [Two-device run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47244024087)
