import ComposeProbe
import SwiftUI
import UIKit

private struct ComposeReferenceView: UIViewControllerRepresentable {
    func makeUIViewController(context: Context) -> UIViewController {
        ComposeReferenceKt.makeReferenceController {
            let marker = URL.documentsDirectory.appendingPathComponent("qualification.txt")
            do {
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
