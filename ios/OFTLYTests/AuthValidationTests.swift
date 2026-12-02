import XCTest
@testable import OFTLY

final class AuthValidationTests: XCTestCase {
    func testEmail() {
        for ok in ["a@b.co", "maya.rose+shop@example.com", "x_y@sub.domain.org"] { XCTAssertNil(AuthValidation.email(ok), ok) }
        for bad in ["", "   ", "plain", "a@b", "a@@b.com", "a b@c.com", "@c.com", "a@c..com", "a@-c.com"] { XCTAssertNotNil(AuthValidation.email(bad), bad) }
    }
    func testFirstNameIsRequired() {
        XCTAssertNotNil(AuthValidation.firstName("")); XCTAssertNotNil(AuthValidation.firstName("   \n "))
        XCTAssertNil(AuthValidation.firstName("Maya")); XCTAssertEqual(AuthValidation.cleanName("  Maya   Rose "), "Maya Rose")
        XCTAssertNotNil(AuthValidation.firstName(String(repeating: "a", count: 61)))
    }
    func testPasswordRules() {
        XCTAssertNotNil(AuthValidation.password("short", email: "a@b.com"))
        XCTAssertNotNil(AuthValidation.password("aaaaaaaaaaaaaaaa", email: "a@b.com"))
        XCTAssertNil(AuthValidation.password("correct horse battery 91", email: "a@b.com"))
        XCTAssertNotNil(AuthValidation.password("contains-mayarose-here1", email: "mayarose@x.com"))
    }
    func testConfirm() { XCTAssertNil(AuthValidation.confirm("a", "a")); XCTAssertNotNil(AuthValidation.confirm("a", "b")) }

    private func date(_ h: Int) -> (Date, Calendar) {
        var cal = Calendar(identifier: .gregorian); cal.timeZone = TimeZone(identifier: "Asia/Dubai")!
        return (cal.date(from: DateComponents(year: 2026, month: 12, day: 2, hour: h, minute: 30))!, cal)
    }
    func testGreetingBoundaries() {
        let expect: [(Int, String)] = [(4, "Night"), (5, "Morning"), (11, "Morning"), (12, "Afternoon"), (16, "Afternoon"), (17, "Evening"), (20, "Evening"), (21, "Night"), (0, "Night")]
        for (h, p) in expect { let (d, c) = date(h); XCTAssertEqual(Greeting.text(name: "Maya", date: d, calendar: c), "Good \(p), Maya!", "hour \(h)") }
    }
    func testNoGenericNameWhenMissing() {
        let (d, c) = date(14); XCTAssertEqual(Greeting.text(name: "  ", date: d, calendar: c), "Good Afternoon!")
    }
    func testQuestionIsStablePerDayAndNeverEmpty() {
        let (d, c) = date(9); XCTAssertEqual(Greeting.question(date: d, calendar: c), Greeting.question(date: d, calendar: c)); XCTAssertFalse(Greeting.question(date: d, calendar: c).isEmpty)
    }
}
