# ui-test-actions on Linux with x86Sim

The integration applies a downstream patch to ui-test-actions commit `bdb80c8cb288f839b4ca06f45271f320b7fff1f4`. The pinned iOS session validates Darwin before backend selection. Its usual native iOS path opens CoreSimulator, calls `xcrun simctl`, and starts AXe or an XCTest backend. The patch selects a dedicated Linux driver and bypasses that macOS-specific initialization for the new driver alone.

On a standard Ubuntu Actions runner, check out the pinned source under `.deps/ui-test-actions` and provision and boot x86Sim. Install the synthetic UIKit fixture before starting the session. From the qualification checkout, execute:

```bash
bash integrations/ui-test-actions/x86sim-session.sh qualification \
  "$RUNNER_TEMP/runtime-evidence" "$(command -v x86sim)" real-ios-guest
```

The harness applies the patch, copies the driver into the ephemeral checkout, creates a Python virtual environment, and starts an authenticated loopback session. The upstream session installs its pinned Pillow dependency. The driver uses x86Sim for screenshots, native accessibility snapshots, taps, launch and termination. It validates snapshot schema and screenshot geometry, projects UIKit points to display pixels for touch, and redacts secure fields before HTTP responses. The session takes a preselected device name and a comma-separated bundle allowlist. Existing sandbox and device ownership are managed by the calling workflow.

| Scope | Verification |
| --- | --- |
| HTTP/authentication, outside-bundle rejection, screenshot resize, AX mapping, touch coordinate scaling, lifecycle | Run the Ubuntu contract workflow against the synthetic CLI boundary. The real upstream session and local HTTP client execute in this test. |
| Install, launch, UIKit rendering, native Apple AX and tap state change | Verified on real iOS 27.2 in hosted Ubuntu. The patched session restarts the app, reads its native counter and captures the visible change after an authenticated tap. [Run evidence](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47271433611/artifacts/15812471528) |
| Discovery, multi-device isolation and concurrency | The `parallel_ui` option passed with two independently selected iOS guests on one Ubuntu runner. Both sessions used device leases, verified their credentials and outside-bundle denial, changed their own accessible count from 0 to 1, and captured separate screenshots. Per-request timing remains open. [Parallel session evidence](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47277861605/artifacts/15814344720) |
| Full AX traits and hierarchy, SwiftUI and Compose semantics, precision and recall | The CLI reports a flat native snapshot. The configured SwiftUI secure field passed redaction on a real guest. [Secure field evidence](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47294952563) |
| Native swipe and long press | The authenticated client verified both resulting UIKit labels on iOS 27.2. [Gesture evidence](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47298569570/artifacts/15824104759) |
| Text entry, keyboard, remote transport, recording, takeover, timeouts and recovery | UIKit and Compose printable text and Return passed. Recording captured both UIKit counter states through an authenticated session. Remote transport, takeover and broader error recovery remain open. [Compose keyboard](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47330430060/artifacts/15841885539) |
| Matched native macOS comparison | One matching UIKit session per host with 15 native observations per session. Alternate x86Sim direct/MCP/XCTest transports remain separate. [Runtime measurements](../../reports/performance/ios-27-2-runtime.md) |

The synthetic CLI boundary is a test fixture. A passing fixture result establishes the session and driver contract. Use `real-ios-guest` evidence for claims about iOS execution.
The x86Sim guest can report a SwiftUI secure field as `textfield`. Set `UI_TEST_IOS_SECURE_FIELD_IDS` to the comma-separated, stable accessibility IDs for known secure controls in allowed apps. The driver strips their labels, values and identifiers from the client observation and retains an explicit password indicator. Dispatch `ui_secure_field=true` with the private simulator and SDK handoff. The workflow builds the original fixture with xtool and verifies redaction of the synthetic seeded value through the authenticated client.

The driver filters entries marked `ocr` in the x86Sim snapshot before returning its native accessibility tree. The tree's performance metadata reports the excluded count. Raw x86Sim observations may still contain separately marked OCR entries.

The `ui_latency=gestures` option enables an original UIKit gesture surface. The authenticated client performs a swipe and a long press and checks the resulting app-owned native labels. The contract fixture also checks the CLI translations for both operations.

The `ui_latency=keyboard` option enables the UIKit text field. The session checks that typing requires a focused, visible native field in an allowed app. The driver sends short printable ASCII and Return through x86Sim's hardware input path. The passing trial observed the exact received text and refocused the field before Return to verify submission. The initial software input route returned HTTP 503 after native focus was verified. [Failure evidence](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47303123475/artifacts/15826342003) · [Passing hardware route](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47313263834/artifacts/15831790199)

Use `xcross_app=simulator` and `compose_app_jit=keyboard-targeted` to run the passing authenticated keyboard assertions on the original Compose text field. The workflow scopes the client to the Compose bundle and records app-owned native observations and screenshots. The combined SDK and simulator handoff is required. Set `UI_TEST_IOS_X86SIM_TEXT_MODE=software-targeted` when using this path outside the qualification workflow. The driver requires native focus in an allowlisted app and passes the field reference to `x86sim type --into`. The host must run the verified x86Sim release. The unqualified `keyboard` and `keyboard-software` modes reproduce the hardware and untargeted software trials. [Targeted Ubuntu evidence](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47330430060/artifacts/15841885539)
