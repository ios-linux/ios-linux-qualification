# Qualification status

Wave 0 and the first Wave 1 probes are in progress.

| Configuration | Current scope | Qualification |
| --- | --- | --- |
| Standard Ubuntu x86-64 and ARM64 | Runner inventory and SDK-free Objective-C object generation | Workflow implemented. Results pending. |
| Standard macOS ARM64 | Runner inventory and synthetic SwiftUI build, boot, install and launch | Workflow implemented. Results pending. |
| xtool, x86Sim and xcross on Linux | Pinned source review | Preliminary findings in the research report. |
| Linux workflows using proprietary Apple SDKs and Simulator Runtimes | Builds, rendering, native frameworks and iOS execution | Blocked by the Apple component preflight. |
| Production and device deployments | Private source, signing and hardware | Blocked pending a separately authorized private environment and resources. |

No comparative performance measurements are available. The [compatibility and evidence status](REQUIREMENTS_TRACEABILITY.csv) records blocked capabilities separately from completed implementation and experimental results.
