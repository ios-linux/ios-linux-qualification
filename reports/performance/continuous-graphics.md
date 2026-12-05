# Continuous iOS graphics qualification

This experiment uses the same arm64 simulator executable on iOS 27.2 (24B8117) on the hosted Apple reference and x86Sim v0.11.0. Xcode 27.2 on standard macOS ARM64 builds the original app once. The artifact contains the fixture executable and its plist, plus the archive digest and toolchain provenance. Linux still uses ephemeral private Apple inputs. Those files are never part of the fixture or graphics artifacts.

## Workload and measurement

Each primary job runs SwiftUI, UIKit, and Compose scenes with a requested 150-second app-clock measurement window. Each scene has a video-enabled trial and an unrecorded control. Ubuntu graphics variants reuse the same fixture and run Compose only. Enforcing the same binary avoids attributing compiler or linker changes to rendering.

- Compose drives long LazyColumn and LazyRow scrolling, screen content changes, AnimatedVisibility, AnimatedContent, spring and tween animation, a continuously animated Canvas, Material 3 sheet and dialog, text focus and programmatic edits, dark/light theme, and an embedded native UISwitch. The Canvas also supports a native gesture, whose automated verification is separate.
- SwiftUI and UIKit each run their own comparable feed, native sheet, dialog, keyboard focus, theme and animation workload. Framework semantics and scroll implementations differ. Compare each framework with itself across hosts.
- The main workload is scripted inside the fixture. This makes it deterministic and repeatable. An in-app text edit or scroll animation does not measure the real HID route, interactive feel or touch latency. Separate real input evidence is tracked explicitly.

| Channel | What it measures | What it cannot establish |
| --- | --- | --- |
| `graphics-display-link.csv` | Guest-monotonic times at which the app's CADisplayLink callback ran, plus frame timestamps and the requested next timestamp. Requested 60 Hz. | Exact CoreAnimation presents or displayed frames. Missed 60 Hz opportunities are an estimate for this callback cadence only. |
| `graphics-compose-clock.csv` | Calls to Compose's own frame clock. | Completed Skiko rendering and compositor delivery. |
| `graphics-compose-animations.csv` | Actual Compose tween elapsed time against requested duration, measured at the original animation coroutine. | When the final pixel became visible. |
| `compositor-ring.csv` | On Ubuntu only, observed SIMFB publication sequence, publish time, frame age, submits, superseded presents and watchdog copies. The no-video control still keeps the ring awake. | Apple compositor counters. Idle identical pixels are coalesced upstream. Observer sequence gaps are sampling gaps, not measured application drops. |
| `usage.mp4` and `video-pts.csv` | Actual H.264 video and encoded frame timestamps. Both record from before app launch until the raw app evidence is exportable. | Application FPS. The Linux encoder can add repeated samples at a fixed rate. |
| `host-samples.csv` | Host load and process CPU/RSS snapshots for app, compositor, translation and recorder process names. Replays also measure interval host CPU busy time from kernel counters. | Unique physical memory and guest GPU hardware use. Summed RSS may double count shared pages. The initial run predates the interval host CPU column. |

The one-second event-rate statistics include zero complete seconds, excluding the last partial second. Frame intervals report nearest-rank p50/p95/p99 and intervals over 25 ms. Treat the latter as a clearly defined cadence gap, with continuous animation active. It does not identify a specific UI hitch. Report the video side alongside the same app scene with recording disabled. Order is fixed, so cache warming and run drift can contribute to the observed delta. [Apple display-link semantics](https://developer.apple.com/documentation/QuartzCore/CADisplayLink) · [Pinned x86Sim compositor protocol](https://github.com/x86sim/x86sim/blob/v0.11.0/docs/protocols/SIMFB.md)

## Running on Actions

For the primary paired comparison, dispatch `linux-x86sim-runtime.yml` with `hybrid_compose=true`, `compose_app_jit=graphics`, `component_package=registry`, `software_vulkan=true`, `early_frame_capture=true` and `boot_experiment=v0.11.0-no-watchdog`. Supply the scoped private reference only after publisher success. A later variant sets `compose_fixture_run` to the primary producer run ID and uses the exact same original app. Compare the same source digest and the same OS/profile. All dependency installation, compiling, capture, simulator execution, and performance reporting run on standard hosted Actions. The runtime jobs write separate diagnostic and graphics artifacts. The original artifact and H.264 videos are public synthetic payloads.

Initial matrix:

| Configuration | Run | Scope |
| --- | --- | --- |
| Apple and Ubuntu runner Mesa, default threads | [47486072408](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47486072408) | All three frameworks with/without recording |
| Ubuntu runner Mesa, one thread | [47486092085](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47486092085) | Compose only |
| Ubuntu bundled lavapipe, one thread | [47486095754](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47486095754) | Compose only |
| Ubuntu Metal disabled | [47486099172](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47486099172) | Compose only |

Upstream v0.11.0 selects NVENC from FFmpeg's advertised encoder names. The standard hosted Ubuntu FFmpeg listed NVENC, then returned exit 255 with `Cannot load libcuda.so.1`. Software x264 wrote the expected 60 H.264 frames from one second of synthetic input. The benchmark replays select software H.264, cap the encoder at two threads, and try the 30 FPS setting if the 60 FPS attempt cannot produce a qualifying movie. [Hosted encoder log](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47486973304/artifacts/15918123973) · [Pinned recorder implementation](https://github.com/x86sim/x86sim/blob/v0.11.0/tools/launcher/core/src/simctl.rs)

The CPU-encoder replays reuse the original app from `47486072408`. [Runner Mesa default threads](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47487350979) · [Runner Mesa one thread](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47487354528) · [Bundled lavapipe](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47487358332). The [input and orientation companion](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47486744637) uses its own source-matched app across the two runners.

## Acceptance and remaining instrumentation

A qualifying video executes the app workload, covers at least 150 encoded seconds and contains at least 20 distinct one-Hz sampled images. Validate the visuals and record any unavailable stage. Encoder throughput and duplicate video output are reported separately from app callbacks and SIMFB. Interpret a Metal-disabled blank frame or absent Compose clock as a possible renderer-limited result and inspect the guest/app logs before assigning a cause.

Actual gesture injection, input-to-first-visible timings and rotation proof need event-correlated instrumentation. macOS does not expose matching SIMFB sequence counters. If a shared clock or a direct compositor measurement is unavailable, state the boundary and uncertainty. A client tap-response duration, app-state marker, encoded FPS or sampled screenshot is never a substitute for first visible response.
