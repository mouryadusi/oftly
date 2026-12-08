import XCTest

/// UI tests that need no account. Tests that sign in need a throw-away test account on a test server and read it from the environment
/// (OFTLY_UI_EMAIL, OFTLY_UI_PASSWORD, OFTLY_UI_BASE). They are skipped, not faked, when those are not set. Never put real credentials in the repository.
final class OFTLYUITests: XCTestCase {
    override func setUp() { continueAfterFailure = false }

    private func launch() -> XCUIApplication { let a = XCUIApplication(); a.launch(); return a }

    func testSignInScreenShowsBrandAndFields() {
        let app = launch()
        XCTAssertTrue(app.buttons["Sign in"].waitForExistence(timeout: 20))
        XCTAssertTrue(app.textFields["Email"].exists)
        XCTAssertTrue(app.secureTextFields["Password"].exists)
        XCTAssertTrue(app.buttons["Create an account"].exists)
        XCTAssertTrue(app.buttons["Forgot your password?"].exists)
    }

    func testSignInButtonIsDisabledUntilFieldsAreFilled() {
        let app = launch()
        let signIn = app.buttons["Sign in"]
        XCTAssertTrue(signIn.waitForExistence(timeout: 20))
        XCTAssertFalse(signIn.isEnabled)
    }

    func testCreateAccountRequiresAgeRange() {
        let app = launch()
        app.buttons["Create an account"].tap()
        XCTAssertTrue(app.buttons["Create account"].waitForExistence(timeout: 5))
        XCTAssertFalse(app.buttons["Create account"].isEnabled)
    }

    func testMainNavigationAfterSignIn() throws {
        let env = ProcessInfo.processInfo.environment
        guard let email = env["OFTLY_UI_EMAIL"], let pw = env["OFTLY_UI_PASSWORD"] else { throw XCTSkip("OFTLY_UI_EMAIL / OFTLY_UI_PASSWORD not set") }
        let app = launch()
        let field = app.textFields["Email"]; XCTAssertTrue(field.waitForExistence(timeout: 20))
        field.tap(); field.typeText(email)
        let pass = app.secureTextFields["Password"]; pass.tap(); pass.typeText(pw)
        app.buttons["Sign in"].tap()
        for tab in ["Home", "Closet", "Discover", "Stylist", "You"] {
            XCTAssertTrue(app.tabBars.buttons[tab].waitForExistence(timeout: 20), "\(tab) tab missing")
        }
        for action in ["Add clothes", "Log outfit", "Ask stylist", "Planner"] {       // Home quick actions
            XCTAssertTrue(app.buttons[action].waitForExistence(timeout: 10), "\(action) quick action missing on Home")
        }
        app.tabBars.buttons["Discover"].tap()
        XCTAssertTrue(app.staticTexts["Ideas worth wearing"].waitForExistence(timeout: 10) || app.searchFields.firstMatch.waitForExistence(timeout: 10))
        app.tabBars.buttons["Stylist"].tap()
        XCTAssertTrue(app.staticTexts["What are you dressing for?"].waitForExistence(timeout: 10))      // nothing runs until asked
        app.tabBars.buttons["You"].tap()
        XCTAssertTrue(app.staticTexts["Face-Off"].waitForExistence(timeout: 10))
        app.tabBars.buttons["Closet"].tap()
        XCTAssertTrue(app.buttons["Add clothes"].waitForExistence(timeout: 10))
    }
}
