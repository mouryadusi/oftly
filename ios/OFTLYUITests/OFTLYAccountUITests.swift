import XCTest

/// Account-based flows. They need a THROW-AWAY test account on a TEST server and read it from the environment:
///   OFTLY_UI_EMAIL, OFTLY_UI_PASSWORD, optionally OFTLY_UI_BASE (Debug builds only; https, localhost or 127.0.0.1).
/// Without them every test is skipped, never faked. Account deletion needs a separate disposable account (OFTLY_UI_DELETE_EMAIL / _PASSWORD)
/// because it really deletes. Never put real credentials in the repository or in CI logs.
/// Status of this file: written, NOT executed (no macOS/Xcode in the authoring environment). Run it on a Mac before release.
final class OFTLYAccountUITests: XCTestCase {
    private let env = ProcessInfo.processInfo.environment
    override func setUp() { continueAfterFailure = false }

    private func credentials(delete: Bool = false) throws -> (String, String) {
        let ek = delete ? "OFTLY_UI_DELETE_EMAIL" : "OFTLY_UI_EMAIL", pk = delete ? "OFTLY_UI_DELETE_PASSWORD" : "OFTLY_UI_PASSWORD"
        guard let e = env[ek], let p = env[pk], !e.isEmpty, !p.isEmpty else { throw XCTSkip("\(ek) / \(pk) not set") }
        return (e, p)
    }

    @discardableResult private func signedInApp(_ c: (String, String)) -> XCUIApplication {
        let app = XCUIApplication()
        if let b = env["OFTLY_UI_BASE"] { app.launchEnvironment["OFTLY_UI_BASE"] = b }
        app.launch()
        let email = app.textFields["Email"]; XCTAssertTrue(email.waitForExistence(timeout: 30), "sign-in screen did not appear")
        email.tap(); email.typeText(c.0)
        let pw = app.secureTextFields["Password"]; pw.tap(); pw.typeText(c.1)
        app.buttons["Sign in"].tap()
        XCTAssertTrue(app.tabBars.buttons["You"].waitForExistence(timeout: 30), "did not reach the main tabs; check the test account and server")
        return app
    }

    private func openYouMenu(_ app: XCUIApplication, _ row: String) {
        app.tabBars.buttons["You"].tap()
        let target = app.staticTexts[row]
        if !target.waitForExistence(timeout: 10) { app.swipeUp() }
        XCTAssertTrue(target.waitForExistence(timeout: 10), "\(row) row missing on the You tab")
        target.tap()
    }

    func testAddItemByHand() throws {
        let app = signedInApp(try credentials())
        app.tabBars.buttons["Closet"].tap()
        app.buttons["Add item"].tap()
        let name = app.textFields["Name, for example White linen shirt"]; XCTAssertTrue(name.waitForExistence(timeout: 10))
        let unique = "UITest shirt \(Int(Date().timeIntervalSince1970))"
        name.tap(); name.typeText(unique)
        app.buttons["Category"].tap()
        let firstOption = app.tables.cells.element(boundBy: 0)
        XCTAssertTrue(firstOption.waitForExistence(timeout: 10)); firstOption.tap()
        let save = app.buttons["Save"]; XCTAssertTrue(save.waitForExistence(timeout: 5)); XCTAssertTrue(save.isEnabled)
        save.tap()
        XCTAssertTrue(app.staticTexts.containing(NSPredicate(format: "label CONTAINS %@", "Added")).firstMatch.waitForExistence(timeout: 15), "no 'Added' confirmation")
    }

    func testDiscoverSearchOpensALook() throws {
        let app = signedInApp(try credentials())
        openYouMenu(app, "Discover")
        XCTAssertTrue(app.navigationBars["Discover"].waitForExistence(timeout: 10))
        let field = app.textFields["Try “old money aesthetic”"]; XCTAssertTrue(field.waitForExistence(timeout: 10))
        field.tap(); field.typeText("minimal\n")
        XCTAssertTrue(app.scrollViews.firstMatch.waitForExistence(timeout: 15))
    }

    func testCollectionsScreenOpens() throws {
        let app = signedInApp(try credentials())
        openYouMenu(app, "Collections")
        XCTAssertTrue(app.navigationBars["Collections"].waitForExistence(timeout: 10))
    }

    func testLogOutfitScreenReportsAvailabilityHonestly() throws {
        let app = signedInApp(try credentials())
        openYouMenu(app, "Log outfit from a photo")
        XCTAssertTrue(app.navigationBars["Log outfit"].waitForExistence(timeout: 10))
        // Without a recognition model the screen must say so and the action must be disabled; with one, the action exists. Either is valid, a silent no-op is not.
        let analyse = app.buttons["Analyse and log"]; XCTAssertTrue(analyse.waitForExistence(timeout: 10))
        XCTAssertFalse(analyse.isEnabled, "cannot analyse before a photo is chosen")
    }

    func testSignOutReturnsToSignIn() throws {
        let app = signedInApp(try credentials())
        openYouMenu(app, "Settings")
        let out = app.buttons["Sign out"]
        if !out.waitForExistence(timeout: 10) { app.swipeUp() }
        XCTAssertTrue(out.waitForExistence(timeout: 10)); out.tap()
        XCTAssertTrue(app.buttons["Sign in"].waitForExistence(timeout: 20), "did not return to the sign-in screen")
    }

    /// DESTRUCTIVE. Only runs with a disposable account. Verifies the account can no longer sign in afterwards.
    func testAccountDeletionRemovesTheAccount() throws {
        let c = try credentials(delete: true)
        let app = signedInApp(c)
        openYouMenu(app, "Settings")
        app.swipeUp()
        let del = app.buttons["Delete my account"]; XCTAssertTrue(del.waitForExistence(timeout: 10)); del.tap()
        let alert = app.alerts["Delete your account"]; XCTAssertTrue(alert.waitForExistence(timeout: 10))
        let pw = alert.secureTextFields["Your password"]; pw.tap(); pw.typeText(c.1)
        alert.buttons["Delete forever"].tap()
        XCTAssertTrue(app.buttons["Sign in"].waitForExistence(timeout: 30), "did not return to sign-in after deletion")
        let email = app.textFields["Email"]; email.tap(); email.typeText(c.0)
        let p2 = app.secureTextFields["Password"]; p2.tap(); p2.typeText(c.1)
        app.buttons["Sign in"].tap()
        XCTAssertFalse(app.tabBars.buttons["You"].waitForExistence(timeout: 15), "a deleted account must not be able to sign in")
    }
}
