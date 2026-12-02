import XCTest
@testable import OFTLY

/// Exercises the real APIClient against a stub URLProtocol: no network, no server. Covers CSRF, 401 handling, retry rules, offline mapping and error text.
final class StubProtocol: URLProtocol {
    static var handler: ((URLRequest) throws -> (Int, Data))?
    static var seen: [URLRequest] = []
    static let lock = NSLock()
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        Self.lock.lock(); Self.seen.append(request); Self.lock.unlock()
        do {
            guard let h = Self.handler else { throw URLError(.badServerResponse) }
            let (code, data) = try h(request)
            let resp = HTTPURLResponse(url: request.url!, statusCode: code, httpVersion: "HTTP/1.1", headerFields: ["Content-Type": "application/json"])!
            client?.urlProtocol(self, didReceive: resp, cacheStoragePolicy: .notAllowed); client?.urlProtocol(self, didLoad: data); client?.urlProtocolDidFinishLoading(self)
        } catch { client?.urlProtocol(self, didFailWithError: error) }
    }
    override func stopLoading() {}
}

final class CalledFlag { var value = false }

final class NetworkTests: XCTestCase {
    private let base = URL(string: "https://test.oftly.invalid")!
    private struct Ping: Decodable { let someValue: Int }
    private struct Body: Encodable { let aField: String }

    override func setUp() {
        StubProtocol.handler = nil; StubProtocol.seen = []
        HTTPCookieStorage.shared.cookies(for: base)?.forEach { HTTPCookieStorage.shared.deleteCookie($0) }
    }
    private func client() -> APIClient { APIClient(baseURL: base, protocolClasses: [StubProtocol.self]) }
    private func setCSRF(_ v: String) {
        HTTPCookieStorage.shared.setCookie(HTTPCookie(properties: [.domain: base.host!, .path: "/", .name: "oftly_csrf", .value: v, .secure: "TRUE"])!)
    }

    func testGetDecodesSnakeCase() async throws {
        StubProtocol.handler = { _ in (200, Data(#"{"some_value": 7}"#.utf8)) }
        let p: Ping = try await client().get("/api/summary")
        XCTAssertEqual(p.someValue, 7)
        XCTAssertEqual(StubProtocol.seen.first?.httpMethod, "GET")
        XCTAssertNil(StubProtocol.seen.first?.value(forHTTPHeaderField: "X-CSRF-Token"), "GET must not send a CSRF header")
    }

    func testUnsafeMethodsSendTheCSRFTokenFromTheCookie() async throws {
        setCSRF("tok123")
        StubProtocol.handler = { _ in (200, Data("{}".utf8)) }
        let _: EmptyResponse = try await client().post("/api/faceoffs", body: Body(aField: "x"))
        XCTAssertEqual(StubProtocol.seen.first?.value(forHTTPHeaderField: "X-CSRF-Token"), "tok123")
        XCTAssertEqual(StubProtocol.seen.first?.httpMethod, "POST")
    }

    func testUnauthorisedOnNormalPathSignsOut() async {
        StubProtocol.handler = { _ in (401, Data(#"{"detail":"Not signed in"}"#.utf8)) }
        let c = client(); let exp = expectation(description: "unauthorised callback")
        c.onUnauthorised = { exp.fulfill() }
        do { let _: Ping = try await c.get("/api/summary"); XCTFail("should throw") } catch { guard case .unauthorised? = error as? APIError else { return XCTFail("wrong error \(error)") } }
        await fulfillment(of: [exp], timeout: 2)
    }

    func testWrongPasswordOnLoginDoesNotSignOut() async {
        StubProtocol.handler = { _ in (401, Data(#"{"detail":"Wrong email or password."}"#.utf8)) }
        let c = client(); let called = CalledFlag()
        c.onUnauthorised = { called.value = true }
        do { let _: EmptyResponse = try await c.post("/api/auth/login", body: Body(aField: "x")); XCTFail("should throw") } catch {}
        try? await Task.sleep(nanoseconds: 200_000_000)
        XCTAssertFalse(called.value, "a failed login is not an expired session")
    }

    func testGetRetriesServerErrorsThreeTimes() async {
        StubProtocol.handler = { _ in (500, Data(#"{"detail":"busy"}"#.utf8)) }
        do { let _: Ping = try await client().get("/api/summary"); XCTFail("should throw") }
        catch { guard case .server(let s, _)? = error as? APIError else { return XCTFail("wrong error \(error)") }; XCTAssertEqual(s, 500); XCTAssertTrue((error as! APIError).isTransient) }
        XCTAssertEqual(StubProtocol.seen.count, 3)
    }

    func testGatewayErrorsMeanServerStartingAndAreTransient() async {
        StubProtocol.handler = { _ in (503, Data("<html>Service waking up</html>".utf8)) }
        do { let _: Ping = try await client().get("/api/summary"); XCTFail("should throw") }
        catch { guard case .starting? = error as? APIError else { return XCTFail("wrong error \(error)") }; XCTAssertTrue((error as! APIError).isTransient) }
        XCTAssertEqual(StubProtocol.seen.count, 3)
    }

    func testHTMLHoldingPageWith200IsNotTreatedAsData() async {
        StubProtocol.handler = { _ in (200, Data("  <!doctype html><title>Loading</title>".utf8)) }
        do { let _: Ping = try await client().get("/api/summary"); XCTFail("should throw") }
        catch { guard case .starting? = error as? APIError else { return XCTFail("should be .starting, not a decode error: \(error)") } }
    }

    func testTimeoutIsSlowNotOffline() async {
        StubProtocol.handler = { _ in throw URLError(.timedOut) }
        do { let _: Ping = try await client().get("/api/summary"); XCTFail("should throw") }
        catch { guard case .slow? = error as? APIError else { return XCTFail("wrong error \(error)") }; XCTAssertTrue((error as! APIError).isTransient) }
    }

    func testUnauthorisedAndBadResponseAreNotTransient() {
        XCTAssertFalse(APIError.unauthorised.isTransient); XCTAssertFalse(APIError.badResponse.isTransient)
    }

    func testNonIdempotentPostIsNeverRetried() async {
        StubProtocol.handler = { _ in (500, Data("{}".utf8)) }
        do { let _: EmptyResponse = try await client().post("/api/faceoffs", body: Body(aField: "x")); XCTFail("should throw") } catch {}
        XCTAssertEqual(StubProtocol.seen.count, 1, "a POST that may have succeeded must not be repeated")
    }

    func testOfflineMapsToFriendlyError() async {
        StubProtocol.handler = { _ in throw URLError(.notConnectedToInternet) }
        do { let _: Ping = try await client().get("/api/summary"); XCTFail("should throw") }
        catch { guard case .offline? = error as? APIError else { return XCTFail("wrong error \(error)") } }
    }

    func testFastAPIValidationMessageIsShown() async {
        StubProtocol.handler = { _ in (422, Data(#"{"detail":[{"msg":"Name is required"}]}"#.utf8)) }
        do { let _: EmptyResponse = try await client().post("/api/faceoffs", body: Body(aField: "")); XCTFail("should throw") }
        catch { XCTAssertEqual((error as? APIError)?.errorDescription, "Name is required") }
    }

    func testUndecodableBodyIsBadResponseNotACrash() async {
        StubProtocol.handler = { _ in (200, Data("not json".utf8)) }
        do { let _: Ping = try await client().get("/api/summary"); XCTFail("should throw") }
        catch { guard case .badResponse? = error as? APIError else { return XCTFail("wrong error \(error)") } }
    }

    func testMissingBaseURLReportsNotConfigured() async {
        let c = APIClient(baseURL: nil, protocolClasses: [StubProtocol.self])
        do { let _: Ping = try await c.get("/api/summary"); XCTFail("should throw") }
        catch { guard case .notConfigured? = error as? APIError else { return XCTFail("wrong error \(error)") } }
        XCTAssertTrue(StubProtocol.seen.isEmpty)
    }
}
