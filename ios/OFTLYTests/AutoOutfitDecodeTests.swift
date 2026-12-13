import XCTest
@testable import OFTLY

final class AutoOutfitDecodeTests: XCTestCase {
    private func decode(_ json: String) throws -> BatchConfirmResult {
        let d = JSONDecoder(); d.keyDecodingStrategy = .convertFromSnakeCase
        return try d.decode(BatchConfirmResult.self, from: Data(json.utf8))
    }
    func testOutfitsAreDecodedWhenTheServerSendsThem() throws {
        let r = try decode(#"{"results":[],"saved":2,"already_saved":0,"duplicates":0,"failed":0,"outfits":[{"photo":0,"outfit_id":7,"name":"Smart-casual outfit, 13 Dec","wear_logged":true,"wear_date":"2026-12-13","source":"photo","note":"n"}]}"#)
        XCTAssertEqual(r.outfits?.first?.outfitId, 7)
        XCTAssertEqual(r.outfits?.first?.wearLogged, true)
    }
    func testAnOlderServerWithoutOutfitsStillDecodes() throws {
        let r = try decode(#"{"results":[],"saved":1,"already_saved":0,"duplicates":0,"failed":0}"#)
        XCTAssertNil(r.outfits)
    }
}
