# Qualification checkpoint

The original 41-section brief is the `pasted-text-3.txt` attachment in the project conversation. Its recovered local copy is `/root/.t3/userdata/attachments/33491219-157f-4313-b184-32b54d03bfca-0d87f69a-0340-4cd9-b282-8a7c8fce5c99-txt.txt`. Read the brief and latest user steering before continuing. All experimental execution, including small test suites, runs on standard GitHub Actions. Use the public qualification repository for tests and private ephemeral handoffs for Apple components. Production access, formal licensing, signing credentials, deployment and distribution remain subject to the later deferral and separate authorization in the conversation.

## Original scope

The checkbox tracks closure of the whole group. The CSV and evidence index record narrower passes, failures and open items.

- [x] Sections 2, 5–6, 31–32. Stand up public repo, workflows, issues, milestones, traceability and evidence structure.
- [ ] Sections 3, 7–11, 29–30, 40. Maintain runner, provenance, security and maintenance controls. Runner baselines and private Xcode handoffs are verified. Formal legal and commercial assessment is deferred.
- [ ] Sections 9, 12, 22. Qualify xtool, x86Sim development and xcross independently, then eligible combined and hybrid workflows. Initial Swift simulator builds and an xcross iPhone framework pass. Full SwiftPM/Xcode workspace, ObjC/C/C++, resources, extensions, artifact metadata and signing remain open.
- [ ] Sections 13–14, 17. Verify original Kotlin and Compose across KLIB, interop, framework, final app, rendering, native accessibility, storage, networking and framework integrations. iPhone framework and macOS Compose controls pass. xcross's Linux Compose simulator command rejects the host. x86Sim and xtool KMP integration remain open.
- [ ] Section 16. Verify repeatable Ubuntu boot, install, launch, screenshots, persistence, input, logs, and cleanup. Boot frames are verified. Home screen readiness failed with JIT, AOT and Mesa. Run 47266758744 captured eight boot frames, reaching frame sequence 5681 before launchd disappeared.
- [ ] Sections 18–19. Verify XCTest, XCUITest, Swift Testing, Kotlin and Compose tests, native accessibility, full ui-test-actions sessions, faults, timing and concurrency. macOS AXe and XCUITest controls pass. The opt-in Ubuntu x86Sim adapter passes the authenticated HTTP contract against a deterministic CLI fixture. Verification on a real Linux guest remains open.
- [ ] Section 20. Validate progressive 1/2/6/12-device capacity, isolation, concurrent automation, peer discovery and multiplayer on one runner and across runners. Two macOS sandboxes passed isolation. Ubuntu runtime prerequisite remains open.
- [ ] Sections 15, 21. Physical devices, signing, packaging, distribution and production showcases (NativeCmpKit, Parlor, POS, KiraBot, PassVault and Veyra). Production activity stays deferred where the user deferred it. Actual credentials, hardware or source are separate prerequisites.
- [ ] Sections 23–28. Benchmark matched Linux and macOS ARM64 workloads, preparation, cold/warm runs, capacity, cache, reliability, recovery, setup costs and availability. Five matched UIKit compile/link samples per host and macOS runtime observations exist.
- [ ] Sections 33–39. Finish compatibility matrix, technical gates, migration, review, upstream findings and final reproducible evidence. Self-review is required when no independent review is performed.
- [x] Current follow-up. Verify that a scheduled check launches a coding agent and skips duplicate qualification work. A one-time check completed at 05:01 UTC and observed active run 9 and queued continuation 10.
- [ ] Current follow-up. Qualify the patched ui-test-actions backend with the Linux guest. Diagnose guest termination using launch wrapper, launchd, cgroup and timed framebuffer evidence.

## Next execution

1. Inspect the independent Ubuntu simulator runs with the watchdog disabled ([47270115842](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47270115842)) and with the iOS launchd bootstrap completion signal enabled ([47270538575](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47270538575)). Compare observed process exits, guest launchd and compositor diagnostics, and frame timings to the stock capture. The bootstrap run will exercise UIKit and the patched session after verified home readiness.
2. Verify the independent xcross iPhone `.app` build from original Compose sources ([47270867936](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47270867936)). The signed SDK handoff completed and the private artifact and public workflow secret were removed. Review the build result separately from simulator compatibility.
3. Update this file, the CSV and evidence after each result. Check for active qualification runs before dispatching the same experiment. Save the next concrete action so later automation can resume without repeats.

## Scheduled continuation

The 30-minute T3 Code continuation is bound to the qualification conversation. The scheduler queues it behind an active agent run. The continuation also checks GitHub Actions for equivalent experiments before dispatching. The task ID is `scheduled-task:command:mcp:313bfbf0-d497-4b0d-abcf-9e0dd6bbf49c:schedule-task:ios-linux-qualification-30m-v1`. Disable it when the technical scope is complete or the user cancels it.
