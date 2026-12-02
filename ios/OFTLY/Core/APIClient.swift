import Foundation

/// Errors shown to the person. `message` is always safe, plain-language text.
enum APIError: Error, LocalizedError {
    case offline
    case unauthorised
    case server(status: Int, message: String)
    case badResponse
    case notConfigured

    var errorDescription: String? {
        switch self {
        case .offline: return "You appear to be offline. Check your connection and try again."
        case .unauthorised: return "Please sign in again."
        case .server(_, let message): return message
        case .badResponse: return "Something went wrong reading the server's reply. Please try again."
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
        cfg.timeoutIntervalForRequest = 30
        cfg.requestCachePolicy = .reloadIgnoringLocalCacheData      // the server sends Cache-Control: no-store
        if !protocolClasses.isEmpty { cfg.protocolClasses = protocolClasses }
        session = URLSession(configuration: cfg)
    }

    // MARK: requests

    func get<T: Decodable>(_ path: String, query: [String: String] = [:]) async throws -> T {
        try await decodeBody(try await send("GET", path, query: query, retry: true))
    }

    func post<T: Decodable, B: Encodable>(_ path: String, body: B, idempotent: Bool = false) async throws -> T {
        let key = idempotent ? UUID().uuidString : nil
        return try await decodeBody(try await send("POST", path, body: try encoder.encode(body), idempotencyKey: key, retry: idempotent))
    }

    func send<B: Encodable>(_ method: String, _ path: String, body: B) async throws {
        _ = try await send(method, path, body: try encoder.encode(body), retry: false)
    }

    func send(_ method: String, _ path: String, query: [String: String] = [:]) async throws {
        _ = try await send(method, path, query: query, retry: false)
    }

    func put<T: Decodable, B: Encodable>(_ path: String, body: B) async throws -> T {
        try await decodeBody(try await send("PUT", path, body: try encoder.encode(body), retry: false))
    }

    func patch<T: Decodable, B: Encodable>(_ path: String, body: B) async throws -> T {
        try await decodeBody(try await send("PATCH", path, body: try encoder.encode(body), retry: false))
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
        return try await decodeBody(try await send("POST", path, body: body, contentType: "multipart/form-data; boundary=\(boundary)", retry: false))
    }

    /// Multipart upload of several JPEGs under the repeated form field `files` (outfit cut-outs, up to 6 per request).
    func uploadMany<T: Decodable>(_ path: String, field: String = "files", jpegs: [Data]) async throws -> T {
        let boundary = "oftly-" + UUID().uuidString
        var body = Data()
        for (i, j) in jpegs.enumerated() {
            body.append("--\(boundary)\r\nContent-Disposition: form-data; name=\"\(field)\"; filename=\"photo\(i + 1).jpg\"\r\nContent-Type: image/jpeg\r\n\r\n")
            body.append(j); body.append("\r\n")
        }
        body.append("--\(boundary)--\r\n")
        return try await decodeBody(try await send("POST", path, body: body, contentType: "multipart/form-data; boundary=\(boundary)", retry: false))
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
                case 200..<300: return data
                case 401:
                    if !path.hasPrefix("/api/auth/login") && !path.hasPrefix("/api/auth/register") { await MainActor.run { onUnauthorised?() } }
                    throw APIError.unauthorised
                case 500..., 429:
                    lastError = APIError.server(status: http.statusCode, message: Self.message(data) ?? "The server is busy. Please try again shortly.")
                    if retry { continue }
                    throw lastError
                default:
                    throw APIError.server(status: http.statusCode, message: Self.message(data) ?? "Request failed (\(http.statusCode)).")
                }
            } catch let e as URLError where [.notConnectedToInternet, .networkConnectionLost, .timedOut, .cannotConnectToHost, .dataNotAllowed].contains(e.code) {
                lastError = APIError.offline
                if retry { continue }
                throw APIError.offline
            }
        }
        throw lastError
    }

    private func decodeBody<T: Decodable>(_ data: Data) throws -> T {
        if T.self == EmptyResponse.self { return EmptyResponse() as! T }
        do { return try decoder.decode(T.self, from: data) } catch { throw APIError.badResponse }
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

private extension Data {
    mutating func append(_ s: String) { append(Data(s.utf8)) }
}
