import XCTest
import UserNotifications
@testable import OFTLY

final class DailyReminderTests: XCTestCase {
    private func defaults() -> UserDefaults { let d = UserDefaults(suiteName: "reminder-tests-\(UUID().uuidString)")!; return d }

    func testOffByDefaultAtEightAM() {
        XCTAssertEqual(DailyReminder.load(defaults()), .init(enabled: false, hour: 8, minute: 0))
    }
    func testSettingRoundTripsAndIsClamped() {
        let d = defaults()
        DailyReminder.save(.init(enabled: true, hour: 7, minute: 45), d)
        XCTAssertEqual(DailyReminder.load(d), .init(enabled: true, hour: 7, minute: 45))
        d.set(99, forKey: "oftly.reminder.hour"); d.set(-5, forKey: "oftly.reminder.minute")
        XCTAssertEqual(DailyReminder.load(d).hour, 23); XCTAssertEqual(DailyReminder.load(d).minute, 0)
    }
    func testTriggerRepeatsDailyAtTheChosenTime() {
        let t = DailyReminder.trigger(hour: 6, minute: 30)
        XCTAssertTrue(t.repeats); XCTAssertEqual(t.dateComponents.hour, 6); XCTAssertEqual(t.dateComponents.minute, 30)
    }
    func testSignOutTurnsItOffButKeepsTheTime() {
        let d = defaults(); DailyReminder.save(.init(enabled: true, hour: 9, minute: 15), d)
        DailyReminder.clearOnSignOut(d)
        XCTAssertEqual(DailyReminder.load(d), .init(enabled: false, hour: 9, minute: 15))
    }
}
