import UIKit

final class ShareViewController: UIViewController {
    private let result = UILabel()

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemBackground
        result.text = "Extension awaiting text"
        result.accessibilityIdentifier = "share-extension-result"
        result.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(result)
        NSLayoutConstraint.activate([
            result.centerXAnchor.constraint(equalTo: view.centerXAnchor),
            result.centerYAnchor.constraint(equalTo: view.centerYAnchor),
        ])
        let providers = (extensionContext?.inputItems as? [NSExtensionItem] ?? [])
            .flatMap { $0.attachments ?? [] }
        guard let textProvider = providers.first(where: { $0.canLoadObject(ofClass: NSString.self) }) else {
            result.text = "Extension did not receive text"
            return
        }
        _ = textProvider.loadObject(ofClass: NSString.self) { [weak self] item, _ in
            let matches = (item as? String) == "Qualification share sample"
            DispatchQueue.main.async {
                self?.result.text = matches ? "Extension received synthetic text" : "Extension text mismatched"
            }
        }
    }
}
