import SwiftUI

@main
struct QualificationApp: App {
    @State private var count = 0
    @State private var samplePassword = ""

    var body: some Scene {
        WindowGroup {
            VStack {
                Text("SwiftUI reference")
                    .accessibilityIdentifier("reference-title")
                Text("Count: \(count)")
                    .accessibilityIdentifier("reference-count")
                Button("Increment") { count += 1 }
                    .accessibilityIdentifier("reference-increment")
                SecureField("Synthetic password", text: $samplePassword)
                    .accessibilityIdentifier("reference-password")
            }
            .padding()
            .task {
                let documents = URL.documentsDirectory
                let marker = documents.appendingPathComponent("qualification.txt")
                do {
                    try "swiftui-view-task-executed\n".write(to: marker, atomically: true, encoding: .utf8)
                } catch {
                    print("Unable to write qualification marker: \(error)")
                }
            }
        }
    }
}
