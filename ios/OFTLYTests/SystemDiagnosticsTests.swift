import XCTest
@testable import OFTLY

final class SystemDiagnosticsTests: XCTestCase {
    private func tempDir() -> URL { FileManager.default.temporaryDirectory.appendingPathComponent("diag-\(UUID().uuidString)") }
    private func item(_ daysAgo: Int, kind: String = "crash") -> DiagnosticSummary {
        .init(date: Date().addingTimeInterval(Double(-daysAgo) * 86_400), kind: kind, detail: "signal=11", appVersion: "1.0")
    }

    func testCrashDetailUsesOnlyFixedFacts() {
        XCTAssertEqual(DiagnosticFormat.crash(exceptionType: 1, signal: 11, reason: "Namespace SIGNAL"), "exception=1 signal=11 reason=Namespace SIGNAL")
        XCTAssertEqual(DiagnosticFormat.crash(exceptionType: nil, signal: nil, reason: nil), "no details")
    }
    func testFreeTextIsScrubbedAndShortened() {
        let s = DiagnosticFormat.scrub("/private/var/mobile/Containers/maya@example.com/x?token=abc")
        XCTAssertFalse(s.contains("@")); XCTAssertFalse(s.contains("/")); XCTAssertFalse(s.contains("?")); XCTAssertLessThanOrEqual(s.count, 80)
        XCTAssertEqual(DiagnosticFormat.scrub(String(repeating: "a", count: 500)).count, 80)
    }
    func testOnlyTheNewestTwentyAreKept() {
        let kept = DiagnosticFormat.trim((0..<35).map { item($0) })
        XCTAssertEqual(kept.count, 20)
        XCTAssertTrue(zip(kept, kept.dropFirst()).allSatisfy { $0.date >= $1.date })
    }
    func testStorePersistsMergesAndClears() {
        let d = tempDir(); defer { try? FileManager.default.removeItem(at: d) }
        let store = SystemDiagnostics(directory: d)
        XCTAssertTrue(store.all.isEmpty); XCTAssertTrue(store.report.contains("No crash"))
        store.append([item(1), item(2, kind: "hang")])
        XCTAssertEqual(SystemDiagnostics(directory: d).all.count, 2)          // survives a new instance, i.e. a relaunch
        store.append([item(0, kind: "cpu")]); XCTAssertEqual(store.all.count, 3)
        XCTAssertTrue(store.report.contains("hang"))
        store.clear(); XCTAssertTrue(store.all.isEmpty)
    }
    func testReportLineHasNoAccountOrWardrobeFields() {
        let line = item(0).line
        XCTAssertTrue(line.contains("crash") && line.contains("v1.0")); XCTAssertFalse(line.contains("@"))
    }
}
