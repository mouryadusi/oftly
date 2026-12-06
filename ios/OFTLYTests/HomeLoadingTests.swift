import XCTest
@testable import OFTLY

/// The Home page must never show "That didn't load" because of a missing extra, a cancelled request, a slow older answer or one failed module.
@MainActor
final class HomeLoadingTests: XCTestCase {
    private let decoder: JSONDecoder = { let d = JSONDecoder(); d.keyDecodingStrategy = .convertFromSnakeCase; return d }()

    // MARK: tolerant decoding (missing optional fields, empty wardrobe, version skew)

    func testInsightsDecodesFromAnEmptyObjectAndFromAnOlderServer() throws {
        let empty = try decoder.decode(Insights.self, from: Data("{}".utf8))
        XCTAssertEqual(empty.total, 0); XCTAssertEqual(empty.worn30d, 0); XCTAssertEqual(empty.colours?.count, 0)
        let older = try decoder.decode(Insights.self, from: Data(#"{"total":4,"never_worn":2,"colours":[["white",2],["navy","x"]],"gaps":[{"message":"No shoes"},{"nope":1}]}"#.utf8))
        XCTAssertEqual(older.total, 4); XCTAssertEqual(older.neverWorn, 2); XCTAssertEqual(older.dormant60d, 0)
        XCTAssertEqual(older.colours?.count, 1, "a malformed colour pair is dropped, not fatal")
        XCTAssertEqual(older.gaps?.count, 1)
    }

    func testInsightsKeepsServerKeysWithDigits() throws {
        let i = try decoder.decode(Insights.self, from: Data(#"{"total":9,"worn_30d":3,"dormant_60d":5,"never_worn":1}"#.utf8))
        XCTAssertEqual(i.worn30d, 3); XCTAssertEqual(i.dormant60d, 5)
    }

    func testEditorialSurvivesNullsAndBadElements() throws {
        let e = try decoder.decode(Editorial.self, from: Data(#"{"versatile":null,"colours_to_try":[{"colour":"olive","note":"n"},{"colour":5}],"week_edit":"oops"}"#.utf8))
        XCTAssertTrue(e.versatile.isEmpty); XCTAssertEqual(e.coloursToTry.count, 1); XCTAssertTrue(e.weekEdit.isEmpty); XCTAssertNil(e.onePieceWays)
    }

    func testLooksResponseSkipsOneBrokenOutfitAndAMalformedForecast() throws {
        let g = #"{"id":1,"name":"Shirt","category":"shirts"}"#
        let json = #"{"outfits":[{"item_ids":[1],"items":[\#(g)]},{"item_ids":[2],"items":[]},"junk"],"weather":{"temp_c":"hot"}}"#
        let r = try decoder.decode(LooksResponse.self, from: Data(json.utf8))
        XCTAssertEqual(r.outfits.count, 1); XCTAssertEqual(r.outfits[0].score, 0); XCTAssertEqual(r.outfits[0].reason, "")
        XCTAssertNil(r.weather)
        XCTAssertEqual(try decoder.decode(LooksResponse.self, from: Data("{}".utf8)).outfits.count, 0, "empty wardrobe: no outfits, still a valid answer")
    }

    // MARK: Section: newest wins, cancellation is silent, failure keeps the last value, retry re-runs

    private struct Boom: LocalizedError { var errorDescription: String? { "boom" } }

    func testLoaderLoadsAndRetryReallyRetries() async {
        var calls = 0
        let s = Loader<Int>("t") { calls += 1; if calls == 1 { throw APIError.starting }; return 42 }
        await s.load()
        XCTAssertNil(s.value); XCTAssertEqual(s.failure?.transient, true)
        await s.load()
        XCTAssertEqual(s.value, 42); XCTAssertNil(s.failure); XCTAssertEqual(calls, 2)
    }

    func testAFailedRefreshKeepsTheLastGoodValue() async {
        var n = 0
        let s = Loader<String>("t") { n += 1; if n == 2 { throw APIError.offline }; return "ok" }
        await s.load(); await s.load()
        XCTAssertEqual(s.value, "ok"); XCTAssertNotNil(s.failure)
        await s.load()
        XCTAssertNil(s.failure)
    }

    func testCancellationIsNotAFailure() async {
        let a = Loader<Int>("t") { throw CancellationError() }
        await a.load(); XCTAssertNil(a.failure)
        let b = Loader<Int>("t") { throw URLError(.cancelled) }
        await b.load(); XCTAssertNil(b.failure)
    }

    func testAnOlderSlowAnswerNeverOverwritesANewerOne() async {
        var order = 0
        let s = Loader<String>("t") {
            order += 1
            if order == 1 { try await Task.sleep(nanoseconds: 300_000_000); return "old" }
            return "new"
        }
        async let slow: Void = s.load()
        try? await Task.sleep(nanoseconds: 50_000_000)
        await s.load()
        await slow
        XCTAssertEqual(s.value, "new")
    }

    func testASessionLossShowsNoSectionNoticeOfItsOwn() {
        XCTAssertTrue(SectionFailure(APIError.unauthorised).needsSignIn)
        XCTAssertFalse(SectionFailure(APIError.slow).needsSignIn)
        XCTAssertTrue(SectionFailure(APIError.slow).transient)
        XCTAssertFalse(SectionFailure(APIError.badResponse).transient)
    }

    func testIndependentSectionsFailIndependently() async {
        let good = Loader<Int>("a") { 1 }
        let bad = Loader<Int>("b") { throw APIError.badResponse }
        async let x: Void = good.load(); async let y: Void = bad.load(); _ = await (x, y)
        XCTAssertEqual(good.value, 1); XCTAssertNil(good.failure)
        XCTAssertNil(bad.value); XCTAssertNotNil(bad.failure)
    }
}
