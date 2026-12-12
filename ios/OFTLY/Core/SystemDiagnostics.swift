import Foundation
import MetricKit

/// Apple MetricKit diagnostics: crash, hang, CPU and disk-write reports that iOS collects on the device and delivers to the app on a later launch.
/// No third-party SDK, nothing is uploaded, and no wardrobe, account or personal data is read. Only compact, scrubbed summaries are kept (newest 20, in the app's own
/// Application Support folder with complete file protection) and the person can view or share them from Settings → Diagnostics.
struct DiagnosticSummary: Codable, Equatable, Identifiable {
    var id = UUID()
    var date: Date
    var kind: String          // "crash", "hang", "cpu", "disk", "launch", "memory"
    var detail: String        // fixed-vocabulary facts only: signal, exception type, termination reason, durations, counts
    var appVersion: String

    var line: String { "\(ISO8601DateFormatter().string(from: date)) v\(appVersion) \(kind) \(detail)" }
}

/// Pure formatting, kept free of MetricKit types so it can be unit tested on plain values.
enum DiagnosticFormat {
    static func crash(exceptionType: Int?, signal: Int?, reason: String?) -> String {
        var parts: [String] = []
        if let exceptionType { parts.append("exception=\(exceptionType)") }
        if let signal { parts.append("signal=\(signal)") }
        if let reason, !reason.isEmpty { parts.append("reason=\(scrub(reason))") }
        return parts.isEmpty ? "no details" : parts.joined(separator: " ")
    }
    static func seconds(_ s: Double) -> String { String(format: "%.1fs", s) }
    /// Free text from the system can in principle contain a path or an address; keep only a short, token-like form.
    static func scrub(_ s: String) -> String {
        let allowed = s.unicodeScalars.map { CharacterSet.alphanumerics.union(.init(charactersIn: " ._-:")).contains($0) ? Character($0) : "_" }
        return String(String(allowed).prefix(80))
    }
    static func trim(_ list: [DiagnosticSummary], limit: Int = 20) -> [DiagnosticSummary] { Array(list.sorted { $0.date > $1.date }.prefix(limit)) }
}

final class SystemDiagnostics: NSObject, MXMetricManagerSubscriber {
    static let shared = SystemDiagnostics()
    private let lock = NSLock()
    private let url: URL
    private let version = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "?"

    init(directory: URL? = nil) {
        let base = directory ?? FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        try? FileManager.default.createDirectory(at: base, withIntermediateDirectories: true)
        url = base.appendingPathComponent("system-diagnostics.json")
        super.init()
    }

    func start() { MXMetricManager.shared.add(self) }

    var all: [DiagnosticSummary] {
        lock.lock(); defer { lock.unlock() }
        guard let d = try? Data(contentsOf: url) else { return [] }
        let dec = JSONDecoder(); dec.dateDecodingStrategy = .iso8601
        return (try? dec.decode([DiagnosticSummary].self, from: d)) ?? []
    }
    func append(_ new: [DiagnosticSummary]) {
        guard !new.isEmpty else { return }
        let merged = DiagnosticFormat.trim(all + new)
        lock.lock(); defer { lock.unlock() }
        let enc = JSONEncoder(); enc.dateEncodingStrategy = .iso8601
        if let d = try? enc.encode(merged) { try? d.write(to: url, options: [.atomic, .completeFileProtection]) }
    }
    func clear() { lock.lock(); try? FileManager.default.removeItem(at: url); lock.unlock() }
    var report: String { all.isEmpty ? "No crash, hang or performance reports have been delivered by iOS yet." : all.map(\.line).joined(separator: "\n") }

    // MARK: MXMetricManagerSubscriber
    func didReceive(_ payloads: [MXDiagnosticPayload]) {
        var out: [DiagnosticSummary] = []
        for p in payloads {
            let when = p.timeStampEnd
            for c in p.crashDiagnostics ?? [] {
                out.append(.init(date: when, kind: "crash", detail: DiagnosticFormat.crash(exceptionType: c.exceptionType?.intValue, signal: c.signal?.intValue, reason: c.terminationReason), appVersion: c.metaData.applicationBuildVersion))
            }
            for h in p.hangDiagnostics ?? [] {
                out.append(.init(date: when, kind: "hang", detail: "duration=" + DiagnosticFormat.seconds(h.hangDuration.converted(to: .seconds).value), appVersion: h.metaData.applicationBuildVersion))
            }
            for c in p.cpuExceptionDiagnostics ?? [] {
                out.append(.init(date: when, kind: "cpu", detail: "cpu=" + DiagnosticFormat.seconds(c.totalCPUTime.converted(to: .seconds).value), appVersion: c.metaData.applicationBuildVersion))
            }
            for d in p.diskWriteExceptionDiagnostics ?? [] {
                out.append(.init(date: when, kind: "disk", detail: "written=\(Int(d.totalWritesCaused.converted(to: .megabytes).value))MB", appVersion: d.metaData.applicationBuildVersion))
            }
        }
        append(out)
    }

    /// Daily aggregates: only app launch time and peak memory are kept, as one line each.
    func didReceive(_ payloads: [MXMetricPayload]) {
        var out: [DiagnosticSummary] = []
        for p in payloads {
            if let launch = p.applicationLaunchMetrics {
                let buckets = launch.histogrammedTimeToFirstDraw.bucketEnumerator.allObjects.compactMap { $0 as? MXHistogramBucket<UnitDuration> }
                let n = buckets.count
                if n > 0 { out.append(.init(date: p.timeStampEnd, kind: "launch", detail: "first-draw-buckets=\(n)", appVersion: p.metaData?.applicationBuildVersion ?? version)) }
            }
            if let mem = p.memoryMetrics {
                out.append(.init(date: p.timeStampEnd, kind: "memory", detail: "peak=\(Int(mem.peakMemoryUsage.converted(to: .megabytes).value))MB", appVersion: p.metaData?.applicationBuildVersion ?? version))
            }
        }
        append(out)
    }
}
