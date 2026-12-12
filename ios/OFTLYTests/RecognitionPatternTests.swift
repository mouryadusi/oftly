import XCTest
@testable import OFTLY

/// The server reports pattern only as "solid" or "patterned" (measured from pixels); the app must carry it to the review card and tolerate its absence.
final class RecognitionPatternTests: XCTestCase {
    private func draft(_ extra: String) throws -> ExtractDraft {
        let j = #"{"status":"staged","id":null,"name":"Navy shirt","category":"shirts","image_url":"/media/x.png","confidence":0.7,"uncertain":[],"reason":"","stage_token":"0123456789abcdef0123456789abcdef","primary_color":"navy","box":[0.1,0.1,0.9,0.5]\#(extra)}"#
        let dec = JSONDecoder(); dec.keyDecodingStrategy = .convertFromSnakeCase
        let it = try dec.decode(ExtractItem.self, from: Data(j.utf8))
        return try XCTUnwrap(ExtractDraft(it))
    }
    func testPatternIsCarriedWhenPresent() throws { XCTAssertEqual(try draft(#","pattern":"patterned""#).pattern, "patterned") }
    func testOlderServersWithoutPatternStillDecode() throws { XCTAssertEqual(try draft("").pattern, "") }
}
