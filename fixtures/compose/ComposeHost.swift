import ComposeProbe
import SwiftUI
import UIKit

private struct ComposeReferenceView: UIViewControllerRepresentable {
    func makeUIViewController(context: Context) -> UIViewController {
        ComposeReferenceKt.makeReferenceController {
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
                try "compose-effect-executed\n".write(to: marker, atomically: true, encoding: .utf8)
            } catch {
                print("Unable to write Compose qualification marker: \(error)")
            }
        }
    }

    func updateUIViewController(_ uiViewController: UIViewController, context: Context) {}
}

@main
struct ComposeReferenceApp: App {
    var body: some Scene {
        WindowGroup {
            ComposeReferenceView()
        }
    }
}
