# Production UI Test Actions acceptance

Place `qualify-apps-uita.yml` in `.github/workflows/`. Place `run-acceptance.sh` and `suites/` in `integrations/ui-test-actions/production/` alongside the existing x86Sim integration. Dispatch on `main`. The defaults run the five Ubuntu acceptance jobs in parallel against Option A producer artifacts. Select a single app or one of the other producer lanes at dispatch. The macOS reference lane uses a macOS-built application artifact on the same Ubuntu guest and adapter.

## Producer artifacts

Set the Actions variable `QUALIFICATION_UITA_HANDOFFS` to a JSON object mapping a build source to app entries. Each entry names a completed `main` run in the qualification repository and its simulator app artifact.

```json
{
  "ubuntu-option-a": {
    "veyra": {"run_id": "123456789", "artifact": "veyra-ubuntu-sim-app"}
  }
}
```

The artifact contains `simulator-app.tar`, `app.sha256`, and `build-receipt.json`. Its archive has the single expected app bundle at the root. All receipts identify the pinned app source commit, product, bundle ID, arm64 architecture, and iOS Simulator platform. Option A also declares `build_source: ubuntu-option-a` and `build_host: ubuntu-24.04`. The transitional lane requires Ubuntu 24.04, xcross 2.1.3, and SDK Xcode build 27B52. The macOS reference uses the existing Xcode 27B52 receipt. The Veyra Ubuntu lanes also check the original Swift host, source plist, executable and plist digests, shared framework identity, and Compose resource digests.

The workflow reuses `QUALIFICATION_COMPONENT_REGISTRY_REF` and `QUALIFICATION_COMPONENT_AGE_IDENTITY` for the encrypted component store. Parlor and NativeCmpKit use their original pinned source journeys. Supply their checkout coordinates as `QUALIFICATION_UITA_PARLOR_REPOSITORY` and `QUALIFICATION_UITA_NATIVECMPKIT_REPOSITORY` secrets, with a read-only `QUALIFICATION_UITA_SOURCE_TOKEN`. Repository coordinates, Apple inputs, session credentials, database bytes, raw logs, screenshots, and AX trees stay on the runner.

## Session and fixture coverage

Single-device suites use `--connection`, `--token-file`, and `--output`. Parlor uses the same connection/token pairs in `--devices` and six same-runner guests. It uses a supported subset for the smaller rosters. The KiraBot and Veyra fixture servers generate synthetic responses and media on hosted Actions. Provider-control requests use a per-job token.

Optional selector recordings in the artifact include `fixtures/picker.json` for PassVault and `fixtures/showcase-profile.json` for NativeCmpKit. Veyra media needs `fixtures/media-recipe.json` in the artifact and a trusted executable `integrations/ui-test-actions/production/fixtures/veyra-native-state.sh` in the qualification checkout. The workflow substitutes `{fixture_origin}` in the recipe and passes the collector the device, bundle ID, and output path for atomic native-state JSON samples. System media controls and interruption coverage need a working native stimulus. The KiraBot microphone, playback, keyed database, and live voice lanes need corresponding runtime fixtures and receipts. PassVault upgrade needs a newer app in a second allowlisted UITA session for the same guest, while biometrics and protected Keychain checks need a simulator diagnostic runner. Missing required inputs remain blocked and cause a nonzero result. A known PassVault SQLCipher failure also remains a nonzero gate.

Diagnostic exceptions are limited to guest boot and teardown, read-only lookup of the guest data container, storage/backup and log inspection, in-memory OCR, and separate platform evidence for media, biometrics, or Keychain. Application interactions go through UI Test Actions. Fixture server controls manipulate the synthetic origin. The published artifacts contain result summaries and provenance.
