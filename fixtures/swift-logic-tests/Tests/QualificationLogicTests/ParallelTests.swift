import Foundation
import QualificationLogic
import XCTest

private func exerciseCounter(worker: String) {
    let pid = ProcessInfo.processInfo.processIdentifier
    func mark(_ phase: String) {
        let stamp = Date().timeIntervalSince1970
        FileHandle.standardError.write(Data("QUALIFICATION_WORKER \(worker) \(phase) \(pid) \(stamp)\n".utf8))
    }

    mark("start")
    defer { mark("end") }
    Thread.sleep(forTimeInterval: 3)
    var counter = Counter(startingAt: 41)
    counter.increment()
    XCTAssertEqual(counter.value, 42)
    #if os(iOS) && targetEnvironment(simulator)
    XCTAssertEqual(ProcessInfo.processInfo.operatingSystemVersion.majorVersion, 27)
    #else
    XCTFail("Expected iOS simulator execution")
    #endif
}

final class ParallelCounterA: XCTestCase {
    func testFirstWorker() { exerciseCounter(worker: "a") }
}

final class ParallelCounterB: XCTestCase {
    func testSecondWorker() { exerciseCounter(worker: "b") }
}
