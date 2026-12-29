import XCTest
@testable import OFTLY

/// The whole-outfit read must decode when present, and a malformed one must never break the job around it.
final class OutfitReadTests: XCTestCase {
    private let dec: JSONDecoder = { let d = JSONDecoder(); d.keyDecodingStrategy = .convertFromSnakeCase; return d }()
    private func photo(_ outfit: String) -> Data {
        Data(#"{"index":0,"filename":"a.jpg","status":"done","message":"","items":[],"outfits":[],"remaining":0\#(outfit)}"#.utf8)
    }
    func testOutfitReadDecodes() throws {
        let j = #","outfit":{"complete":false,"not_visible":["shoes"],"layering":"single layer","formality":{"value":2.5,"label":"casual"},"palette":{"kind":"neutral","colours":["white","denim"],"story":"An all-neutral palette."},"mismatches":[],"score":81.5,"reasons":[],"notes":["Not visible in the photo: shoes. They are not judged."],"basis":"Read from the 2 garments detected in this photo."}"#
        let r = try XCTUnwrap(try dec.decode(BatchPhoto.self, from: photo(j)).outfit?.value)
        XCTAssertEqual(r.formality?.label, "casual"); XCTAssertEqual(r.notVisible, ["shoes"]); XCTAssertEqual(r.score, 81.5)
    }
    func testAbsentOrNullOutfitStillDecodes() throws {
        XCTAssertNil(try dec.decode(BatchPhoto.self, from: photo("")).outfit)
        XCTAssertNil(try dec.decode(BatchPhoto.self, from: photo(#","outfit":null"#)).outfit?.value)
    }
    func testAMalformedOutfitNeverBreaksThePhoto() throws {
        let p = try dec.decode(BatchPhoto.self, from: photo(#","outfit":{"formality":"oops","score":"high","notes":5}"#))
        XCTAssertNil(p.outfit?.value); XCTAssertEqual(p.status, "done")
    }
}

final class OutfitReadHeadlineTests: XCTestCase {
    func testHeadlineCapitalisesAndMarksLayering() {
        XCTAssertEqual(ExtractView.headline("smart casual", layered: true), "Smart casual, layered")
        XCTAssertEqual(ExtractView.headline("casual", layered: false), "Casual")
        XCTAssertEqual(ExtractView.headline("", layered: false), "")
    }
}
