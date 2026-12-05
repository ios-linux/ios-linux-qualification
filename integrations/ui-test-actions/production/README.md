# Production UI Test Actions acceptance

Place `qualify-apps-uita.yml` in `.github/workflows/`. Place `run-acceptance.sh` and `suites/` in `integrations/ui-test-actions/production/` alongside the existing x86Sim integration. Dispatch on `main`. The defaults run the five Ubuntu acceptance jobs in parallel against Option A producer artifacts. Select a single app or the macOS reference producer at dispatch. The macOS reference lane uses a macOS-built application artifact on the same Ubuntu guest and adapter.

## Producer artifacts

For Option A, dispatch with `build_source=ubuntu-option-a` and pass the completed app-phase producer run ID as `app_run_id`. The workflow resolves `<app>-ubuntu-sim-app` for every selected app in that run. The KiraBot artifact uses the pinned `dev.kira.app.uitest` identity.

For a configured handoff, set the Actions variable `QUALIFICATION_UITA_HANDOFFS` to a JSON object mapping a build source to app entries. Each entry names a completed `main` run in the qualification repository and its simulator app artifact.

```json
{
  "ubuntu-option-a": {
    "veyra": {"run_id": "123456789", "artifact": "veyra-ubuntu-sim-app"}
  }
}
```

The artifact contains `simulator-app.tar`, `app.sha256`, and `build-receipt.json`. Its archive has the single expected app bundle at the root. All receipts identify the pinned app source commit, product, bundle ID, arm64 architecture, and iOS Simulator platform. Option A also declares `build_source: ubuntu-option-a` and `build_host: ubuntu-24.04`. Earlier xcross receipts record Ubuntu 24.04, xcross 2.1.3, and SDK Xcode build 27B52. They are retained as historical evidence. The macOS reference uses the existing Xcode 27B52 receipt. The Veyra Option A lane also checks the original Swift host, source plist, executable and plist digests, shared framework identity, and Compose resource digests.

The workflow reuses `QUALIFICATION_COMPONENT_REGISTRY_REF` and `QUALIFICATION_COMPONENT_AGE_IDENTITY` for the encrypted component store. Parlor and NativeCmpKit use their original pinned source journeys. Supply their checkout coordinates as `QUALIFICATION_UITA_PARLOR_REPOSITORY` and `QUALIFICATION_UITA_NATIVECMPKIT_REPOSITORY` secrets, with a read-only `QUALIFICATION_UITA_SOURCE_TOKEN`. Repository coordinates, Apple inputs, session credentials, database bytes, raw logs, screenshots, and AX trees stay on the runner.

## Session and fixture coverage

Single-device suites use `--connection`, `--token-file`, and `--output`. Parlor uses the same connection/token pairs in `--devices` and six same-runner guests. It uses a supported subset when a game cannot seat all six. The dedicated multiplayer workflow uses exact 2/3/4/6-device rosters for supported games, including both same-runner and two-runner WireGuard placement. An eight-device cross-runner dispatch explores the supported larger games. The KiraBot and Veyra fixture servers generate synthetic responses and media on hosted Actions. Provider-control requests use a per-job token.

Optional selector recordings in the artifact include `fixtures/picker.json` for PassVault and `fixtures/showcase-profile.json` for NativeCmpKit. The Veyra collector at `integrations/ui-test-actions/production/fixtures/veyra-native-state.sh` publishes sanitized Room counts, process state, and simulator audio availability in `veyra-native-state.json`. Veyra media gates additionally require recorded UITA routes in the artifact's `fixtures/media-recipe.json`, with `{fixture_origin}` replaced by the workflow, and a probe for actual player and decoder state. System media controls and interruption checks require native stimuli. Veyra's unavailable gates remain nonzero. The download recipe reserves `{fixture_origin}/media/offline-tone.m4a` for this one case. Use `open` to reach the fixture before downloading, `save` to start the transfer, `downloaded` for the positive saved-item selector, and `open_saved` / `play_saved` to reopen and play from the downloaded library after a cold launch with the origin offline. The transfer assertion requires complete byte coverage from successful GET responses after saving starts. Overlapping ranges count once.

NativeCmpKit's unfiltered `--mode all` requires each supported row in the pinned Showcase inventory to have passing evidence. A reviewed supplemental profile can attribute rows to a case using a `covers` array of exact inventory IDs. Such a case needs recorded steps with an interaction followed by an observable assertion and successful before/after captures. Screenshots and AX trees remain private.

KiraBot and PassVault reports list `observed_regressions`, `documented_gaps`, `verification_errors`, and `blocked_checks`. A default run can succeed with documented coverage gaps and reports `passed-with-documented-gaps`. The `strict_all_gates` dispatch input passes `--strict-all-gates` to those two suites and makes gaps fail the job. PassVault's SQLCipher gate uses the installed app's Mach-O evidence and producer receipt to classify the pinned implementation. The encrypted Room payload check remains a separate required gate.

Diagnostic exceptions are limited to guest boot and teardown, read-only lookup of the guest data container, storage/backup and log inspection, in-memory OCR, and separate platform evidence for media, biometrics, or Keychain. Application interactions go through UI Test Actions. Fixture server controls manipulate the synthetic origin. The published artifacts contain result summaries and provenance.
