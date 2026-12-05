import ComposeProbe
import SwiftUI
import UIKit

private struct ComposeReferenceView: UIViewControllerRepresentable {
    func makeUIViewController(context: Context) -> UIViewController {
        let onComposed = {
            guard let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first else {
                print("Unable to locate the Compose qualification documents directory")
                return
            }
            let marker = documents.appendingPathComponent("qualification.txt")
            do {
                #if QUALIFICATION_CINTEROP_RUNTIME
                let seed = QualificationInteropKt.qualificationCSeed()
                let interopMarker = documents.appendingPathComponent("qualification-cinterop.txt")
                try "\(seed)\n".write(to: interopMarker, atomically: true, encoding: .utf8)
                #endif
                #if QUALIFICATION_OBJC_INTEROP_RUNTIME
                let advanced = QualificationObjcInteropKt.qualificationObjcAdvance(input: 39)
                let interopMarker = documents.appendingPathComponent("qualification-objcinterop.txt")
                try "\(advanced)\n".write(to: interopMarker, atomically: true, encoding: .utf8)
                #endif
                #if QUALIFICATION_XXHASH_RUNTIME
                let hashes = ["", "abc"].map { QualificationThirdPartyInteropKt.qualificationXxh64(sample: $0) }
                let interopMarker = documents.appendingPathComponent("qualification-xxhash.txt")
                try (hashes.joined(separator: "\n") + "\n").write(to: interopMarker, atomically: true, encoding: .utf8)
                #endif
                try "compose-effect-executed\n".write(to: marker, atomically: true, encoding: .utf8)
            } catch {
                print("Unable to write Compose qualification marker: \(error)")
            }
        }
        if ProcessInfo.processInfo.environment["QUALIFICATION_COMPOSE_KEYBOARD"] == "1" {
            return ComposeReferenceKt.makeKeyboardController { onComposed() }
        }
        #if QUALIFICATION_GRAPHICS_RUNTIME
        if ProcessInfo.processInfo.environment["QUALIFICATION_GRAPHICS_MODE"] == "compose" {
            return ComposeGraphicsProbeKt.makeGraphicsController(onFrames: { csv in
                try? csv.write(to: URL.documentsDirectory.appendingPathComponent("graphics-compose-clock.csv"),
                               atomically: true, encoding: .utf8)
            }, onAnimations: { csv in
                try? csv.write(to: URL.documentsDirectory.appendingPathComponent("graphics-compose-animations.csv"),
                               atomically: true, encoding: .utf8)
            })
        }
        #endif
        #if QUALIFICATION_COMPOSE_SHEET_RUNTIME
        if ProcessInfo.processInfo.environment["QUALIFICATION_COMPOSE_SHEET"] == "1" {
            return ComposeSheetProbeKt.makeComposeSheetController { onComposed() }
        }
        #endif
        if ProcessInfo.processInfo.environment["QUALIFICATION_COMPOSE_UIKIT_INTEROP"] == "1" {
            return ComposeReferenceKt.makeUIKitInteropController(onComposed: onComposed, configureControl: { control, events in
                control.accessibilityIdentifier = "embedded-uikit-switch"
                control.accessibilityLabel = "Embedded UIKit switch"
                control.addAction(UIAction { [weak control] _ in
                    guard let control else { return }
                    events.onValueChanged(enabled: control.isOn)
                }, for: .valueChanged)
            })
        }
        if ProcessInfo.processInfo.environment["QUALIFICATION_COMPOSE_APPEARANCE"] == "1" {
            return ComposeReferenceKt.makeAppearanceController(onComposed: onComposed, onStateChanged: { state in
                guard let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask).first else {
                    print("Unable to locate the Compose appearance documents directory")
                    return
                }
                do {
                    try state.write(to: documents.appendingPathComponent("compose-appearance.json"),
                                    atomically: true, encoding: .utf8)
                } catch {
                    print("Unable to save Compose appearance state: \(error)")
                }
            })
        }
        if ProcessInfo.processInfo.environment["QUALIFICATION_COMPOSE_INTERACTION"] == "1" {
            return ComposeReferenceKt.makeInteractiveController { onComposed() }
        }
        return ComposeReferenceKt.makeReferenceController { onComposed() }
    }

    func updateUIViewController(_ uiViewController: UIViewController, context: Context) {}
}

@main
struct ComposeReferenceApp: App {
    var body: some Scene {
        WindowGroup {
            #if QUALIFICATION_GRAPHICS_RUNTIME
            if let mode = ProcessInfo.processInfo.environment["QUALIFICATION_GRAPHICS_MODE"] {
                GraphicsDashboard(mode: mode) { ComposeReferenceView() }
            } else {
                referenceView
            }
            #else
            referenceView
            #endif
        }
    }

    @ViewBuilder private var referenceView: some View {
        if ProcessInfo.processInfo.environment["QUALIFICATION_COMPOSE_APPEARANCE"] == "1" {
            ComposeReferenceView().ignoresSafeArea()
        } else {
            ComposeReferenceView()
        }
    }
}
