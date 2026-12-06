import XCTest
@testable import OFTLY

final class SessionVaultTests: XCTestCase {
    private let base = URL(string: "https://oftly.example.invalid")!
    private let jar = HTTPCookieStorage.shared

    override func setUp() { wipe() }
    override func tearDown() { wipe() }
    private func wipe() { SessionVault.clear(); jar.cookies(for: base)?.forEach { jar.deleteCookie($0) } }
    private func put(_ name: String, _ value: String, expires: Date) {
        jar.setCookie(HTTPCookie(properties: [.domain: base.host!, .path: "/", .name: name, .value: value, .expires: expires, .secure: "TRUE"])!)
    }

    func testSessionCookieSurvivesALostCookieJar() {
        put("oftly_session", "tok", expires: Date().addingTimeInterval(3600)); put("oftly_csrf", "csrf", expires: Date().addingTimeInterval(3600))
        SessionVault.save(base: base)
        jar.cookies(for: base)?.forEach { jar.deleteCookie($0) }                      // what a killed app or cookie flush race looks like
        XCTAssertFalse(SessionVault.hasSession(base: base))
        XCTAssertTrue(SessionVault.restore(base: base))
        XCTAssertEqual(jar.cookies(for: base)?.first { $0.name == "oftly_session" }?.value, "tok")
        XCTAssertEqual(jar.cookies(for: base)?.first { $0.name == "oftly_csrf" }?.value, "csrf")
    }

    func testExpiredSessionIsNotRestoredAndIsRemoved() {
        put("oftly_session", "old", expires: Date().addingTimeInterval(3600))
        SessionVault.save(base: base)
        jar.cookies(for: base)?.forEach { jar.deleteCookie($0) }
        XCTAssertFalse(SessionVault.restore(base: base, now: Date().addingTimeInterval(7200)))
        XCTAssertFalse(SessionVault.restore(base: base), "expired copy must have been cleared")
    }

    func testClearRemovesTheKeychainCopy() {
        put("oftly_session", "tok", expires: Date().addingTimeInterval(3600))
        SessionVault.save(base: base); SessionVault.clear()
        jar.cookies(for: base)?.forEach { jar.deleteCookie($0) }
        XCTAssertFalse(SessionVault.restore(base: base))
    }

    func testNothingIsSavedWithoutASessionCookie() {
        put("oftly_csrf", "csrf", expires: Date().addingTimeInterval(3600))
        SessionVault.save(base: base)
        jar.cookies(for: base)?.forEach { jar.deleteCookie($0) }
        XCTAssertFalse(SessionVault.restore(base: base))
    }
}

final class GarmentDecodingTolerance: XCTestCase {
    private let dec: JSONDecoder = { let d = JSONDecoder(); d.keyDecodingStrategy = .convertFromSnakeCase; return d }()

    func testNullOptionalFieldsDoNotBreakTheCloset() throws {
        let j = #"{"items":[{"id":1,"name":"Blue blazer","category":"jackets","pattern":null,"brand":null,"material":null,"notes":null,"formality":null,"favorite":null,"status":null,"section":null,"primary_color":null,"image":null,"price":null},{"id":2,"name":"Plain tee","category":"tshirts"}],"total":2,"page":1,"pages":1}"#
        let p = try dec.decode(ItemPage.self, from: Data(j.utf8))
        XCTAssertEqual(p.items.count, 2); XCTAssertEqual(p.items[0].pattern, "solid"); XCTAssertEqual(p.items[0].section, "clothes"); XCTAssertEqual(p.items[1].status, "available")
    }

    func testMissingIdentityStillFails() {
        XCTAssertThrowsError(try dec.decode(Garment.self, from: Data(#"{"name":"x","category":"y"}"#.utf8)))
    }
}
