# Reproducibility

Use GitHub Actions for all installations, builds, checks, tests and measurements. From the repository's Actions tab, choose the workflow and dispatch it on the desired revision. For example, use `gh workflow run runner-inventory.yml -R ios-linux/ios-linux-qualification --ref main`.

| Workflow | Runner labels | Evidence |
| --- | --- | --- |
| Runner inventory | ubuntu-24.04, ubuntu-24.04-arm, macos-15 | Image, OS, CPU, memory, disk, namespace and graphics observations |
| Linux SDK-free object feasibility | ubuntu-24.04, ubuntu-24.04-arm | Clang provenance, compile measurements, Mach-O records and synthetic object files |
| Stock Kotlin Native Apple-target KLIB | ubuntu-24.04 | Original Kotlin source, compiler provenance, KLIB inspection and checksums |
| Upstream package integrity | ubuntu-24.04 | Release digest verification, archive inventory, unprivileged CLI and xcross build attestation |
| macOS native accessibility reference | macos-15 | Passing XCUITest and captured injected failure |
| macOS Kotlin and Compose reference | macos-26 | Static framework provenance, Swift app build and simulator observations |
| ui-test-actions macOS loopback reference | macos-15 | Native backend identity, authenticated interaction assertions and synthetic screen |
| macOS simulator reference | macos-15 | Xcode, SDK and runtime provenance, build log, Mach-O inspection, app marker and screenshot |

Download the run artifact and match its run ID, attempt, source commit and image to the evidence index. Runner images may roll between dispatches. The macOS reference selects the latest installed compatible iPhone pairing and records the runtime and build that it actually used. Pin the Xcode and runtime pairing before using it in a matched benchmark.
