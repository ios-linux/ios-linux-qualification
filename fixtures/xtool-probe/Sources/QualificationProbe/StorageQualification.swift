#if QUALIFICATION_STORAGE
import CryptoKit
import Foundation
import Security
import SQLite3

@MainActor
enum StorageQualification {
    private static let payload = Data("abc".utf8)
    private static var recorded = false

    static func record(in documents: URL, phase: String) throws {
        guard !recorded else { return }
        recorded = true
        let defaults = UserDefaults.standard
        let priorLaunches = defaults.integer(forKey: "qualification-storage-launches")
        defaults.set(priorLaunches + 1, forKey: "qualification-storage-launches")

        let file = documents.appendingPathComponent("qualification-payload.txt")
        let priorFileMatches = (try? Data(contentsOf: file)) == payload
        let fileStatus = Result {
            try payload.write(to: file, options: .atomic)
            return try Data(contentsOf: file) == payload
        }

        var summary: [String: Any] = [
            "phase": phase,
            "defaults_before": priorLaunches,
            "defaults_after": defaults.integer(forKey: "qualification-storage-launches"),
            "file_before_matches": priorFileMatches,
            "sha256": SHA256.hash(data: payload).map { String(format: "%02x", $0) }.joined()
        ]
        switch fileStatus {
        case .success(let matched):
            summary["file_round_trip"] = matched
        case .failure(let error):
            summary["file_round_trip"] = false
            summary["file_error_code"] = (error as NSError).code
        }
        summary["sqlite"] = sqliteCounts(at: documents.appendingPathComponent("qualification.sqlite"))
        summary["keychain"] = keychainStatuses(insert: phase == "first")
        let output = try JSONSerialization.data(withJSONObject: summary, options: [.prettyPrinted, .sortedKeys])
        try output.write(to: documents.appendingPathComponent("qualification-storage.json"), options: .atomic)
    }

    private static func sqliteCounts(at file: URL) -> [String: Int32] {
        var database: OpaquePointer?
        let open = sqlite3_open_v2(file.path, &database, SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE, nil)
        defer { sqlite3_close(database) }
        guard open == SQLITE_OK else { return ["open": open] }
        let schema = sqlite3_exec(database, "CREATE TABLE IF NOT EXISTS launches (value TEXT NOT NULL)", nil, nil, nil)
        guard schema == SQLITE_OK else { return ["open": open, "schema": schema] }
        let previous = matchingRows(in: database)
        let insert = sqlite3_exec(database, "INSERT INTO launches VALUES ('abc')", nil, nil, nil)
        return ["open": open, "schema": schema, "insert": insert,
                "rows_before": previous, "rows_after": matchingRows(in: database)]
    }

    private static func matchingRows(in database: OpaquePointer?) -> Int32 {
        var result: OpaquePointer?
        guard sqlite3_prepare_v2(database, "SELECT COUNT(*) FROM launches WHERE value = 'abc'", -1, &result, nil) == SQLITE_OK else {
            return -1
        }
        defer { sqlite3_finalize(result) }
        return sqlite3_step(result) == SQLITE_ROW ? sqlite3_column_int(result, 0) : -1
    }

    private static func keychainStatuses(insert: Bool) -> [String: Any] {
        var identity: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: "org.ioslinuxqualification.storage",
            kSecAttrAccount as String: "qualification"
        ]
        if let group = ProcessInfo.processInfo.environment["QUALIFICATION_KEYCHAIN_GROUP"] {
            identity[kSecAttrAccessGroup as String] = group
        }
        let query = identity.merging([kSecReturnData as String: true]) { _, second in second }
        var existing: CFTypeRef?
        let before = SecItemCopyMatching(query as CFDictionary, &existing)
        var summary: [String: Any] = ["read_before": before, "matched_before": (existing as? Data) == payload]
        if let group = identity[kSecAttrAccessGroup as String] {
            summary["access_group"] = group
        }
        if insert {
            var attributes = identity
            attributes[kSecValueData as String] = payload
            attributes[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlocked
            summary["insert"] = SecItemAdd(attributes as CFDictionary, nil)
        }
        var readback: CFTypeRef?
        summary["read_after"] = SecItemCopyMatching(query as CFDictionary, &readback)
        summary["matched_after"] = (readback as? Data) == payload
        return summary
    }
}
#endif
