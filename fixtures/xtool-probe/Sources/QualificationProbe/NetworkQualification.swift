#if QUALIFICATION_NETWORK
import Foundation
import Security
import SwiftUI

struct NetworkQualificationView: View {
    @State private var status = "HTTPS request pending"

    var body: some View {
        Text(status)
            .accessibilityIdentifier("https-status")
            .task {
                let result = await NetworkQualification.exercise()
                status = result["verified"] as? Bool == true ? "HTTPS response verified" : "HTTPS verification failed"
                do {
                    let data = try JSONSerialization.data(withJSONObject: result, options: [.prettyPrinted, .sortedKeys])
                    try data.write(to: URL.documentsDirectory.appendingPathComponent("qualification-https.json"),
                                   options: .atomic)
                } catch {
                    print("Unable to write HTTPS result: \(error)")
                }
            }
    }
}

@MainActor
private enum NetworkQualification {
    static func exercise() async -> [String: Any] {
        let environment = ProcessInfo.processInfo.environment
        guard let port = environment["QUALIFICATION_HTTPS_PORT"],
              let url = URL(string: "https://localhost:\(port)/synthetic"),
              let encodedAnchor = environment["QUALIFICATION_HTTPS_ANCHOR"],
              let anchor = Data(base64Encoded: encodedAnchor) else {
            return ["verified": false, "stage": "configuration"]
        }
        let settings = URLSessionConfiguration.ephemeral
        settings.timeoutIntervalForRequest = 15
        settings.timeoutIntervalForResource = 20
        let defaultSession = URLSession(configuration: settings)
        defer { defaultSession.invalidateAndCancel() }
        let rejectionCode: Int
        do {
            _ = try await defaultSession.data(from: url)
            return ["verified": false, "stage": "default-trust-accepted"]
        } catch {
            let failure = error as NSError
            guard failure.domain == NSURLErrorDomain,
                  [NSURLErrorServerCertificateUntrusted, NSURLErrorServerCertificateHasUnknownRoot]
                    .contains(failure.code) else {
                return ["verified": false, "stage": "default-trust",
                        "domain": failure.domain, "code": failure.code]
            }
            rejectionCode = failure.code
        }
        let trustedSession = URLSession(configuration: settings, delegate: FixtureTrust(anchor: anchor),
                                        delegateQueue: nil)
        defer { trustedSession.invalidateAndCancel() }
        do {
            let (data, response) = try await trustedSession.data(from: url)
            let status = (response as? HTTPURLResponse)?.statusCode ?? 0
            let responseMatches = data == Data("synthetic-qualification-response\n".utf8)
            return ["verified": status == 200 && responseMatches, "http_status": status,
                    "body_matches": responseMatches, "default_rejection_code": rejectionCode]
        } catch {
            let failure = error as NSError
            return ["verified": false, "stage": "fixture-trust", "domain": failure.domain,
                    "code": failure.code, "default_rejection_code": rejectionCode]
        }
    }
}

private final class FixtureTrust: NSObject, URLSessionDelegate {
    private let anchor: Data

    init(anchor: Data) {
        self.anchor = anchor
    }

    func urlSession(_ session: URLSession, didReceive challenge: URLAuthenticationChallenge,
                    completionHandler: @escaping @Sendable (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
        let protection = challenge.protectionSpace
        guard protection.authenticationMethod == NSURLAuthenticationMethodServerTrust,
              protection.host == "localhost",
              let trust = protection.serverTrust,
              let certificate = SecCertificateCreateWithData(nil, anchor as CFData),
              SecTrustSetAnchorCertificates(trust, [certificate] as CFArray) == errSecSuccess,
              SecTrustSetAnchorCertificatesOnly(trust, true) == errSecSuccess,
              SecTrustEvaluateWithError(trust, nil) else {
            completionHandler(.cancelAuthenticationChallenge, nil)
            return
        }
        completionHandler(.useCredential, URLCredential(trust: trust))
    }
}
#endif
