# xcross simulator builds on hosted Ubuntu

The qualification workflows check out xcross v2.1.3 at `d618293e1ac349a82a0002ad67f31392f2980817`. They build it with Dart 3.14.2, use the privately prepared Xcode 27.2 inputs, and record the applied patch digests with their observations.

- Use `tool=xcross` and `xcross_product=simulator-framework-overlay` in [Public Ubuntu build with hosted Xcode SDK inputs](../../.github/workflows/linux-hosted-xcode-sdk.yml) to generate the original Compose framework for arm64 iOS Simulator. The three patches defer app signing, compile the simulator KLIB with the stock Gradle compiler, and populate the simulator target in the Kotlin/Native overlay. [Passing framework trial](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47312076723/artifacts/15829926497)
- Use `xcross_app=simulator` and `compose_app_jit=interaction` in the [x86Sim runtime workflow](../../.github/workflows/linux-x86sim-runtime.yml) to test the original SwiftUI host linked against that framework. This requires the combined SDK and simulator component handoff. The fourth patch opts into linker ad-hoc signing for this Linux Swift fixture. The workflow checks the executable's code-signature load command and simulator platform before installation, then checks screenshots and native accessibility during scrolling, dialog and animation.
  The corrected host lookup and direct simulator app passed on Ubuntu. [Build and guest artifacts](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47316608374/artifacts/15833362678)

- Use `xcross_app=true` and `compose_app_jit=resources` in the runtime workflow to compare bundled Compose resources. Both jobs create the original font from source on the runner. Ubuntu builds the iPhone app with xcross and runs its converted simulator app. macOS builds and runs the matching simulator fixture. The screenshot check requires both vector colors and the custom glyph's three visible bars.
- Use `tool=xcross` and `xcross_product=simulator-framework-local-cinterop` in the hosted SDK build workflow to generate the binding with the standalone cinterop driver after xcross setup. The build uses the generated KLIB when linking the simulator framework and checks for the Swift-facing `qualificationCSeed()` export.

The workflows publish the build logs, Mach-O metadata and synthetic observations.

Select `xcross_app=simulator-cinterop` and `compose_app_jit=true` in the Ubuntu runtime workflow to build the local arm64 simulator C binding, link the original SwiftUI host and verify its call into Kotlin and C inside x86Sim. The staged Xcode SDK resolves the Kotlin compiler's platform queries.

Select `xcross_app=simulator-objcinterop` and `compose_app_jit=true` on the runtime workflow to rebuild the original Objective-C class, generate a simulator KLIB containing its archive and call it through Swift and Kotlin. The verified sample returned 46 and passed the native Compose counter interaction. [Objective-C result](https://github.com/ios-linux/ios-linux-qualification/actions/runs/47334982968/artifacts/15842409100)
