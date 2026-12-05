import QuartzCore
import SwiftUI
import UIKit

@MainActor
final class GraphicsMeter: NSObject, ObservableObject {
    private var link: CADisplayLink?
    private var start = 0.0
    private var rows: [String] = []

    func begin() {
        guard link == nil else { return }
        start = CACurrentMediaTime()
        rows = ["callback_uptime_s,display_timestamp_s,target_timestamp_s"]
        let displayLink = CADisplayLink(target: self, selector: #selector(tick(_:)))
        displayLink.preferredFramesPerSecond = 60
        displayLink.add(to: .main, forMode: .common)
        link = displayLink
    }

    @objc private func tick(_ frame: CADisplayLink) {
        let now = CACurrentMediaTime()
        rows.append("\(now),\(frame.timestamp),\(frame.targetTimestamp)")
        if now - start >= 150 {
            link?.invalidate()
            link = nil
            let output = URL.documentsDirectory.appendingPathComponent("graphics-display-link.csv")
            do {
                try (rows.joined(separator: "\n") + "\n").write(to: output, atomically: true, encoding: .utf8)
            } catch {
                print("Graphics display-link export failed: \(error)")
            }
        }
    }
}

struct GraphicsDashboard<Content: View>: View {
    let mode: String
    @ViewBuilder var compose: () -> Content
    @StateObject private var meter = GraphicsMeter()
    @State private var tapped = false
    @State private var landscape = false
    private let inputTrial = ProcessInfo.processInfo.environment["QUALIFICATION_GRAPHICS_INPUT"] == "1"

    var body: some View {
        Group {
            if mode == "compose" { compose() }
            else if mode == "uikit" { UIKitGraphicsView() }
            else { SwiftUIGraphicsView() }
        }
        .safeAreaInset(edge: .top) {
            if inputTrial {
                HStack {
                    Button("Rotate") {
                        landscape.toggle()
                        if let scene = UIApplication.shared.connectedScenes
                            .compactMap({ $0 as? UIWindowScene }).first(where: { $0.activationState == .foregroundActive }) {
                            scene.requestGeometryUpdate(.iOS(interfaceOrientations: landscape ? .landscapeRight : .portrait))
                        }
                    }
                    .accessibilityIdentifier("qualification-graphics-rotate")
                    Spacer()
                    Button {
                        tapped.toggle()
                        let witness = URL.documentsDirectory.appendingPathComponent("graphics-tap.txt")
                        try? (tapped ? "green\n" : "red\n").write(to: witness, atomically: true, encoding: .utf8)
                    } label: {
                        Rectangle().fill(tapped ? Color(red: 0, green: 0.9, blue: 0.35) : Color(red: 0.93, green: 0, blue: 0.2))
                            .frame(width: 68, height: 34)
                    }
                    .accessibilityLabel("Graphics tap witness")
                    .accessibilityIdentifier("qualification-graphics-tap")
                }
                .padding(.horizontal, 25)
                .background(.regularMaterial)
            }
        }
        .onAppear { meter.begin() }
    }
}

private struct SwiftUIGraphicsView: View {
    @State private var cycle = 0
    @State private var detail = false
    @State private var showSheet = false
    @State private var showDialog = false
    @State private var draft = ""
    @State private var pulse = false
    @FocusState private var focused: Bool

    var body: some View {
        ScrollViewReader { proxy in
            VStack {
                Text(detail ? "SwiftUI · Detail \(cycle)" : "SwiftUI · Feed \(cycle)")
                    .font(.title2.bold())
                    .contentTransition(.numericText())
                TextField("Edit sample", text: $draft).textFieldStyle(.roundedBorder).focused($focused)
                HStack {
                    Button("Navigate") { withAnimation(.spring) { detail.toggle() } }
                    Button("Sheet") { showSheet = true }
                    Button("Dialog") { showDialog = true }
                }
                Canvas { context, size in
                    for index in 0..<28 {
                        let x = Double(index) * size.width / 28
                        let bar = CGRect(x: x, y: 0, width: size.width / 32, height: Double((index + cycle) % 9 + 2) * 4)
                        context.fill(Path(bar), with: .color(index.isMultiple(of: 2) ? .mint : .indigo))
                    }
                }.frame(height: 48).offset(x: pulse ? 9 : -9)
                ScrollView(.horizontal) {
                    LazyHStack { ForEach(0..<24) { index in Text("Topic \(index)").padding(8).background(.thinMaterial) } }
                }.frame(height: 48)
                ScrollView {
                    LazyVStack(alignment: .leading) {
                        ForEach(0..<160) { index in
                            Text("Article \(index) · \(detail ? "Details" : "Overview")")
                                .frame(maxWidth: .infinity, alignment: .leading)
                                .padding(13).background(index.isMultiple(of: 2) ? Color.indigo.opacity(0.12) : .clear)
                                .id(index)
                        }
                    }
                }
            }
            .padding()
            .preferredColorScheme(cycle.isMultiple(of: 2) ? .light : .dark)
            .sheet(isPresented: $showSheet) { Text("SwiftUI filters").font(.largeTitle).presentationDetents([.medium]) }
            .alert("SwiftUI notification", isPresented: $showDialog) { Button("Continue") {} }
            .task {
                if ProcessInfo.processInfo.environment["QUALIFICATION_GRAPHICS_INPUT"] == "1" {
                    try? await Task.sleep(for: .seconds(28))
                }
                withAnimation(.easeInOut(duration: 0.8).repeatForever(autoreverses: true)) { pulse = true }
                for index in 0..<15 {
                    cycle = index
                    withAnimation(.linear(duration: 1.15)) { proxy.scrollTo(index.isMultiple(of: 2) ? 100 : 0, anchor: .top) }
                    try? await Task.sleep(for: .seconds(2))
                    withAnimation(.spring) { detail.toggle() }
                    showSheet = true
                    try? await Task.sleep(for: .seconds(2))
                    showSheet = false
                    try? await Task.sleep(for: .seconds(1))
                    focused = true
                    for character in "Sample note" {
                        draft.append(character)
                        try? await Task.sleep(for: .milliseconds(80))
                    }
                    focused = false
                    draft = ""
                    if index.isMultiple(of: 3) {
                        showDialog = true
                        try? await Task.sleep(for: .seconds(1))
                        showDialog = false
                    }
                    try? await Task.sleep(for: .seconds(3))
                }
            }
        }
    }
}

private struct UIKitGraphicsView: UIViewControllerRepresentable {
    func makeUIViewController(context: Context) -> UIKitGraphicsController { UIKitGraphicsController() }
    func updateUIViewController(_ controller: UIKitGraphicsController, context: Context) {}
}

private final class UIKitGraphicsController: UIViewController, UITableViewDataSource {
    private let table = UITableView()
    private let field = UITextField()
    private let titleLabel = UILabel()
    private let card = UIView()
    private var workload: Task<Void, Never>?

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemBackground
        titleLabel.font = .preferredFont(forTextStyle: .title2)
        field.placeholder = "Edit sample"
        field.borderStyle = .roundedRect
        card.backgroundColor = .systemIndigo
        card.layer.cornerRadius = 9
        card.heightAnchor.constraint(equalToConstant: 46).isActive = true
        table.dataSource = self
        let stack = UIStackView(arrangedSubviews: [titleLabel, field, card, table])
        stack.axis = .vertical
        stack.spacing = 10
        view.addSubview(stack)
        stack.translatesAutoresizingMaskIntoConstraints = false
        let safe = view.safeAreaLayoutGuide
        NSLayoutConstraint.activate([
            stack.topAnchor.constraint(equalTo: safe.topAnchor, constant: 12),
            stack.bottomAnchor.constraint(equalTo: safe.bottomAnchor),
            stack.leadingAnchor.constraint(equalTo: safe.leadingAnchor, constant: 16),
            stack.trailingAnchor.constraint(equalTo: safe.trailingAnchor, constant: -16),
        ])
    }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        guard workload == nil else { return }
        let breathe = CABasicAnimation(keyPath: "opacity")
        breathe.fromValue = 0.55
        breathe.toValue = 1
        breathe.duration = 0.8
        breathe.autoreverses = true
        breathe.repeatCount = .infinity
        card.layer.add(breathe, forKey: "qualified-continuous-motion")
        workload = Task {
            if ProcessInfo.processInfo.environment["QUALIFICATION_GRAPHICS_INPUT"] == "1" {
                try? await Task.sleep(for: .seconds(28))
            }
            for index in 0..<15 {
                titleLabel.text = "UIKit · Feed \(index)"
                overrideUserInterfaceStyle = index.isMultiple(of: 2) ? .light : .dark
                UIView.animate(withDuration: 1.15) {
                    self.table.contentOffset.y = index.isMultiple(of: 2) ? 3400 : 0
                }
                UIView.animate(withDuration: 0.8, delay: 0, usingSpringWithDamping: 0.5, initialSpringVelocity: 1) {
                    self.card.transform = CGAffineTransform(translationX: index.isMultiple(of: 2) ? 14 : -14, y: 0)
                }
                try? await Task.sleep(for: .seconds(2))
                let panel = UIViewController()
                panel.view.backgroundColor = .systemMint
                let label = UILabel(frame: CGRect(x: 28, y: 65, width: 250, height: 40))
                label.text = "UIKit · Filters"
                panel.view.addSubview(label)
                panel.sheetPresentationController?.detents = [.medium()]
                present(panel, animated: true)
                try? await Task.sleep(for: .seconds(2))
                panel.dismiss(animated: true)
                try? await Task.sleep(for: .seconds(1))
                field.becomeFirstResponder()
                for character in "Sample note" {
                    field.insertText(String(character))
                    try? await Task.sleep(for: .milliseconds(80))
                }
                field.resignFirstResponder()
                field.text = ""
                if index.isMultiple(of: 3) {
                    let alert = UIAlertController(title: "UIKit notice", message: "Continue browsing", preferredStyle: .alert)
                    alert.addAction(UIAlertAction(title: "Continue", style: .default))
                    present(alert, animated: true)
                    try? await Task.sleep(for: .seconds(1))
                    alert.dismiss(animated: true)
                }
                try? await Task.sleep(for: .seconds(3))
            }
        }
    }

    func tableView(_ tableView: UITableView, numberOfRowsInSection section: Int) -> Int { 160 }

    func tableView(_ tableView: UITableView, cellForRowAt indexPath: IndexPath) -> UITableViewCell {
        let cell = tableView.dequeueReusableCell(withIdentifier: "article") ??
            UITableViewCell(style: .subtitle, reuseIdentifier: "article")
        var content = cell.defaultContentConfiguration()
        content.text = "Article \(indexPath.row)"
        content.secondaryText = "UIKit · Overview"
        cell.contentConfiguration = content
        return cell
    }
}
