import SwiftUI

@main
struct QualificationApp: App {
    var body: some Scene {
        WindowGroup {
            Text("SwiftUI reference")
                .accessibilityIdentifier("reference-title")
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
