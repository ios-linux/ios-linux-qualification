import SwiftUI
import UIKit

@main
struct ShareQualificationApp: App {
    @State private var showShareSheet = false

    var body: some Scene {
        WindowGroup {
            VStack {
                Text("Share fixture ready")
                Button("Share synthetic sample") { showShareSheet = true }
            }
            .sheet(isPresented: $showShareSheet) {
                ShareSheet()
            }
        }
    }
}

private struct ShareSheet: UIViewControllerRepresentable {
    func makeUIViewController(context: Context) -> UIActivityViewController {
        UIActivityViewController(activityItems: ["Qualification share sample"], applicationActivities: nil)
    }

    func updateUIViewController(_ controller: UIActivityViewController, context: Context) {}
}
