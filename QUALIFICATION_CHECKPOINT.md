# Qualification checkpoint

The original 41-section brief is the `pasted-text-3.txt` attachment in the project conversation. Its recovered local copy is `/root/.t3/userdata/attachments/33491219-157f-4313-b184-32b54d03bfca-0d87f69a-0340-4cd9-b282-8a7c8fce5c99-txt.txt`. Read the brief and latest user steering before continuing. All experimental execution, including small test suites, runs on standard GitHub Actions. Use the public qualification repository for tests and private ephemeral handoffs for Apple components. Production access, formal licensing, signing credentials, deployment and distribution remain subject to the later deferral and separate authorization in the conversation.

## Original scope

The checkbox tracks closure of the whole group. The CSV and evidence index record narrower passes, failures and open items.

- [x] Sections 2, 5–6, 31–32. Stand up public repo, workflows, issues, milestones, traceability and evidence structure.
- [ ] Sections 3, 7–11, 29–30, 40. Maintain runner, provenance, security and maintenance controls. Runner baselines and private Xcode handoffs are verified. Formal legal and commercial assessment is deferred.
- [ ] Sections 9, 12, 22. Qualify xtool, x86Sim development and xcross independently, then eligible combined and hybrid workflows. Initial Swift simulator builds and an xcross iPhone framework pass. Full SwiftPM/Xcode workspace, ObjC/C/C++, resources, extensions, artifact metadata and signing remain open.
- [ ] Sections 13–14, 17. Verify original Kotlin and Compose across KLIB, interop, framework, final app, rendering, native accessibility, storage, networking and framework integrations. iPhone framework and macOS Compose controls pass. xcross's Linux Compose simulator command rejects the host. x86Sim and xtool KMP integration remain open.
- [ ] Section 16. Verify repeatable Ubuntu boot, install, launch, screenshots, persistence, input, logs, and cleanup. Boot frames are verified. Home screen readiness failed with JIT, AOT and Mesa. Run 47266758744 captured eight boot frames, reaching frame sequence 5681 before launchd disappeared.
- [ ] Sections 18–19. Verify XCTest, XCUITest, Swift Testing, Kotlin and Compose tests, native accessibility, full ui-test-actions sessions, faults, timing and concurrency. macOS AXe and XCUITest controls pass. Ubuntu requires a native x86Sim adapter.
- [ ] Section 20. Validate progressive 1/2/6/12-device capacity, isolation, concurrent automation, peer discovery and multiplayer on one runner and across runners. Two macOS sandboxes passed isolation. Ubuntu runtime prerequisite remains open.
- [ ] Sections 15, 21. Physical devices, signing, packaging, distribution and production showcases (NativeCmpKit, Parlor, POS, KiraBot, PassVault and Veyra). Production activity stays deferred where the user deferred it. Actual credentials, hardware or source are separate prerequisites.
- [ ] Sections 23–28. Benchmark matched Linux and macOS ARM64 workloads, preparation, cold/warm runs, capacity, cache, reliability, recovery, setup costs and availability. Five matched UIKit compile/link samples per host and macOS runtime observations exist.
- [ ] Sections 33–39. Finish compatibility matrix, technical gates, migration, review, upstream findings and final reproducible evidence. Self-review is required when no independent review is performed.
- [ ] Current follow-up. Verify recurring agent execution and active-run exclusion. Patch ui-test-actions and qualify with the Linux guest. Diagnose guest termination using launch wrapper, launchd, cgroup and timed framebuffer evidence.

## Next execution

1. Add an opt-in x86Sim backend to the pinned ui-test-actions checkout. Keep the Dar­win routes and normal host validation. Exercise the real HTTP session and capability dispatch on hosted Ubuntu, then use the same session against a real guest.
2. Check the x86Sim boot wrapper for a fixed lifetime or watchdog around the guest. Record the actual wrapper command and exit, service state and frame timings. Test the strongest source-backed variant using the signed private handoff.
3. Update this file, the CSV and evidence after each result. Check for active qualification runs before dispatching the same experiment. Save the next concrete action so later automation can resume without repeats.
