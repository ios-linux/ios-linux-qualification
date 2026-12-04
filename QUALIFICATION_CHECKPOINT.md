# Qualification checkpoint

The original 41-section brief is the `pasted-text-3.txt` attachment in the project conversation. Its recovered local copy is `/root/.t3/userdata/attachments/33491219-157f-4313-b184-32b54d03bfca-0d87f69a-0340-4cd9-b282-8a7c8fce5c99-txt.txt`. Read the brief and latest user steering before continuing. All experimental execution, including small test suites, runs on standard GitHub Actions. Use the public qualification repository for tests and private ephemeral handoffs for Apple components. Production access, formal licensing, signing credentials, deployment and distribution remain subject to the later deferral and separate authorization in the conversation.

## Original scope

Each number matches a section of the original brief. A checkbox marks closure of that section. The CSV and evidence index track individual claims and runs.

- [ ] 1. Qualify xtool, x86Sim and xcross from source through the relevant build, simulator and automation paths on standard Actions.
- [x] 2. Create the public repository, contributor and reproduction documentation, issues and milestones.
- [ ] 3. Complete the standard-runner environment matrix. Ubuntu x86-64, Ubuntu ARM64 and macOS ARM64 observations exist. Record the host and any macOS preparation per experiment.
- [x] 4. Agent isolation and responsibilities. This phase uses the primary agent and its own review. Independent agents were optional in the brief.
- [x] 5. Create the dependency-ordered roadmap and waves. Update dependencies whenever new evidence changes the next experiment.
- [x] 6. Maintain issue links, traceability, evidence index and status. Keep verified, failed, pending and deferred results distinguishable.
- [x] 7. Remove the mandatory legal gate per later steering. Production licensing review is deferred, and technical tests use the authorized preparation paths.
- [x] 8. Keep private inputs out of the public repository and public evidence. SDK and runtime-support packages use a private signed handoff with post-receipt cleanup.
- [ ] 9. Complete tool and supporting-project architecture coverage for build, translation, graphics, runtime, SDK acquisition and automation.
- [ ] 10. Finish environment limits and availability. Record filesystem capacity, memory, CPU, kernel, dependencies, runner images and graphics paths per relevant job.
- [ ] 11. Finish build provenance verification. Archive digests and selected Mach-O checks exist. Add compiler, linker, binary, dependency, entitlement and deployment-target evidence per fixture.
- [ ] 12. Qualify SwiftPM, Xcode workspaces, UIKit, SwiftUI, Objective-C, C/C++, extensions and Apple resource tooling. The initial simulator builds and native UIKit qualification are separate evidence.
- [ ] 13. Follow original Kotlin through KLIB, cinterop, Apple targets, framework and app. The xcross iPhone framework and app both passed on Ubuntu. Linux xcross simulator provisioning and broader KMP toolchain combinations remain open.
- [ ] 14. Verify Compose rendering, layout, animation, text, scrolling, input, state changes and screenshot correctness in the Linux guest. macOS controls pass.
- [ ] 15. Qualify technical packaging evidence. Physical deployment, production signing and distribution remain deferred and require hardware or authorized credentials.
- [ ] 16. Repeat Linux simulator boot, install, launch, screenshot and input. Verify persistence, recovery, device lifecycle, logs and cleanup. The watchdog-disabled run reached home and passed the first native app interaction.
- [ ] 17. Exercise remaining iOS framework capabilities across UI, storage, networking and multimedia. Native UIKit accessibility has first-run evidence on Ubuntu.
- [ ] 18. Verify XCTest, XCUITest, Swift Testing and Kotlin/Compose tests including negative cases. macOS XCUITest has a proven control. Linux suites remain open.
- [ ] 19. Verify ui-test-actions on the real Ubuntu guest, including lifecycle, gestures, native accessibility, secure fields, timing, error handling and concurrency. The pinned patch passed the Ubuntu HTTP contract and a real iOS lifecycle, native tap and screenshot. Native macOS AXe passed. Extended input and concurrency remain open.
- [ ] 20. Run 1/2/3/4/6/8/12-device capacity progression where headroom allows, same-runner and cross-runner isolation, discovery and multiplayer. Two macOS sandboxes passed isolation. The first Ubuntu retry reached one device, then the second hit the default load limit. The next workflow raises only its admission threshold and records limits and isolation.
- [ ] 21. Production applications NativeCmpKit, Parlor, POS, KiraBot, PassVault and Veyra. Production activity and formal readiness are deferred. Workspace access, authorized fixtures, credentials or hardware may be separate prerequisites.
- [ ] 22. Compare configurations A–J in the brief. Preserve independent tool runs and explicitly identify macOS preparation in hybrid results. Runtime interoperability across the separate build tools remains open.
- [ ] 23. Apply progressive repetitions, matched and practical configurations, artifact tracing and statistical reporting. Five matched UIKit compile/link samples per Linux and macOS ARM64 exist.
- [ ] 24. Complete performance measurements across preparation, builds, boot, rendering, app lifecycle, UI automation, tests and multi-device execution. Separate success-only timing from failure counts.
- [ ] 25. Evaluate each performance target in the brief against evidence.
- [ ] 26. Evaluate safe cache, disk, graphics, startup and job-level optimizations. Some AOT and graphics variants have evidence. Repeat after successful Linux boot.
- [ ] 27. Qualify cold/warm reliability, repeated boot, long-running stability and recovery from failure.
- [ ] 28. Finish Actions standard-runner capacity, cost and parallelism analysis from measured workload durations and capacity.
- [ ] 29. Finish technical security and supply-chain review. Formal licensing, production secrets and signing review are deferred.
- [ ] 30. Evaluate upgrades, pinning, tool maintenance, rollback and future Xcode, iOS, Kotlin and runner compatibility.
- [x] 31. Establish source fixtures, workflows, reports and evidence in the public repository.
- [x] 32. Establish run-linked evidence and capability classification. Keep applying the criteria as results arrive.
- [ ] 33. Complete the compatibility matrix with reproducible evidence and limitations by configuration.
- [ ] 34. Complete scoped technical decision gates. Production gates remain deferred.
- [ ] 35. Document migration options and the evidence needed for a later production decision.
- [ ] 36. Finish primary-agent engineering review and challenge reproducibility, assumptions and regressions.
- [ ] 37. Record reproducible upstream issues and attach minimal sanitized evidence for each remaining tool defect.
- [ ] 38. Complete the executive summary, research, reproduction, performance, compatibility, KMP, automation, multi-device, security, cost and review deliverables. Mark production deliverables deferred as applicable.
- [ ] 39. Verify the technical definition of done across all requested paths and inventory remaining production prerequisites.
- [x] 40. Run qualification on standard GitHub Actions and preserve resulting evidence and source revisions. Keep this rule for later experiments.
- [x] 41. Start execution with the repository baseline and independent tool probes.
- [x] Current follow-up. Verify that a scheduled check launches a coding agent and skips duplicate qualification work. A one-time check completed at 05:01 UTC and observed active run 9 and queued continuation 10.
- [x] Current follow-up. Verify the patched ui-test-actions backend with the Linux guest for the original tap fixture. Diagnose guest termination with the watchdog decision log and timed framebuffer evidence.

## Next execution

1. The watchdog-disabled run [47270115842](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47270115842) went from boot to native UIKit interaction. The default-watchdog bootstrap run [47270538575](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47270538575) captured the decision `no frame 181 s into the boot`. Run [47271433611](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47271433611) passed the real patched client and hit the second-device admission limit. The 420-second no-frame threshold passed boot, UIKit and ui-test-actions with the watchdog still enabled in [47273026017](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47273026017).
2. The independent xcross iPhone `.app` build [47270867936](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47270867936) passed. The app has a device Mach-O. The combined workflow [47275963268](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47275963268) tests x86Sim's documented iPhone app conversion after building it on Ubuntu. The separate macOS simulator build [47272125747](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47272125747) installed and launched on the Ubuntu guest. Retry [47274980448](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47274980448) checks its Compose startup marker, expected colors and native action. Local cinterop [47275209439](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47275209439) disabled both Apple Gradle targets and exposed a dependency task ordering error. The prebuilt binding experiment [47276207089](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47276207089) tests Linux framework consumption separately.
3. The privately staged XCUITest suite [47272638900](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47272638900) was blocked by the unversioned `llvm-lipo` dependency before test execution. Inspect the corrected retry [47274707157](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47274707157). The iPhone 17 Pro macOS benchmark [47272544874](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47272544874) passed and is recorded in the runtime measurements report.
4. Verify the combined xtool and x86Sim SwiftUI workflow and second-device retry [47273665924](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47273665924). The verified private `simulator-sdk` handoff supplied both Xcode component sets and the transfer artifact and secret were removed. After two usable devices, measure resource headroom and continue with concurrent patched sessions and the next safe device count.
5. [Ubuntu](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47274104136) passed all three warm restarts and preserved native app state. Inspect the repeat workload on [macOS ARM64](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47275414751). Test P2P on two usable guests after the retry. Keep direct connections and local discovery separate. Upstream reports on-device Bonjour and a gap for host-LAN mDNS. [Upstream parity notes](https://github.com/x86sim/x86sim/blob/e34c5084cc80b30a096ff6eee49d753b0868eb34/docs/PARITY.md)
6. Inspect x86Sim's separate Swift Build path [47276486414](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47276486414). It imports the privately staged SDK, installs the documented Swift Build component and builds the original Xcode project on Ubuntu. The SwiftPM-style `dev setup verify` passed in the earlier independent run.
7. Update this file, the CSV and evidence after each result. Check for active qualification runs before dispatching the same experiment. Save the next concrete action so later automation can resume without repeats.

## Scheduled continuation

The 30-minute T3 Code continuation is bound to the qualification conversation. The scheduler queues it behind an active agent run. A scheduled one-time proof completed at 05:01 UTC and returned `QUALIFICATION_SCHEDULER_EXECUTED`. The 05:24 UTC interval tick advanced the due time to 05:54 UTC and retained one queued continuation while the current run stayed active. The continuation also checks GitHub Actions for equivalent experiments before dispatching. The task ID is `scheduled-task:command:mcp:313bfbf0-d497-4b0d-abcf-9e0dd6bbf49c:schedule-task:ios-linux-qualification-30m-v1`. Disable it when the technical scope is complete or the user cancels it.
