# Continuous iOS graphics qualification

This experiment uses the same arm64 simulator executable on iOS 27.2 (24B8117) on the hosted Apple reference and x86Sim v0.11.0. Xcode 27.2 on standard macOS ARM64 builds the original app once. The artifact contains the fixture executable and its plist, plus the archive digest and toolchain provenance. Linux still uses ephemeral private Apple inputs. Those files are never part of the fixture or graphics artifacts.

## Workload and measurement

Each primary job runs SwiftUI, UIKit, and Compose scenes with a requested 150-second app-clock measurement window. Each scene has a video-enabled trial and an unrecorded control. The original executable has a shared scene host. The UIKit scene uses its own view controller, table, sheet and input field within that host. Ubuntu graphics variants reuse the same fixture and run Compose only. Enforcing the same binary avoids attributing compiler or linker changes to rendering.

- Compose drives long LazyColumn and LazyRow scrolling, screen content changes, AnimatedVisibility, AnimatedContent, spring and tween animation, a continuously animated Canvas, Material 3 sheet and dialog, text focus and programmatic edits, dark/light theme, and an embedded native UISwitch. The Canvas also supports a native gesture, whose automated verification is separate.
- SwiftUI and UIKit each run their own comparable feed, native sheet, dialog, keyboard focus, theme and animation workload. Framework semantics and scroll implementations differ. Compare each framework with itself across hosts.
- The main workload is scripted inside the fixture. This makes it deterministic and repeatable. An in-app text edit or scroll animation does not measure the real HID route, interactive feel or touch latency. Separate real input evidence is tracked explicitly.

| Channel | What it measures | What it cannot establish |
| --- | --- | --- |
| `graphics-display-link.csv` | Guest-monotonic times at which the app's CADisplayLink callback ran, plus frame timestamps and the requested next timestamp. Requested 60 Hz. | Exact CoreAnimation presents or displayed frames. Missed 60 Hz opportunities are an estimate for this callback cadence only. |
| `graphics-compose-clock.csv` | Calls to Compose's own frame clock. | Completed Skiko rendering and compositor delivery. |
| `graphics-compose-animations.csv` | Actual Compose tween elapsed time against requested duration, measured at the original animation coroutine. | When the final pixel became visible. |
| `compositor-ring.csv` | On Ubuntu only, observed SIMFB publication sequence, publish time, frame age, submits, superseded presents and watchdog copies. The corrected no-video control also keeps the ring awake. | Apple compositor counters. x86Sim coalesces identical pixels. Sequence gaps describe the observer. |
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

The CPU-encoder replays reuse the original app from `47486072408`. The first replay group preserved an absent temporary identity failure and two superseded dispatches. The corrected group checks identity metadata before dispatch and recognizes the v3 SIMFB ring. [Runner Mesa default threads](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47488373734) · [Runner Mesa one thread](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47488187064) · [Bundled lavapipe](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47488191553) · [Metal disabled](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47488194920).

## Initial Ubuntu observations

The hosted analysis recovered app-owned callbacks from the full raw files. The four Ubuntu jobs used the same app archive SHA-256 `1b398e45893fb3453c3d85ff86d699437ea3e81e03e41c7330425702c0b0c0c8`. The initial ring reader rejected the real v3 header. Its continuous publication sampling did not run, so these unrecorded observations cannot characterize the corrected active compositor path. [Hosted dataset](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47488089997/artifacts/15919531657) · [Recoverable observations](../../evidence/results/ios-27-2-initial-graphics-cadence.json) · [Cadence chart](initial-graphics-cadence.html) · [Pinned ring writer source](https://github.com/x86sim/x86sim/blob/v0.11.0/host/simfb/simfb.c#L524)

| Ubuntu configuration and scene | Display-link callbacks, n | Mean callback Hz | Callback p95 | Compose clock Hz |
| --- | ---: | ---: | ---: | ---: |
| System Mesa, Compose | 126 | 0.99 | 3,111.6 ms | 0.94 |
| System Mesa, SwiftUI | 845 | 5.90 | 638.8 ms | — |
| System Mesa one thread, Compose | 123 | 0.94 | 3,086.7 ms | 0.92 |
| Bundled lavapipe, Compose | 140 | 1.08 | 3,008.1 ms | 1.21 |
| Metal disabled, Compose | NOT MEASURED | — | — | — |
| System Mesa, UIKit | NOT MEASURED | — | — | — |

System Mesa Compose recorded two intended 700 ms Canvas tweens at 1,759 and 35,561 ms, and two intended 1,400 ms tweens at 2,077 and 3,160 ms. These intervals describe the Compose coroutine. Default Mesa logged an `llvmpipe-2` segmentation fault at 06:14 UTC during the UIKit launch that timed out. The Metal-disabled boot passed its helper-absence check and launched the fixture. The 185-second observation captured no required Compose export. Its original movie also failed at NVENC startup, an independent capture error. [Default Mesa diagnostic logs](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47486072408/artifacts/15919476610) · [Metal-disabled initial observations](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47486099172/artifacts/15918857649)

The initial injected-input run produced a dark Ubuntu frame with a live status bar. Apple reached the red witness in Compose and SwiftUI. Its AX preparation and screenshot calls timed out before a verified changed pixel. First-visible response and rotation remained unmeasured in that attempt. [Input evidence and screenshots](../../evidence/results/ios-27-2-graphics-input-initial.json) · [Ubuntu input retry](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47488378533)

## Initial Apple observations

The Apple unrecorded display-link averages were 43.47 Hz for Compose, 52.52 Hz for SwiftUI and 56.68 Hz for UIKit, with one sample of each scene. Compose's own frame clock averaged 44.36 Hz. The UIKit recording was 155.035 seconds and verified in the original job. Its display-link average was 56.38 Hz with a p95 interval of 18.03 ms. The UIKit unrecorded p95 was 18.01 ms. Recording reduced measured callback cadence by 0.30 Hz for this one pair. The Apple job reported both encoder output rates and app callbacks separately. [Original Apple recordings and datasets](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47486072408/artifacts/15919034702)

The initial Apple Compose launch command exceeded its 40-second recording timeout. The independent hosted decode verified SwiftUI's 160.028-second H.264 movie, with 9,982 encoded frames and 157 distinct images sampled at 1 Hz. UIKit's 155.035-second movie had 10,087 encoded frames and 155 distinct one-Hz samples. SwiftUI display-link cadence changed from 52.52 Hz without recording to 52.42 Hz with it. The contact sheets visibly show the SwiftUI light and dark themes, feed positions and a filter sheet. The UIKit frames show the onscreen keyboard with sample text, multiple list positions and its filter sheet. The isolated scene replays use the same archive and a new standard Apple guest for each framework. [Hosted decode and raw encoded timing](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47489063471/artifacts/15920110316) · [Comparison data](../../evidence/results/ios-27-2-initial-hosted-graphics-comparison.json) · [Comparison chart](initial-hosted-graphics-comparison.html) · [SwiftUI contact sheet](../../evidence/screenshots/macos-27-2-swiftui-usage-contact.png) · [UIKit contact sheet](../../evidence/screenshots/macos-27-2-uikit-usage-contact.png) · [Isolated Apple replays](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47488816339)

## Ubuntu Compose with system Mesa and one thread

The corrected hosted replay validated SIMFB v3 and produced a 158.883-second H.264 movie at 804 × 1748. Its 9,533 encoded frames include 149 distinct images sampled at 1 Hz. The video shows the Compose feed and detail, both lists moving to different positions, light and dark theme, the native keyboard during sample edits, the embedded UIKit switch changing state, Canvas animation and the Material 3 filters sheet. The visible actions were scripted in the fixture. [Compose usage video and raw datasets](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47488187064/artifacts/15919972114) · [Hosted contact sheet and metrics](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47489657058/artifacts/15919712780) · [Selected frames](../../evidence/screenshots/ubuntu-27-2-one-thread-compose-usage-contact.png)

| Condition | Display link average, p95 | Compose clock average, p95 | SIMFB publication average, p95 | Encoded average |
| --- | --- | --- | --- | --- |
| Unrecorded | 22.28 Hz, 172.82 ms | 22.87 Hz, 161.44 ms | 24.08 Hz, 123.42 ms | — |
| Recorded | 16.31 Hz, 236.97 ms | 16.46 Hz, 227.05 ms | 17.61 Hz, 174.55 ms | 60.00 FPS |

Recording reduced display-link cadence by 5.97 Hz, or 26.8%, in this pair. The intended 700 ms Canvas tween took a median of 985 ms without recording and 1,068.5 ms with recording. The corresponding 1,400 ms tween medians were 1,424 and 1,433.5 ms. There were seven observations per duration in the unrecorded trial and six in the recorded trial. The Apple unrecorded medians were 709 and 1,410.5 ms across eight observations per duration. This comparison describes the animation coroutine. Exact Apple compositor present timing and displayed frame drop rate remain unmeasured. [Matched summary, frame distributions and compositor counters](../../evidence/results/ios-27-2-one-thread-compose-graphics.json)

## Source-matched Apple Compose and Ubuntu bundled Mesa

The isolated Apple Compose recording passed hosted decoding at 155.530 seconds with 153 distinct one-Hz samples. Compose cadence was 51.52 Hz unrecorded and 45.30 Hz recorded, with p95 gaps of 38.43 and 49.83 ms. The 700 ms and 1,400 ms animation medians were 706 and 1,409 ms without recording, and 709 and 1,406 ms with recording. The movie shows list positions, themes, Canvas motion, the embedded switch, the keyboard and the filters sheet. [Apple Compose usage video](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47488816339/artifacts/15920072810) · [Apple Compose selected frames](../../evidence/screenshots/macos-27-2-compose-usage-contact.png)

Bundled lavapipe timed out launching the app in its 60 FPS attempt. The 30 FPS retry produced a 188.600-second H.264 video with 113 distinct one-Hz samples. The captured screen was dark after startup and then reached the feed and a filters sheet that persisted across several sampled times. The recorded Compose clock averaged 5.47 Hz with a 232.89 ms p95. The unrecorded control averaged 0.89 Hz with a 4.628-second p95. The retry and different guest states confound a recording-overhead estimate for bundled Mesa. The recorded trial observed eleven compositor watchdog copies and only one completed 700 ms tween, after 28.718 seconds. [Bundled Mesa usage video and raw files](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47488191553/artifacts/15919019674) · [Selected frames](../../evidence/screenshots/ubuntu-27-2-bundled-compose-usage-contact.png) · [Hosted analysis](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47490169028/artifacts/15920206708) · [Durable data](../../evidence/results/ios-27-2-apple-and-bundled-compose-graphics.json)

## Acceptance and remaining instrumentation

A qualifying video executes the app workload, covers at least 150 encoded seconds and contains at least 20 distinct one-Hz sampled images. Validate the visuals and record any unavailable stage. Encoder throughput and duplicate video output are reported separately from app callbacks and SIMFB. Interpret a Metal-disabled blank frame or absent Compose clock as a possible renderer-limited result and inspect the guest/app logs before assigning a cause.

Actual gesture injection, input-to-first-visible timings and rotation proof need event-correlated instrumentation. macOS does not expose matching SIMFB sequence counters. If a shared clock or a direct compositor measurement is unavailable, state the boundary and uncertainty. A client tap-response duration, app-state marker, encoded FPS or sampled screenshot is never a substitute for first visible response.
