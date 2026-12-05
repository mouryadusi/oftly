import XCTest
@testable import OFTLY

/// Exercises the real APIClient against a stub URLProtocol: no network, no server. Covers CSRF, 401 handling, retry rules, offline mapping and error text.
final class StubProtocol: URLProtocol {
    static var handler: ((URLRequest) throws -> (Int, Data))?
    static var seen: [URLRequest] = []
    /// Extra response headers for the next replies (for example X-OFTLY-Auth). Empty by default, so existing tests are unchanged.
    static var extraHeaders: [String: String] = [:]
    static let lock = NSLock()
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() {
        Self.lock.lock(); Self.seen.append(request); Self.lock.unlock()
        do {
            guard let h = Self.handler else { throw URLError(.badServerResponse) }
            let (code, data) = try h(request)
            let resp = HTTPURLResponse(url: request.url!, statusCode: code, httpVersion: "HTTP/1.1", headerFields: ["Content-Type": "application/json"].merging(Self.extraHeaders) { _, new in new })!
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
        StubProtocol.handler = nil; StubProtocol.seen = []; StubProtocol.extraHeaders = [:]; Diagnostics.shared.clear()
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

    // MARK: which 401s sign the person out

    func testA401TaggedSessionInvalidSignsOut() async {
        StubProtocol.extraHeaders = ["X-OFTLY-Auth": "session-invalid"]
        StubProtocol.handler = { _ in (401, Data(#"{"detail":"Please sign in."}"#.utf8)) }
        let c = client(); let exp = expectation(description: "signed out")
        c.onUnauthorised = { exp.fulfill() }
        do { let _: Ping = try await c.get("/api/insights"); XCTFail("should throw") } catch {}
        await fulfillment(of: [exp], timeout: 2)
    }

    func testARejected401DoesNotSignOutAndKeepsTheServersMessage() async {
        StubProtocol.extraHeaders = ["X-OFTLY-Auth": "rejected"]
        StubProtocol.handler = { _ in (401, Data(#"{"detail":"Apple sign-in could not be verified. Please try again."}"#.utf8)) }
        let c = client(); let called = CalledFlag()
        c.onUnauthorised = { called.value = true }
        do { let _: EmptyResponse = try await c.post("/api/auth/apple/link", body: Body(aField: "x")); XCTFail("should throw") }
        catch { guard case .server(let status, let message)? = error as? APIError else { return XCTFail("wrong error \(error)") }
                XCTAssertEqual(status, 401); XCTAssertTrue(message.contains("Apple sign-in")) }
        try? await Task.sleep(nanoseconds: 200_000_000)
        XCTAssertFalse(called.value, "a refused request is not an expired session")
    }

    func testServerErrorsAndTimeoutsNeverSignOut() async {
        let c = client(); let called = CalledFlag()
        c.onUnauthorised = { called.value = true }
        for code in [500, 502, 503, 504, 429] {
            StubProtocol.handler = { _ in (code, Data("{}".utf8)) }
            do { let _: Ping = try await c.post("/api/faceoffs", body: Body(aField: "x")); XCTFail("should throw") } catch {}
        }
        StubProtocol.handler = { _ in throw URLError(.timedOut) }
        do { let _: Ping = try await c.post("/api/faceoffs", body: Body(aField: "x")); XCTFail("should throw") } catch { XCTAssertEqual((error as? APIError)?.isTransient, true) }
        try? await Task.sleep(nanoseconds: 200_000_000)
        XCTAssertFalse(called.value)
    }

    func testConcurrentRequestsAllFailSafelyAndOnlyOneSignOutIsNeeded() async {
        StubProtocol.extraHeaders = ["X-OFTLY-Auth": "session-invalid"]
        StubProtocol.handler = { _ in (401, Data(#"{"detail":"Please sign in."}"#.utf8)) }
        let c = client()
        await withTaskGroup(of: Bool.self) { g in
            for _ in 0..<8 { g.addTask { do { let _: Ping = try await c.get("/api/insights"); return false } catch { return (error as? APIError).map { if case .unauthorised = $0 { return true } else { return false } } ?? false } } }
            var all = true; for await ok in g { all = all && ok }
            XCTAssertTrue(all)
        }
    }

    // MARK: diagnostics never keep identifiers or values

    func testDiagnosticsScrubQueryAndIdsAndNameTheFailingField() async {
        XCTAssertEqual(Diagnostics.scrub("/api/items/42/wear?date=2026-01-01&email=a@b.c"), "/api/items/:id/wear")
        StubProtocol.handler = { _ in (200, Data(#"{"some_value": "not a number"}"#.utf8)) }
        do { let _: Ping = try await client().get("/api/insights?private=secret"); XCTFail("should throw") } catch { XCTAssertEqual((error as? APIError)?.errorDescription, APIError.badResponse.errorDescription) }
        let report = Diagnostics.shared.report
        XCTAssertTrue(report.contains("/api/insights") && (report.contains("someValue") || report.contains("some_value")), report)
        XCTAssertFalse(report.contains("secret") || report.contains("not a number"), "no values in the report")
    }
}
