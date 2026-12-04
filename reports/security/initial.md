# Security and supply-chain observations

Public jobs use standard hosted runners, read-only token scopes and pinned actions. Checkout credentials are discarded after checkout. Repository secret scanning and push protection are enabled. No production inputs are needed for the synthetic fixtures.

| Input | Observed handling | Scope that still needs review |
| --- | --- | --- |
| xtool AppImage | Versioned release asset, SHA-256 verified, SquashFS file inventory and unprivileged extracted CLI help | Full AppImage startup and SDK/setup paths. The pinned release build uses a mutable linuxdeploy distribution. |
| x86Sim AppImage | Versioned release asset, SHA-256 verified, SquashFS inventory and unprivileged extracted CLI help | Darling and bundled dependency provenance, runtime acquisition, installation of a privileged Darling helper and device data exposure. |
| xcross release | Versioned archive, SHA-256, attestation tied to repository, source revision, tag and workflow, isolated CLI version check | Distribution matrix, compiler overlays, platform-library provenance, account-authenticated steps and deployment. |
| ui-test-actions and AXe | Pinned public source and checksum-pinned AXe archive over authenticated local transport | Dependency and session lifecycle validation beyond the single fixture, full secure field and accessibility tree coverage. |

Both Ubuntu inventory probes failed to create an ordinary unprivileged user namespace. The AppImage checks extract using the system SquashFS reader and avoid running the AppImage wrappers. A full x86Sim assessment must validate the specific permitted runner security configuration before using any runtime. [Runner inventory](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47240235768) · [Package run](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47242033969)
