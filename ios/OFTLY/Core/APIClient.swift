import Foundation
import os

/// Errors shown to the person. `message` is always safe, plain-language text.
enum APIError: Error, LocalizedError {
    case offline
    case unauthorised
    case server(status: Int, message: String)
    case badResponse
    case notConfigured
    case slow          // the request timed out: usually a sleeping server, not a lost connection
    case starting      // the host answered with a "starting up" page or a 502/503/504 instead of OFTLY data

    /// True when the problem is the connection or the server being busy or asleep, never the person's data or credentials. Such failures must not sign anyone out.
    var isTransient: Bool {
        switch self {
        case .offline, .slow, .starting: return true
        case .server(let status, _): return status >= 500 || status == 429
        default: return false
        }
    }

    var errorDescription: String? {
        switch self {
        case .offline: return "You appear to be offline. Check your connection and try again."
        case .unauthorised: return "Please sign in again."
        case .server(_, let message): return message
        case .badResponse: return "Something went wrong reading the server's reply. Please try again."
        case .slow: return "The server is taking longer than usual to answer. It may be waking up. Please try again in a moment."
        case .starting: return "OFTLY's server is starting up. This can take up to a minute after a quiet period. Please try again shortly."
        case .notConfigured: return "This build has no server address set. Set OFTLY_API_BASE in Config/Release.xcconfig."
        }
    }
}

/// Talks to the OFTLY FastAPI backend with the same session cookie and CSRF double-submit header the web app uses.
/// Cookies live in the shared HTTPCookieStorage, so the session survives relaunch until it expires (7 days idle, 30 absolute).
/// Nothing secret is compiled into the app: the base URL is the only configuration.
final class APIClient {
    static let shared = APIClient()
    let baseURL: URL?
    private let session: URLSession
    private let cookies: HTTPCookieStorage
    private let decoder: JSONDecoder = {
        let d = JSONDecoder(); d.keyDecodingStrategy = .convertFromSnakeCase; return d
    }()
    private let encoder: JSONEncoder = {
        let e = JSONEncoder(); e.keyEncodingStrategy = .convertToSnakeCase; return e
    }()
    /// Called on the main actor when the server says the session is no longer valid.
    var onUnauthorised: (@MainActor () -> Void)?

    convenience init() {
        var host = (Bundle.main.object(forInfoDictionaryKey: "OFTLYAPIBase") as? String) ?? ""
        #if DEBUG
        // UI tests only: point a Debug build at a throw-away test server. Compiled out of Release, so a shipped app cannot be redirected.
        if let o = ProcessInfo.processInfo.environment["OFTLY_UI_BASE"], o.hasPrefix("https://") || o.hasPrefix("http://localhost") || o.hasPrefix("http://127.0.0.1") { host = o }
        #endif
        let valid = !host.isEmpty && !host.contains("REPLACE_WITH")
        self.init(baseURL: valid ? URL(string: host) : nil)
    }

    /// Designated initialiser. Unit tests pass a stub URLProtocol and a private cookie jar; the app uses the defaults.
    init(baseURL: URL?, protocolClasses: [AnyClass] = [], cookies: HTTPCookieStorage = .shared) {
        self.baseURL = baseURL
        self.cookies = cookies
        let cfg = URLSessionConfiguration.default
        cfg.httpCookieStorage = cookies
        cfg.httpCookieAcceptPolicy = .always
        cfg.waitsForConnectivity = false
        cfg.timeoutIntervalForRequest = 45          // a sleeping free-tier host can take ~30-50 s to wake
        cfg.requestCachePolicy = .reloadIgnoringLocalCacheData      // the server sends Cache-Control: no-store
        if !protocolClasses.isEmpty { cfg.protocolClasses = protocolClasses }
        session = URLSession(configuration: cfg)
    }

    // MARK: requests

    func get<T: Decodable>(_ path: String, query: [String: String] = [:]) async throws -> T {
        try await decodeBody(try await send("GET", path, query: query, retry: true), path: path)
    }

    func post<T: Decodable, B: Encodable>(_ path: String, body: B, idempotent: Bool = false) async throws -> T {
        let key = idempotent ? UUID().uuidString : nil
        return try await decodeBody(try await send("POST", path, body: try encoder.encode(body), idempotencyKey: key, retry: idempotent), path: path)
    }

    func send<B: Encodable>(_ method: String, _ path: String, body: B) async throws {
        _ = try await send(method, path, body: try encoder.encode(body), retry: false)
    }

    func send(_ method: String, _ path: String, query: [String: String] = [:]) async throws {
        _ = try await send(method, path, query: query, retry: false)
    }

    func put<T: Decodable, B: Encodable>(_ path: String, body: B) async throws -> T {
        try await decodeBody(try await send("PUT", path, body: try encoder.encode(body), retry: false), path: path)
    }

    func patch<T: Decodable, B: Encodable>(_ path: String, body: B) async throws -> T {
        try await decodeBody(try await send("PATCH", path, body: try encoder.encode(body), retry: false), path: path)
    }

    /// Downloads a file (export). Returns a temporary file URL the caller can hand to a share sheet.
    func download(_ path: String, suggestedName: String) async throws -> URL {
        let data = try await send("GET", path, retry: true)
        let url = FileManager.default.temporaryDirectory.appendingPathComponent(suggestedName)
        try data.write(to: url, options: [.atomic, .completeFileProtection])
        return url
    }

    /// Multipart upload of one JPEG. The server re-encodes the image and strips location data.
    func upload<T: Decodable>(_ path: String, jpeg: Data, fields: [String: String] = [:]) async throws -> T {
        let boundary = "oftly-" + UUID().uuidString
        var body = Data()
        for (k, v) in fields { body.append("--\(boundary)\r\nContent-Disposition: form-data; name=\"\(k)\"\r\n\r\n\(v)\r\n") }
        body.append("--\(boundary)\r\nContent-Disposition: form-data; name=\"file\"; filename=\"photo.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n")
        body.append(jpeg); body.append("\r\n--\(boundary)--\r\n")
        return try await decodeBody(try await send("POST", path, body: body, contentType: "multipart/form-data; boundary=\(boundary)", retry: false), path: path)
    }

    /// Multipart upload of several JPEGs under the repeated form field `files` (outfit cut-outs, up to 6 per request).
    func uploadMany<T: Decodable>(_ path: String, query: [String: String] = [:], field: String = "files", jpegs: [Data]) async throws -> T {
        let boundary = "oftly-" + UUID().uuidString
        var body = Data()
        for (i, j) in jpegs.enumerated() {
            body.append("--\(boundary)\r\nContent-Disposition: form-data; name=\"\(field)\"; filename=\"photo\(i + 1).jpg\"\r\nContent-Type: image/jpeg\r\n\r\n")
            body.append(j); body.append("\r\n")
        }
        body.append("--\(boundary)--\r\n")
        return try await decodeBody(try await send("POST", path, query: query, body: body, contentType: "multipart/form-data; boundary=\(boundary)", retry: false), path: path)
    }

    func imageData(_ path: String) async throws -> Data { try await send("GET", path, retry: true) }

    // MARK: core

    private func csrfToken() -> String? {
        guard let base = baseURL else { return nil }
        return cookies.cookies(for: base)?.first { $0.name == "oftly_csrf" }?.value
    }

    @discardableResult
    private func send(_ method: String, _ path: String, query: [String: String] = [:], body: Data? = nil, contentType: String = "application/json",
                      idempotencyKey: String? = nil, retry: Bool) async throws -> Data {
        guard let base = baseURL else { throw APIError.notConfigured }
        guard var comps = URLComponents(url: base.appendingPathComponent(path), resolvingAgainstBaseURL: false) else { throw APIError.badResponse }
        if !query.isEmpty { comps.queryItems = query.map { URLQueryItem(name: $0.key, value: $0.value) } }
        guard let url = comps.url else { throw APIError.badResponse }
        var req = URLRequest(url: url)
        req.httpMethod = method
        if let body { req.httpBody = body; req.setValue(contentType, forHTTPHeaderField: "Content-Type") }
        req.setValue("application/json", forHTTPHeaderField: "Accept")
        if method != "GET", let t = csrfToken() { req.setValue(t, forHTTPHeaderField: "X-CSRF-Token") }
        if let k = idempotencyKey { req.setValue(k, forHTTPHeaderField: "Idempotency-Key") }

        // At most 3 attempts, exponential backoff with jitter, and only for requests that are safe to repeat.
        let attempts = retry ? 3 : 1
        var lastError: Error = APIError.offline
        for n in 0..<attempts {
            if n > 0 { try await Task.sleep(nanoseconds: UInt64((pow(2.0, Double(n)) * 0.4 + Double.random(in: 0...0.3)) * 1_000_000_000)) }
            do {
                let (data, resp) = try await session.data(for: req)
                guard let http = resp as? HTTPURLResponse else { throw APIError.badResponse }
                switch http.statusCode {
                case 200..<300:
                    // A host that is still starting can answer 200 with an HTML holding page. That is not OFTLY data and must never reach the JSON decoder.
                    if Self.looksLikeHTML(data, http) { lastError = APIError.starting; if retry { continue }; throw lastError }
                    return data
                case 401:
                    // Only a 401 that says the SESSION is invalid signs the person out. A 401 the server tags as "rejected" (wrong password, an Apple token that did not
                    // verify) is just an error message. A 401 with no tag (an older server) is treated as a lost session, which fails safe.
                    let lost = Self.isSessionLoss(http)
                    Diagnostics.shared.record(method, path, kind: "401", detail: lost ? "session invalid" : "request rejected")
                    if lost && !path.hasPrefix("/api/auth/login") && !path.hasPrefix("/api/auth/register") { await MainActor.run { onUnauthorised?() } }
                    if !lost { throw APIError.server(status: 401, message: Self.message(data) ?? "That request was refused.") }
                    throw APIError.unauthorised
                case 502, 503, 504:
                    Diagnostics.shared.record(method, path, kind: "\(http.statusCode)", detail: "server starting or unavailable")
                    lastError = APIError.starting
                    if retry { continue }
                    throw lastError
                case 500..., 429:
                    Diagnostics.shared.record(method, path, kind: "\(http.statusCode)", detail: "server error")
                    lastError = APIError.server(status: http.statusCode, message: Self.message(data) ?? "The server is busy. Please try again shortly.")
                    if retry { continue }
                    throw lastError
                default:
                    Diagnostics.shared.record(method, path, kind: "\(http.statusCode)")
                    throw APIError.server(status: http.statusCode, message: Self.message(data) ?? "Request failed (\(http.statusCode)).")
                }
            } catch let e as URLError where e.code == .cancelled {
                throw CancellationError()          // the view went away or a newer request superseded this one: not a failure, never shown as one
            } catch let e as URLError where e.code == .timedOut {
                Diagnostics.shared.record(method, path, kind: "timeout")
                lastError = APIError.slow
                if retry { continue }
                throw APIError.slow
            } catch let e as URLError where [.notConnectedToInternet, .networkConnectionLost, .cannotConnectToHost, .dataNotAllowed].contains(e.code) {
                Diagnostics.shared.record(method, path, kind: "offline")
                lastError = APIError.offline
                if retry { continue }
                throw APIError.offline
            }
        }
        throw lastError
    }

    private func decodeBody<T: Decodable>(_ data: Data, path: String = "") throws -> T {
        if T.self == EmptyResponse.self { return EmptyResponse() as! T }
        do { return try decoder.decode(T.self, from: data) }
        catch {
            // Say exactly which endpoint and field failed (route, key path and expected type only; the log never contains values).
            let why = Self.describe(error)
            Self.log.error("decode \(String(describing: T.self), privacy: .public) from \(Diagnostics.scrub(path), privacy: .public) failed: \(why, privacy: .public)")
            Diagnostics.shared.record("GET", path, kind: "decode \(String(describing: T.self))", detail: why)
            throw APIError.badResponse
        }
    }

    private static let log = Logger(subsystem: "com.mouryadusi.oftly", category: "api")
    static func describe(_ e: Error) -> String {
        guard let d = e as? DecodingError else { return "not a decoding error" }
        func path(_ c: DecodingError.Context) -> String { c.codingPath.map(\.stringValue).joined(separator: ".") }
        switch d {
        case .keyNotFound(let k, let c): return "missing key \(k.stringValue) at \(path(c))"
        case .typeMismatch(let t, let c): return "wrong type (expected \(t)) at \(path(c))"
        case .valueNotFound(let t, let c): return "null for \(t) at \(path(c))"
        case .dataCorrupted(let c): return "corrupt data at \(path(c))"
        @unknown default: return "unknown decoding error"
        }
    }

    /// True when a 401 means the session itself is gone. Tag "rejected" = refused for another reason; no tag = assume the session is gone.
    static func isSessionLoss(_ http: HTTPURLResponse) -> Bool {
        guard let tag = http.value(forHTTPHeaderField: "X-OFTLY-Auth")?.lowercased() else { return true }
        return tag == "session-invalid"
    }

    static func looksLikeHTML(_ data: Data, _ http: HTTPURLResponse) -> Bool {
        if (http.value(forHTTPHeaderField: "Content-Type") ?? "").lowercased().contains("text/html") { return true }
        guard let first = data.first(where: { !$0.isWhitespaceByte }) else { return false }
        return first == UInt8(ascii: "<")
    }

    /// FastAPI errors are {"detail": "text"} or {"detail": [{"msg": ...}]}.
    private static func message(_ data: Data) -> String? {
        guard let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return nil }
        if let s = obj["detail"] as? String { return s }
        if let arr = obj["detail"] as? [[String: Any]], let m = arr.first?["msg"] as? String { return m }
        return nil
    }
}

struct EmptyResponse: Decodable {
    init() {}

    init(from decoder: Decoder) throws {}
}

private extension UInt8 { var isWhitespaceByte: Bool { self == 0x20 || self == 0x0A || self == 0x0D || self == 0x09 } }

private extension Data {
    mutating func append(_ s: String) { append(Data(s.utf8)) }
}
