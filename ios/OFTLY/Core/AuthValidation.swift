import Foundation

/// Client-side checks that mirror the server's rules (backend/app/auth.py) so people get an instant, specific message.
/// The server still validates everything; these only prevent obviously invalid submissions.
enum AuthValidation {
    private static let emailRegex = try! NSRegularExpression(pattern: #"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"#)

    static func email(_ raw: String) -> String? {
        let e = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        if e.isEmpty { return "Enter your email address." }
        if e.count > 254 || emailRegex.firstMatch(in: e, range: NSRange(e.startIndex..., in: e)) == nil { return "Enter a valid email address, like name@example.com." }
        return nil
    }

    static func firstName(_ raw: String) -> String? {
        let n = raw.split(whereSeparator: { $0.isWhitespace }).joined(separator: " ")
        if n.isEmpty { return "Please enter your first name." }
        if n.count > 60 { return "Use 60 characters or fewer for your first name." }
        if n.unicodeScalars.contains(where: { $0.value < 32 }) { return "Your first name can't contain control characters." }
        return nil
    }

    static func cleanName(_ raw: String) -> String { raw.split(whereSeparator: { $0.isWhitespace }).joined(separator: " ") }

    /// Length and "contains your email name" are checked here. The "too common" list stays on the server.
    static func password(_ pw: String, email: String) -> String? {
        if pw.count < 12 { return "Use at least 12 characters. A few random words make a strong, memorable password." }
        if pw.count > 128 { return "Use at most 128 characters." }
        if Set(pw).count < 5 { return "That password is too easy to guess. Choose something less common." }
        let local = email.trimmingCharacters(in: .whitespaces).lowercased().split(separator: "@", maxSplits: 1, omittingEmptySubsequences: false).first.map(String.init) ?? ""
        if local.count >= 4 && pw.lowercased().contains(local) { return "Your password shouldn't contain your email name." }
        return nil
    }

    static func confirm(_ pw: String, _ again: String) -> String? { pw == again ? nil : "The two passwords don't match." }
}

/// Time-of-day greeting from the device's local clock, and a friendly style question that varies by day.
enum Greeting {
    enum Part: String { case morning = "Morning", afternoon = "Afternoon", evening = "Evening", night = "Night" }

    static func part(for date: Date, calendar: Calendar = .current) -> Part {
        switch calendar.component(.hour, from: date) {
        case 5..<12: return .morning
        case 12..<17: return .afternoon
        case 17..<21: return .evening
        default: return .night
        }
    }

    /// "Good Morning, Maya!" Without a saved first name it says only "Good Morning!", never a stand-in like "User".
    static func text(name: String, date: Date = Date(), calendar: Calendar = .current) -> String {
        let n = AuthValidation.cleanName(name)
        let p = part(for: date, calendar: calendar).rawValue
        return n.isEmpty ? "Good \(p)!" : "Good \(p), \(n)!"
    }

    private static let questions: [Part: [String]] = [
        .morning: ["Looking for a fresh look today?", "What’s on your calendar today?", "Ready to start the day in something you love?"],
        .afternoon: ["Ready to discover your style?", "Need something for tonight?", "Want a fresh take on what you already own?"],
        .evening: ["Planning something for the evening?", "Want to lay out tomorrow’s outfit?", "Dressing for a night out?"],
        .night: ["Setting out something for tomorrow?", "Want to plan tomorrow’s look?", "Winding down? Tomorrow’s outfit can be ready."],
    ]

    /// Stable for a given day and part of day (so it doesn't flicker on every redraw), different the next day.
    static func question(date: Date = Date(), calendar: Calendar = .current) -> String {
        let list = questions[part(for: date, calendar: calendar)] ?? []
        guard !list.isEmpty else { return "Looking for a fresh look today?" }
        let day = calendar.ordinality(of: .day, in: .year, for: date) ?? 0
        return list[day % list.count]
    }
}
