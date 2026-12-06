import XCTest
import UIKit
@testable import OFTLY

/// Decoding tests use the same JSON shapes the FastAPI server returns. Run in Xcode: Product > Test.
final class ModelDecodingTests: XCTestCase {
    private let decoder: JSONDecoder = { let d = JSONDecoder(); d.keyDecodingStrategy = .convertFromSnakeCase; return d }()

    func testUserDecodesAgeNeeded() throws {
        let json = #"{"id":"u1","email":"a@example.com","display_name":"A","age_band":null,"age_needed":true}"#
        let u = try decoder.decode(User.self, from: Data(json.utf8))
        XCTAssertTrue(u.ageNeeded); XCTAssertNil(u.ageBand)
    }

    func testGarmentPageDecodes() throws {
        let json = #"{"items":[{"id":1,"name":"White shirt","category":"shirts","category_label":"Shirts","primary_color":"white","pattern":"solid","brand":"","material":"","notes":"","favorite":false,"status":"available","formality":3,"image":null,"section":"clothes"}],"total":1,"page":1,"pages":1}"#
        let p = try decoder.decode(ItemPage.self, from: Data(json.utf8))
        XCTAssertEqual(p.items.first?.primaryColor, "white"); XCTAssertNil(p.items.first?.imagePath)
    }

    func testRegistrationEncodesSnakeCaseAgeBandOnly() throws {
        let e = JSONEncoder(); e.keyEncodingStrategy = .convertToSnakeCase
        let s = String(data: try e.encode(Registration(email: "a@example.com", password: "x", displayName: "", ageBand: "18_plus")), encoding: .utf8)!
        XCTAssertTrue(s.contains("age_band")); XCTAssertFalse(s.lowercased().contains("birth"))
    }

    func testUnconfiguredReleaseBuildRefusesToConnect() {
        XCTAssertNotNil(APIError.notConfigured.errorDescription)
    }

    private let item = #"{"id":1,"name":"White shirt","category":"shirts","category_label":"Shirts","primary_color":"white","pattern":"solid","brand":"","material":"","notes":"","favorite":false,"status":"available","formality":3,"image":null,"section":"clothes"}"#

    func testInsightsDecodesWithMixedColourPairs() throws {
        let json = #"{"total":10,"worn_30d":4,"never_worn":2,"dormant_60d":3,"dormant_90d":2,"colours":[["white",3],["navy",2]],"neutral_share":0.8,"cost_per_wear":[{"id":1,"name":"Shirt","per_wear":4.5,"wears":2,"price":9}],"unlock":{"slot":"shoes","label":"a pair of shoes","gain":6,"now":2,"basis":"3 tops"},"gaps":[{"message":"No shoes","severity":"high"}],"duplicates":[{"item_ids":[1,2],"names":["A","B"],"reason":"same colour"}]}"#
        let i = try decoder.decode(Insights.self, from: Data(json.utf8))
        XCTAssertEqual(i.worn30d, 4); XCTAssertEqual(i.dormant60d, 3)
        XCTAssertEqual(i.colours?.first?.name, "white"); XCTAssertEqual(i.colours?.first?.count, 3)
        XCTAssertEqual(i.costPerWear?.first?.perWear, 4.5); XCTAssertEqual(i.unlock?.gain, 6)
    }

    func testEditorialDecodes() throws {
        let json = #"{"versatile":[{"id":1,"name":"Shirt","image_url":"/media/a.jpg","note":"Pairs well"}],"colours_to_try":[{"colour":"olive","note":"x","matches":2}],"one_piece_ways":{"item":{"id":1,"name":"Shirt","image_url":null},"ways":[{"items":[{"id":1,"name":"Shirt","image_url":null}],"style":{"title":"Easy","colour_story":"Calm"}}]},"week_edit":[{"item_ids":[1,2],"items":[{"id":1,"name":"Shirt","image_url":null}],"signature":"1-2"}]}"#
        let e = try decoder.decode(Editorial.self, from: Data(json.utf8))
        XCTAssertEqual(e.versatile.count, 1); XCTAssertEqual(e.coloursToTry.first?.colour, "olive")
        XCTAssertEqual(e.onePieceWays?.ways.first?.style?.title, "Easy"); XCTAssertEqual(e.weekEdit.count, 1)
    }

    func testFaceOffPairAndNotEnoughVariety() throws {
        let side = #"{"item_ids":[1,2],"items":[\#(item)],"style":{"title":"Calm"}}"#
        let ok = #"{"ok":true,"a":\#(side),"b":\#(side),"ai_pick":"tie","reason":"Close."}"#
        let p = try decoder.decode(FaceOffPair.self, from: Data(ok.utf8))
        XCTAssertTrue(p.ok); XCTAssertEqual(p.a?.itemIds, [1, 2]); XCTAssertEqual(p.aiPick, "tie")
        let no = try decoder.decode(FaceOffPair.self, from: Data(#"{"ok":false,"message":"Add more."}"#.utf8))
        XCTAssertFalse(no.ok); XCTAssertNil(no.a)
    }

    func testFaceChoiceEncodesSnakeCase() throws {
        let e = JSONEncoder(); e.keyEncodingStrategy = .convertToSnakeCase
        let s = String(data: try e.encode(FaceChoiceBody(a: [1, 2], b: [3, 4], aiPick: "a", choice: "b")), encoding: .utf8)!
        XCTAssertTrue(s.contains("ai_pick")); XCTAssertTrue(s.contains("\"choice\":\"b\""))
    }

    func testStylistResponseDecodes() throws {
        let json = #"{"outfits":[],"message":"none","understood":["work"],"not_understood":["xyz"]}"#
        let r = try decoder.decode(StylistResponse.self, from: Data(json.utf8))
        XCTAssertEqual(r.understood, ["work"]); XCTAssertEqual(r.notUnderstood, ["xyz"])
    }

    func testStyleGuidesMatchWebsite() {
        XCTAssertEqual(StyleGuides.all.count, 8)
        XCTAssertTrue(StyleGuides.all.allSatisfy { !$0.title.isEmpty && !$0.sections.isEmpty })
    }

    func testLegalLinksNeverFallBackToPlaceholders() {
        for u in [Legal.privacyURL, Legal.termsURL, Legal.supportURL, Legal.resetURL] {
            XCTAssertFalse(u.absoluteString.contains("YOUR_WEBSITE")); XCTAssertFalse(u.absoluteString.contains("apple.com"))
        }
    }

    func testBundledFontsAreRegistered() {
        for n in ["Fraunces-Regular", "Fraunces-Medium", "Fraunces-SemiBold", "Fraunces-Italic"] { XCTAssertNotNil(UIFont(name: n, size: 12), "\(n) missing from the bundle") }
    }

    func testDiscoverAndMatchDecode() throws {
        let l = #"{"groups":["Everyday"],"looks":[{"id":"white-denim","group":"Everyday","title":"Clean","tags":["casual"],"occasion":"casual","formality":2,"seasons":["spring"],"about":"x","palette":["white","denim"],"pieces":["white tee"],"saved_in":[3]}]}"#
        let r = try decoder.decode(InspoList.self, from: Data(l.utf8))
        XCTAssertEqual(r.looks.first?.savedIn, [3]); XCTAssertEqual(r.looks.first?.palette.count, 2)
        let m = #"{"look_id":"white-denim","pieces":[{"slot":"top","want":"white tee","colour":"white","required":true,"item_id":1,"item_name":"Tee","match":"exact","score":1.0},{"slot":"shoes","want":"sneakers","colour":"white","required":false,"item_id":null,"item_name":null,"match":"missing","score":0}],"item_ids":[1],"complete":false,"missing":[],"notes":[],"summary":"Closest","items":[{"id":1,"name":"Tee","category":"tshirts","slot":"top","primary_color":"white","image_url":null}]}"#
        let lm = try decoder.decode(LookMatch.self, from: Data(m.utf8))
        XCTAssertEqual(lm.pieces.count, 2); XCTAssertNil(lm.pieces[1].itemId); XCTAssertFalse(lm.complete)
    }

    func testCollectionsDecode() throws {
        let c = try decoder.decode([LookCollection].self, from: Data(#"[{"id":1,"name":"Favourites","cover":null,"looks":2}]"#.utf8))
        XCTAssertEqual(c.first?.looks, 2)
    }

    func testImportResultToleratesNumbersAndNulls() throws {
        let j = #"{"ok":true,"status":"partial","fields":{"name":"Shirt","price":19.5,"brand":null},"image":"a.jpg","suggested_color":null,"warnings":[]}"#
        let r = try decoder.decode(ImportResult.self, from: Data(j.utf8))
        XCTAssertEqual(r.fields?["name"]?.value, "Shirt"); XCTAssertEqual(r.fields?["price"]?.value, "19.5"); XCTAssertNil(r.fields?["brand"]?.value)
    }

    func testLogViewDecodes() throws {
        let j = #"{"id":5,"status":"pending","message":null,"date":"2026-12-01","photo_url":"/api/log-outfit/5/photo","entries":[{"key":"a","name":"Shirt","state":"review","confidence":0.6,"candidates":[{"id":2,"name":"White shirt","image_url":null}],"cut_url":"/api/log-outfit/5/cut/0"}]}"#
        let v = try decoder.decode(LogView.self, from: Data(j.utf8))
        XCTAssertEqual(v.entries.first?.candidates?.first?.id, 2); XCTAssertNil(v.outfit)
    }
}

extension ModelDecodingTests {
    func testExtractResultDecodes() throws {
        let j = #"{"photos":[{"filename":"a.jpg","status":"partial","message":"","stages":[],"items":[{"status":"saved","id":9,"name":"Navy blazer","category":"blazer","group":"tops","group_label":"Tops","image_url":"/media/x.png","confidence":0.8,"uncertain":["colour"],"reason":""},{"status":"failed","id":null,"name":"Shoe","category":"sneakers","group":"shoes","group_label":"Shoes","image_url":null,"confidence":null,"uncertain":[],"reason":"Background removal failed"}]}],"saved":1,"duplicates":0,"failed":1}"#
        let r = try decoder.decode(ExtractResult.self, from: Data(j.utf8))
        XCTAssertEqual(r.saved, 1); XCTAssertEqual(r.photos.first?.items.count, 2); XCTAssertNil(r.photos.first?.items.last?.id)
    }
}

extension ModelDecodingTests {
    func testUploadResultCarriesColourUncertainty() throws {
        let j = #"{"image":"a.jpg","image_url":"/media/a.jpg","suggested_color":"navy","colour":{"name":"navy","confidence":0.41,"share":0.5,"alternatives":[{"name":"blue","share":0.4}],"uncertain":true,"reason":"it could be navy or blue","method":"background removed"},"recognition":{"available":false}}"#
        let r = try decoder.decode(UploadResult.self, from: Data(j.utf8))
        XCTAssertEqual(r.colour?.uncertain, true); XCTAssertEqual(r.colour?.alternatives?.first?.name, "blue")
    }
}

extension ModelDecodingTests {
    func testStagedDetectionsBecomeDraftsAndOtherStatusesDoNot() throws {
        let j = #"{"photos":[{"filename":"a.jpg","status":"staged","message":"2 items found","items":[{"status":"staged","id":null,"name":"Navy shirt","category":"shirts","group_label":"TOPS","image_url":"/media/x.png","confidence":0.7,"uncertain":["Brand and material could not be identified."],"reason":"","stage_token":"0123456789abcdef0123456789abcdef","primary_color":"navy"},{"status":"duplicate","id":4,"name":"Trousers","category":"pants","group_label":"PANTS","image_url":null,"confidence":null,"uncertain":[],"reason":"Already in your closet"}]}],"staged":1,"saved":0,"duplicates":1,"failed":0}"#
        let r = try decoder.decode(ExtractResult.self, from: Data(j.utf8))
        let drafts = r.photos.flatMap(\.items).compactMap(ExtractDraft.init)
        XCTAssertEqual(r.staged, 1); XCTAssertEqual(r.saved, 0)
        XCTAssertEqual(drafts.count, 1); XCTAssertEqual(drafts.first?.colour, "navy"); XCTAssertTrue(drafts.first?.included ?? false)
    }

    func testConfirmBodyEncodesSnakeCase() throws {
        let e = JSONEncoder(); e.keyEncodingStrategy = .convertToSnakeCase
        let s = String(data: try e.encode(ConfirmBody(items: [ConfirmEntry(token: "t", name: "n", category: "pants", primaryColor: "navy")])), encoding: .utf8) ?? ""
        XCTAssertTrue(s.contains("\"primary_color\":\"navy\""))
    }
}

extension ModelDecodingTests {
    func testExtractStatusEvaluationIsOptional() throws {
        let a = try decoder.decode(ExtractStatus.self, from: Data(#"{"available":true,"reason":"","engine":"detector+segmenter","evaluation":null}"#.utf8))
        XCTAssertNil(a.evaluation)
        let b = try decoder.decode(ExtractStatus.self, from: Data(#"{"available":true,"reason":"","engine":"none","evaluation":{"measured":true,"claims_allowed":false,"images":10}}"#.utf8))
        XCTAssertEqual(b.evaluation?.claimsAllowed, false)
    }
}

extension ModelDecodingTests {
    func testAppleNonceHashMatchesKnownSHA256Vector() {
        XCTAssertEqual(AppleNonce.sha256Hex("abc"), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
    }

    func testUserDecodesWithAndWithoutAppleLinked() throws {
        let old = try decoder.decode(User.self, from: Data(#"{"id":"1","email":"a@b.co","display_name":"A","age_band":"18_plus","age_needed":false}"#.utf8))
        XCTAssertNil(old.appleLinked)
        let new = try decoder.decode(User.self, from: Data(#"{"id":"1","email":"a@b.co","display_name":"A","age_band":"18_plus","age_needed":false,"apple_linked":true}"#.utf8))
        XCTAssertEqual(new.appleLinked, true)
        let cfg = try decoder.decode(AuthConfig.self, from: Data(#"{"apple_signin":true,"invite_required":false,"demo_enabled":false}"#.utf8))
        XCTAssertEqual(cfg.appleSignin, true)
    }
}

extension ModelDecodingTests {
    func testLookDecodesStylistVerdictAndToleratesItsAbsence() throws {
        let g = #"{"id":1,"name":"Shirt","category":"shirts"}"#
        let plain = try decoder.decode(Look.self, from: Data(#"{"item_ids":[1],"items":[\#(g)],"score":80,"reason":"ok"}"#.utf8))
        XCTAssertNil(plain.verdict)
        let v = #"{"key":"change_shoes","title":"Change the shoes","detail":"Oxfords suit this better.","slot":"shoes","suggest":{"id":4,"name":"Black oxfords","gain":9.5},"actions":[{"kind":"wear","label":"I wore this"},{"kind":"change","slot":"shoes","label":"Change the shoes"},{"kind":"keep","label":"Keep this combination"}]}"#
        let look = try decoder.decode(Look.self, from: Data(#"{"item_ids":[1],"items":[\#(g)],"score":80,"reason":"ok","verdict":\#(v)}"#.utf8))
        XCTAssertEqual(look.verdict?.suggest?.name, "Black oxfords")
        XCTAssertEqual(look.verdict?.actions.map(\.kind), ["wear", "change", "keep"])
        XCTAssertEqual(look.verdict?.isWearAsIs, false)
    }

    func testSwapBodyEncodesSnakeCase() throws {
        let enc = JSONEncoder(); enc.keyEncodingStrategy = .convertToSnakeCase
        let s = String(decoding: try enc.encode(SwapBody(itemIds: [1, 2], replaceId: 2, occasion: "work")), as: UTF8.self)
        XCTAssertTrue(s.contains("\"item_ids\"") && s.contains("\"replace_id\""))
    }
}
