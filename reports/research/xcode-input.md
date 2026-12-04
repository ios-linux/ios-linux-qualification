# Stable toolchains and Xcode archive input

The first target is Xcode 27.2 (27B52), which includes the iOS 27.2 SDK and Swift 6.4. The iOS Simulator runtime is acquired separately. Apple's catalogue lists stable iOS 27.2 runtime build 24B8117, the default selected by x86Sim, at 8,321,588,736 bytes. [Apple Xcode requirements](https://developer.apple.com/xcode/system-requirements/) · [Apple simulator catalogue](https://devimages-cdn.apple.com/downloads/xcode/simulators/index2.dvtdownloadableindex)

| Tool | Selected stable release | Xcode input |
| --- | --- | --- |
| xtool | 1.24.0 | Its pinned installation guide names Xcode 27.1. Test 27.2 first and use 27.1 only if the 27.2 attempt identifies a version-specific failure. xtool 2.0.0-beta.2 is a prerelease. |
| x86Sim | v0.10.2 | The runtime download is separate. On standard Ubuntu the upstream setup check also requires SimulatorHID and CoreSimulatorBridge from the XIP for startup. |
| xcross | v2.1.3 | The documented installer takes a complete Xcode.xip and assembles its SDK against the Swift toolchain selected on the runner. |

[xtool installation guide](https://github.com/xtool-org/xtool/blob/1.24.0/Documentation/xtool.docc/Installation-Linux.md) · [x86Sim release](https://github.com/x86sim/x86sim/releases/tag/v0.10.2) · [xcross prerequisites](https://github.com/arxdeus/xcross/tree/v2.1.3#requirements)

## Acquire Xcode 27.2

1. Sign in to Apple Developer Downloads and select Xcode 27.2 (27B52). Obtain the complete signed XIP file named `Xcode_27.2.xip`. The uncredentialed Apple CDN request redirects to Apple's unauthorized page, so the exact archive length must be checked on the authenticated download page or by measuring the downloaded file. [Apple Developer Downloads](https://developer.apple.com/download/all/?q=Xcode%2027.2) · [Apple CDN archive](https://download.developer.apple.com/Developer_Tools/Xcode_27.2/Xcode_27.2.xip)
2. x86Sim documents `x86sim account download-xcode 27.2` as an alternative client for the same Apple download. It requires an Apple Account session created by signing in with two-factor authentication. The normal xtool and xcross SDK install commands expect the archive as input. The public runner has no authenticated Apple session configured. [x86Sim account and download commands](https://github.com/x86sim/x86sim/blob/e34c5084cc80b30a096ff6eee49d753b0868eb34/tools/launcher/core/src/bin/x86sim_parts/help.txt)
3. If an approved private storage location is already available, put the original XIP there and create a read-only, time-limited HTTPS URL valid through the CI download. In the qualification repository, open **Settings → Secrets and variables → Actions → New repository secret** and set `XCODE_XIP_URL` to that URL. Use a URL the hosted runner can fetch directly. The Apple sign-in page and its login-gated CDN URL alone do not provide that access. [Repository Actions secrets](https://github.com/ios-linux/ios-linux-qualification/settings/secrets/actions) · [GitHub secret instructions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)
4. The **Ubuntu xtool and xcross Apple SDK builds** workflow reads the secret only in the archive download step. It records the downloaded checksum. Its artifact upload is limited to experiment evidence. [Workflow](../../.github/workflows/linux-apple-sdk-builds.yml)

The x86Sim workflow can use the same secret to run the documented SDK preparation before device boot. Its download-only run succeeded in obtaining the runtime itself. [Runtime setup evidence](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47257106601)
