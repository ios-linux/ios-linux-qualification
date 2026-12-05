# ui-test-actions on Linux with x86Sim

The integration applies a downstream patch to ui-test-actions commit `bdb80c8cb288f839b4ca06f45271f320b7fff1f4`. The pinned iOS session validates Darwin before backend selection. Its usual native iOS path opens CoreSimulator, calls `xcrun simctl`, and starts AXe or an XCTest backend. The patch selects a dedicated Linux driver and bypasses that macOS-specific initialization for the new driver alone.

On a standard Ubuntu Actions runner, check out the pinned source under `.deps/ui-test-actions` and provision and boot x86Sim. Install the synthetic UIKit fixture before starting the session. From the qualification checkout, execute:

```bash
bash integrations/ui-test-actions/x86sim-session.sh qualification \
  "$RUNNER_TEMP/runtime-evidence" "$(command -v x86sim)" real-ios-guest
```

The harness applies the patch, copies the driver into the ephemeral checkout, creates a Python virtual environment, and starts an authenticated loopback session. The upstream session installs its pinned Pillow dependency. The driver uses x86Sim for screenshots, native accessibility snapshots, taps, launch and termination. It validates snapshot schema and screenshot geometry and redacts secure fields before HTTP responses. For a simple element click, the action's fresh observation must identify a unique, visible and enabled native element in the foreground app. The driver uses that element's reference and x86Sim resolves it against the live screen again before tapping. Explicit coordinates and selections without a matching native ID use the logical point route. The session takes a preselected device name and a comma-separated bundle allowlist. Existing sandbox and device ownership are managed by the calling workflow.

| Scope | Verification |
| --- | --- |
| HTTP/authentication, outside-bundle rejection, screenshot resize, AX mapping, touch coordinate scaling, lifecycle | Run the Ubuntu contract workflow against the synthetic CLI boundary. The real upstream session and local HTTP client execute in this test. |
| Install, launch, UIKit rendering, native Apple AX and tap state change | Verified on iPhone 17 Pro and iPad mini A17 Pro on real iOS 27.2 in hosted Ubuntu. The patched session restarts the app, reads its native counter and captures the visible change after an authenticated tap. [iPhone](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47417637366/artifacts/15886655772) · [iPad](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47415294006/artifacts/15885387916) |
| Discovery, multi-device isolation and concurrency | The `parallel_ui` option passed with two independently selected iOS guests on one Ubuntu runner. Both sessions used device leases, verified their credentials and outside-bundle denial, changed their own accessible count from 0 to 1, and captured separate screenshots. Per-request timing remains open. [Parallel session evidence](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47277861605/artifacts/15814344720) |
| AX traits, ancestry, and control state | The opt-in authenticated tree verified the original disabled UIKit button, its `notEnabled` trait and group ancestry. The hidden child and other-app metadata were absent. The same authenticated session passed the native tap. [Hosted checks and separate Settings failure](../../evidence/results/ui-test-actions-ubuntu-native-traits-and-ancestor-path.json) |
| Native swipe, long press and drag | The authenticated client verified both resulting UIKit labels on iOS 27.2. [Gesture evidence](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47298569570/artifacts/15824104759) · [Drag evidence](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47333017146/artifacts/15839938504) |
| Text entry, keyboard, remote transport, recording, takeover, timeouts and recovery | UIKit and Compose printable text and Return passed. Recording captured both UIKit counter states through an authenticated session. Takeover fencing and incremental native diff passed. A controller on a separate Ubuntu runner authenticated over private HTTPS and verified the native counter change. [Compose keyboard](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47330430060/artifacts/15841885539) · [Remote result](../../evidence/results/ui-test-actions-x86sim-private-native-session.json) |
| Matched native macOS comparison | One matching UIKit session per host with 15 native observations per session. Alternate x86Sim direct/MCP/XCTest transports remain separate. [Runtime measurements](../../reports/performance/ios-27-2-runtime.md) |

The synthetic CLI boundary is a test fixture. A passing fixture result establishes the session and driver contract. Use `real-ios-guest` evidence for claims about iOS execution.
The x86Sim guest can report a SwiftUI secure field as `textfield`. Set `UI_TEST_IOS_SECURE_FIELD_IDS` to the comma-separated, stable accessibility IDs for known secure controls in allowed apps. The driver strips their labels, values and identifiers from the client observation and retains an explicit password indicator. Dispatch `ui_secure_field=true` with the private simulator and SDK handoff. The workflow builds the original fixture with xtool and verifies redaction of the synthetic seeded value through the authenticated client.

The v0.11.0 `ui_latency=secure-role` trial left that override unset. The original synthetic value was absent from the observed responses. The one app-owned candidate had no password indicator, so automatic classification failed. Consult the configured path for the verified fixture behavior. [Native classification result](../../evidence/results/ui-test-actions-ubuntu-automatic-secure-classification.json) · [Configured redaction result](../../evidence/results/ui-test-actions-ubuntu-secure-field.json)

The driver filters entries marked `ocr` in the x86Sim snapshot before returning its native accessibility tree. The tree's performance metadata reports the excluded count. Raw x86Sim observations may still contain separately marked OCR entries.

Dispatch `ui_latency=secure-focus` with the signed simulator and SDK handoff to inspect the original SwiftUI field after an authenticated native tap. The hosted probe checks the first-responder kind and masking in the original app's process. It verified the native `securefield` kind and mask. The authenticated tree exposed no synthetic value and classified zero nodes as passwords without an identifier override. [Hosted evidence](../../evidence/results/ubuntu-swiftui-secure-focus-native-masking.json) · [Pinned SIMAX focus protocol](https://github.com/x86sim/x86sim/blob/v0.11.0/docs/protocols/SIMAX.md#focus-who-has-the-keyboard)

Select `ui_latency=secure-focus-classify` to test the experimental driver option on the original SwiftUI fixture with a sibling plain-text control. With `UI_TEST_IOS_X86SIM_SECURE_FOCUS=1`, the pinned driver reads the selected device's UDID from its x86Sim data directory and checks the process, bundle and focused object on the local SIMAX connection. It redacts a verified secure field in the authenticated tree and denies text insertion into it. The opt-in only observes the current native first responder. Configure known identifiers for secure fields that need redaction while unfocused. [Native identity evidence](../../evidence/results/ubuntu-swiftui-secure-focus-tree-mapping.json)

Set `UI_TEST_IOS_X86SIM_NATIVE_DETAILS=1` to request the richer v0.11.0 `ax-inspect` snapshot for a session. Full tree observations add `native.traits` and `native.ancestor_path` for allowlisted, non-secure app nodes where x86Sim provides that data. Each ancestor has a native class and its accessibility identifier when available. The path contains no free-form ancestor labels. The x86Sim tree exposes ancestors as a path, so the API does not assign parent node IDs from it. Dispatch `ui_latency=accessibility-detailed` to test this opt-in on the original UIKit fixture. [Pinned x86Sim inspector protocol](https://github.com/x86sim/x86sim/blob/v0.11.0/docs/protocols/SIMAX.md#the-inspector-tree-with-full)

The `ui_latency=gestures` option enables an original UIKit gesture surface. The authenticated client performs a swipe and a long press and checks the resulting app-owned native labels. The contract fixture also checks the CLI translations for both operations.

The `ui_latency=keyboard` option enables the UIKit text field. The session checks that typing requires a focused, visible native field in an allowed app. The driver sends short printable ASCII and Return through x86Sim's hardware input path. The passing trial observed the exact received text and refocused the field before Return to verify submission. The initial software input route returned HTTP 503 after native focus was verified. [Failure evidence](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47303123475/artifacts/15826342003) · [Passing hardware route](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47313263834/artifacts/15831790199)

The retired Ubuntu xcross lane used `xcross_app=simulator` and `compose_app_jit=keyboard-targeted` for the authenticated assertions on the original Compose text field. The workflow scopes the client to the Compose bundle and records app-owned native observations and screenshots. The combined SDK and simulator handoff is required. Set `UI_TEST_IOS_X86SIM_TEXT_MODE=software-targeted` when using this path outside the qualification workflow. The driver requires native focus in an allowlisted app and passes the field reference to `x86sim type --into`. The host must run the verified x86Sim release. The unqualified `keyboard` and `keyboard-software` modes reproduce the hardware and untargeted software trials. [Targeted Ubuntu evidence](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47330430060/artifacts/15841885539)

The historical Ubuntu switch trial used `xcross_app=simulator` and `compose_app_jit=uikit-interop` with the combined SDK and simulator handoff. The driver uses x86Sim's timed touch path for two 110 ms presses. The verifier requires native switch values off, on and off, a Compose event count of two, and the expected colors in all three frames. The first Ubuntu point-tap run rendered the control and kept its initial value. The `uikit-interop-selector` mode uses the native accessibility identifier and requires the x86Sim element route before accepting either state change. The physical drag mode remains independently measurable. [Ubuntu point-tap result](../../evidence/results/ubuntu-xcross-compose-uikit-switch-ordinary-tap.json) · [Timed-touch replay](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47466403220)

Select `ui_latency=session-control` to reproduce authenticated takeover, settle and an exact incremental snapshot diff on Ubuntu. The driver preserves x86Sim's foreground application identifier even when SpringBoard status elements change ordering. The verified native fixture rejected an action during takeover and exposed the count changing from 0 to 1 after release. [Real-guest result](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47339254951/artifacts/15846125000)

Select `ui_latency=lifecycle-api` with the private simulator handoff to reproduce the native application state and cancellation checks. The adapter reads the v0.11.0 `app-state --json` envelope for the selected device and returns process IDs only for the allowlisted app. The test stops the original app, confirms it has no process, starts a fresh process, observes a missing-element timeout and cancels a second wait after the ledger reports it running. [CLI schema](https://github.com/x86sim/x86sim/blob/fad3d771930c05f526d7c92d43740f1eb3d3cb24/docs/schema/app-state.json) · [Live Ubuntu result](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47344482042/artifacts/15846179634)

The historical targeted Linux Unicode run used `compose_app_jit=keyboard-unicode` with `xcross_app=simulator` for the exact sample. The macOS reference exposes native and clipboard input separately as `keyboard_unicode` and `keyboard_unicode_clipboard`. [Ubuntu Unicode evidence](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47339425584/artifacts/15846426593)

Use `compose_app_jit=uikit-interop-toggle` to verify the patched `element.toggle` route for left-to-right UIKit switches on Ubuntu. The workflow opts in with `UI_TEST_IOS_X86SIM_SWITCH_DRAG=1`. The driver resolves a unique visible native switch from the current app, derives the direction from its current value, and verifies the changed state after the drag. The existing click and pointer inputs can be exercised independently.

The Linux session accepts `UI_TEST_APP_INSTALLS` as a runner-side JSON object, for example
`{"org.ioslinuxqualification.reference":"/path/to/Reference.app"}`. The bundle must also be in
`UI_TEST_APP_IDS`. The adapter checks the configured directory's `Info.plist` and confirms
installation with `app.status`. The authenticated `app.install` request takes only an app ID.

`app.background` sends Home to the selected device when the app is active. `app.foreground`
uses x86Sim's guest app activation command for a running app. Both verify the native
foreground state and original process IDs. Foreground with `wait_ready: true` also waits for
a visible app-owned AX element. Use `app.launch` to start a stopped app.

`text.replace` accepts an empty string or up to 256 printable characters with no leading hyphen.
Pass a selector, reference, or ID with snapshot ID to target a field, or focus the field first. The command
uses targeted software entry regardless of the session's append mode. It requires an
app-owned native first responder with a matching process and object identity before
dispatch, then verifies the same target and value through native AX and SIMAX readback.
Secure fields and fields without verifiable native focus are rejected. For tree redaction,
keep the configured secure IDs and enable `UI_TEST_IOS_X86SIM_SECURE_FOCUS=1` where supported.

The Ubuntu synthetic CLI contract exercises fresh install and allowlist rejection,
background/foreground with PID preservation and PID change detection, scoped Unicode
replacement, clearing, readback mismatch, focus loss, and secure-field redaction.

## Backend selection and paired leases

Set `UI_TEST_TARGET=ios UI_TEST_IOS_BACKEND=x86sim` on Linux. The executable defaults to `x86sim` on PATH. Existing callers can still select it by supplying `UI_TEST_IOS_X86SIM` with an explicit path. Each session requires a prebooted device and a nonempty bundle allowlist. With both backend settings absent, Darwin follows the pinned native iOS startup path. The Ubuntu unit test mocks the host and verifies that the session calls the native simulator opener. Backend selection and device operations are tracked in [upstream #85](https://github.com/ui-test-actions/ui-test-actions/issues/85).

For [upstream #86](https://github.com/ui-test-actions/ui-test-actions/issues/86), `x86sim_leases.py` manages child processes and control directories. UITA owns bearer authentication and the shared device lock store. `lease-contract.sh` prepares an ephemeral patched checkout and runs the same HTTP client against either the fixture CLI or the two installed UIKit guests. Each guest uses its own bundle, device profile, bearer and output directory. See DESIGN.md alongside this README for the dispatch command and acceptance checks.
