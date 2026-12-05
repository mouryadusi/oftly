import Foundation
import os

/// A short, private log of the last failed requests so "That didn't load" can be traced to an endpoint and a field. It stores the method, the path WITHOUT its query
/// string, the HTTP status or failure kind, and (for a decoding failure) the field name and expected type. It never stores request or response bodies, cookies,
/// tokens, e-mail addresses or any garment/photo data. It lives in memory only (cleared when the app quits) and is shown in Settings > Connection report.
final class Diagnostics {
    static let shared = Diagnostics()
    struct Event: Identifiable, Equatable {
        let id = UUID()
        let at: Date; let method: String; let path: String; let kind: String; let detail: String
        var line: String { "\(ISO8601DateFormatter().string(from: at)) \(method) \(path) \(kind)\(detail.isEmpty ? "" : " " + detail)" }
    }
    private let lock = NSLock()
    private var events: [Event] = []
    private let limit = 30

    /// Strips the query string and any numeric id so the report groups by route and never carries identifiers.
    static func scrub(_ path: String) -> String {
        let p = path.split(separator: "?", maxSplits: 1).first.map(String.init) ?? path
        return p.split(separator: "/", omittingEmptySubsequences: false).map { seg in seg.allSatisfy(\.isNumber) && !seg.isEmpty ? ":id" : String(seg) }.joined(separator: "/")
    }

    func record(_ method: String, _ path: String, kind: String, detail: String = "") {
        lock.lock(); defer { lock.unlock() }
        events.append(Event(at: Date(), method: method, path: Self.scrub(path), kind: kind, detail: detail))
        if events.count > limit { events.removeFirst(events.count - limit) }
    }
    var recent: [Event] { lock.lock(); defer { lock.unlock() }; return events.reversed() }
    func clear() { lock.lock(); events.removeAll(); lock.unlock() }
    var report: String { recent.isEmpty ? "No failed requests since the app opened." : recent.map(\.line).joined(separator: "\n") }
}
