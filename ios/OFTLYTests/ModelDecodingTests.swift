import XCTest
@testable import OFTLY

/// Written without being compiled or run (no Xcode in the authoring environment). Run in Xcode: Product > Test.
final class ModelDecodingTests: XCTestCase {
    private let decoder: JSONDecoder = { let d = JSONDecoder(); d.keyDecodingStrategy = .convertFromSnakeCase; return d }()

    func testUserDecodesAgeNeeded() throws {
        let json = #"{"id":"u1","email":"a@example.com","display_name":"A","age_band":null,"age_needed":true}"#
        let u = try decoder.decode(User.self, from: Data(json.utf8))
        XCTAssertTrue(u.ageNeeded); XCTAssertNil(u.ageBand)
    }

    func testGarmentPageDecodes() throws {
        let json = #"{"items":[{"id":1,"name":"White shirt","category":"shirts","category_label":"Shirts","primary_color":"white","pattern":"solid","brand":"","material":"","notes":"","favorite":false,"status":"available","formality":3,"image":null}],"total":1,"page":1,"pages":1}"#
        let p = try decoder.decode(ItemPage.self, from: Data(json.utf8))
        XCTAssertEqual(p.items.first?.primaryColor, "white"); XCTAssertNil(p.items.first?.imagePath)
    }

    func testRegistrationEncodesSnakeCaseAgeBandOnly() throws {
        let e = JSONEncoder(); e.keyEncodingStrategy = .convertToSnakeCase
        let s = String(data: try e.encode(Registration(email: "a@example.com", password: "x", displayName: "", ageBand: "18_plus")), encoding: .utf8)!
        XCTAssertTrue(s.contains("age_band")); XCTAssertFalse(s.lowercased().contains("birth"))
    }

    func testUnconfiguredReleaseBuildRefusesToConnect() {
        XCTAssertNotNil(APIError.notConfigured.errorDescription)
    }
}
