import SwiftUI
#if canImport(QualificationNative)
import QualificationNative
#endif

@main
struct QualificationApp: App {
    @State private var count = 0
    @State private var samplePassword = ProcessInfo.processInfo.environment["QUALIFICATION_SECURE_SAMPLE"] ?? ""

    var body: some Scene {
        WindowGroup {
            #if QUALIFICATION_METAL
            MetalQualificationView()
            #elseif QUALIFICATION_CGTEXT
            GraphicsTextQualificationView()
            #elseif QUALIFICATION_HARDWARE
            HardwareQualificationView()
            #elseif QUALIFICATION_FRAMEWORKS
            FrameworksQualificationView()
            #elseif QUALIFICATION_NETWORK
            NetworkQualificationView()
            #else
            VStack {
                Text("SwiftUI reference")
                    .accessibilityIdentifier("reference-title")
                Text("Count: \(count)")
                    .accessibilityIdentifier("reference-count")
                Button("Increment") { count += 1 }
                    .accessibilityIdentifier("reference-increment")
                SecureField("Synthetic password", text: $samplePassword)
                    .accessibilityIdentifier("reference-password")
                if ProcessInfo.processInfo.environment["QUALIFICATION_SECURE_FOCUS_COMPARISON"] == "1" {
                    SecureComparisonFields(
                        focusControl: ProcessInfo.processInfo.environment["QUALIFICATION_SECURE_PLAIN_CONTROL"] == "1"
                    )
                }
            }
            .padding()
            .task {
                let documents = URL.documentsDirectory
                let marker = documents.appendingPathComponent("qualification.txt")
                do {
                    let nonce = ProcessInfo.processInfo.environment["QUALIFICATION_NONCE"]
                    let payload = nonce.map { "swiftui-view-task-executed:\($0)" }
                        ?? "swiftui-view-task-executed"
                    try (payload + "\n").write(to: marker, atomically: true, encoding: .utf8)
                    #if canImport(QualificationNative)
                    let nativeValue = qualificationNativeValue()
                    try "\(nativeValue)\n".write(
                        to: documents.appendingPathComponent("qualification-native-value.txt"),
                        atomically: true,
                        encoding: .utf8
                    )
                    #endif
                    if !samplePassword.isEmpty {
                        let seeded = documents.appendingPathComponent("qualification-secure-seeded.txt")
                        try "\(samplePassword.utf8.count)\n".write(to: seeded, atomically: true, encoding: .utf8)
                    }
                    #if QUALIFICATION_STORAGE
                    if let phase = ProcessInfo.processInfo.environment["QUALIFICATION_STORAGE_PHASE"] {
                        try await StorageQualification.record(in: documents, phase: phase)
                    }
                    #endif
                } catch {
                    print("Unable to write qualification marker: \(error)")
                }
            }
            #endif
        }
    }
}

private struct SecureComparisonFields: View {
    let focusControl: Bool

    @State private var plainInput = "fixture-visible-text"
    @FocusState private var plainHasFocus: Bool

    var body: some View {
        Group {
            TextField("Synthetic plain text", text: $plainInput)
                .focused($plainHasFocus)
                .accessibilityIdentifier("reference-plain")
            if focusControl {
                Button("Focus plain field") { plainHasFocus = true }
                    .accessibilityIdentifier("reference-focus-plain")
            }
        }
    }
}
