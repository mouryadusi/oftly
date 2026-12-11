import Foundation
import UserNotifications

/// An optional, on-device daily reminder to look at today's outfit. It is a LOCAL notification: nothing is sent to a server, no push token or Apple push
/// entitlement is involved, and the text is fixed and generic (no wardrobe or personal data). It is off until the person turns it on and allows notifications.
enum DailyReminder {
    static let identifier = "oftly.daily.outfit"
    private static let enabledKey = "oftly.reminder.enabled", hourKey = "oftly.reminder.hour", minuteKey = "oftly.reminder.minute"

    struct Setting: Equatable { var enabled: Bool; var hour: Int; var minute: Int }

    static func load(_ d: UserDefaults = .standard) -> Setting {
        let h = d.object(forKey: hourKey) as? Int ?? 8, m = d.object(forKey: minuteKey) as? Int ?? 0
        return Setting(enabled: d.bool(forKey: enabledKey), hour: min(max(h, 0), 23), minute: min(max(m, 0), 59))
    }
    static func save(_ s: Setting, _ d: UserDefaults = .standard) { d.set(s.enabled, forKey: enabledKey); d.set(s.hour, forKey: hourKey); d.set(s.minute, forKey: minuteKey) }

    /// The repeating trigger for a time of day (pure, so it can be unit tested).
    static func trigger(hour: Int, minute: Int) -> UNCalendarNotificationTrigger {
        var c = DateComponents(); c.hour = min(max(hour, 0), 23); c.minute = min(max(minute, 0), 59)
        return UNCalendarNotificationTrigger(dateMatching: c, repeats: true)
    }

    enum Outcome: Equatable { case scheduled, denied, failed }

    /// Asks permission only now (when the person turns it on), then schedules one repeating request, replacing any earlier one.
    static func enable(hour: Int, minute: Int, center: UNUserNotificationCenter = .current()) async -> Outcome {
        do {
            let granted = try await center.requestAuthorization(options: [.alert, .sound])
            guard granted else { cancel(center: center); return .denied }
            let content = UNMutableNotificationContent()
            content.title = "Today's outfit"; content.body = "Open OFTLY to style today from the clothes you own."; content.sound = .default
            center.removePendingNotificationRequests(withIdentifiers: [identifier])
            try await center.add(UNNotificationRequest(identifier: identifier, content: content, trigger: trigger(hour: hour, minute: minute)))
            return .scheduled
        } catch { return .failed }
    }

    static func cancel(center: UNUserNotificationCenter = .current()) {
        center.removePendingNotificationRequests(withIdentifiers: [identifier])
    }

    /// Sign-out and account deletion switch the reminder off, so a signed-out device never shows it.
    static func clearOnSignOut(_ d: UserDefaults = .standard) { cancel(); save(Setting(enabled: false, hour: load(d).hour, minute: load(d).minute), d) }
}
