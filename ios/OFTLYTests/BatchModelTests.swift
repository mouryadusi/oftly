import XCTest
import UIKit
@testable import OFTLY

@MainActor
final class BatchModelTests: XCTestCase {
    private let decoder: JSONDecoder = { let d = JSONDecoder(); d.keyDecodingStrategy = .convertFromSnakeCase; return d }()

    private func image(_ side: CGFloat = 200) -> UIImage {
        UIGraphicsImageRenderer(size: CGSize(width: side, height: side)).image { c in UIColor.systemTeal.setFill(); c.fill(CGRect(x: 0, y: 0, width: side, height: side)) }
    }

    func testPhotoLimitIsEnforcedBeforeUpload() {
        let m = BatchModel()
        for _ in 0..<(BatchModel.maxPhotos + 3) { m.add(image()) }
        XCTAssertEqual(m.photos.count, BatchModel.maxPhotos)
        XCTAssertNotNil(m.error)
    }

    func testRemovingAPhotoAndStartOverResetEverything() {
        let m = BatchModel(); m.add(image()); m.add(image())
        m.remove(m.photos[0]); XCTAssertEqual(m.photos.count, 1)
        m.reset(); XCTAssertTrue(m.photos.isEmpty); XCTAssertEqual(m.stage, .select); XCTAssertTrue(m.drafts.isEmpty)
    }

    func testBatchJobDecodesGroupsAndStagedItems() throws {
        let json = #"""
        {"job_id":"abc","status":"done","total":1,"done":1,"outfits":2,"garments":2,"confirmed":0,
         "photos":[{"index":0,"filename":"a.jpg","status":"done","message":"","remaining":2,
           "items":[{"status":"staged","name":"White shirt","category":"shirts","group":"top","group_label":"TOPS","image_url":"/media/a.png","confidence":0.9,"uncertain":[],"reason":"","stage_token":"t1","primary_color":"white","box":[0.1,0.1,0.4,0.5]},
                    {"status":"staged","name":"Blue jeans","category":"pants","group":"pants","group_label":"PANTS","image_url":"/media/b.png","confidence":0.5,"uncertain":["category"],"reason":"","stage_token":"t2","primary_color":"blue","box":[0.6,0.1,0.9,0.9]}],
           "outfits":[{"index":0,"items":[0]},{"index":1,"items":[1]}]}]}
        """#
        let j = try decoder.decode(BatchJob.self, from: Data(json.utf8))
        XCTAssertTrue(j.finished); XCTAssertEqual(j.photos[0].outfits?.count, 2)
        let drafts = j.photos[0].items.compactMap(ExtractDraft.init)
        XCTAssertEqual(drafts.map(\.token), ["t1", "t2"]); XCTAssertEqual(drafts[1].confidence, 0.5)
    }

    func testSelectAllDeselectAllAndSettledItemsAreNotResubmitted() throws {
        let m = BatchModel()
        let j = try decoder.decode(BatchJob.self, from: Data(#"{"job_id":"j","status":"done","total":1,"done":1,"outfits":1,"garments":2,"confirmed":0,"photos":[{"index":0,"status":"done","items":[{"status":"staged","name":"A","category":"shirts","stage_token":"t1"},{"status":"staged","name":"B","category":"pants","stage_token":"t2"}]}]}"#.utf8))
        m.drafts = j.photos[0].items.compactMap(ExtractDraft.init)
        XCTAssertEqual(m.included.count, 2)
        m.setAll(false); XCTAssertEqual(m.included.count, 0)
        m.setAll(true); XCTAssertEqual(m.included.count, 2)
        let saved = try decoder.decode(ConfirmOutcome.self, from: Data(#"{"token":"t1","status":"already_saved","item":{"id":5,"name":"A","category":"shirts"}}"#.utf8))
        m.outcome["t1"] = saved
        XCTAssertTrue(m.isSettled("t1")); XCTAssertEqual(m.included.map(\.token), ["t2"], "an item already added is never sent again")
        m.setAll(false); XCTAssertTrue(m.drafts.first { $0.token == "t1" }!.included, "settled items are left alone")
    }

    func testBatchConfirmBodyEncodesSnakeCase() throws {
        let enc = JSONEncoder(); enc.keyEncodingStrategy = .convertToSnakeCase
        let s = String(decoding: try enc.encode(BatchConfirmBody(items: [ConfirmEntry(token: "t", name: "n", category: "c", primaryColor: "red")], allowDuplicates: true)), as: UTF8.self)
        XCTAssertTrue(s.contains("\"allow_duplicates\":true") && s.contains("\"primary_color\":\"red\""))
    }

    func testFailedTokensAreExactlyTheOnesThatFailed() throws {
        let m = BatchModel()
        let j = try decoder.decode(BatchJob.self, from: Data(#"{"job_id":"j","status":"done","total":1,"done":1,"outfits":1,"garments":2,"confirmed":0,"photos":[{"index":0,"status":"done","items":[{"status":"staged","name":"A","category":"shirts","stage_token":"t1"},{"status":"staged","name":"B","category":"pants","stage_token":"t2"}]}]}"#.utf8))
        m.drafts = j.photos[0].items.compactMap(ExtractDraft.init)
        m.outcome["t2"] = try decoder.decode(ConfirmOutcome.self, from: Data(#"{"token":"t2","status":"failed","reason":"Not saved"}"#.utf8))
        XCTAssertEqual(m.failedTokens, ["t2"])
    }

    func testUncertainCategoryBlocksAddingUntilTheDecisionIsMade() throws {
        let json = #"""
        {"status":"staged","name":"Blue shirt","category":"jeans_shorts","confidence":0.55,"uncertain":[],"reason":"","stage_token":"t9","primary_color":"blue",
         "alternatives":[{"category":"shirts","confidence":null,"source":"position"}],"needs_confirmation":true,"confirm_reason":"It sits above a top."}
        """#
        let it = try decoder.decode(ExtractItem.self, from: Data(json.utf8))
        let d = try XCTUnwrap(ExtractDraft(it))
        XCTAssertTrue(d.needsCheck); XCTAssertEqual(d.alternatives.first?.category, "shirts")
        let m = BatchModel(); m.drafts = [d]
        XCTAssertTrue(m.included.isEmpty); XCTAssertEqual(m.needCheck.count, 1)       // never added silently
        m.confirmCategory(token: "t9", as: "shirts")
        XCTAssertEqual(m.included.first?.category, "shirts"); XCTAssertTrue(m.needCheck.isEmpty)
    }

    func testAutoAddedItemsAreCountedForUndo() throws {
        let json = #"""
        {"job_id":"j1","status":"done","total":1,"done":1,"outfits":1,"garments":1,"confirmed":1,"photos":[],"auto_add_enabled":true,"auto_added":[7,9]}
        """#
        let job = try decoder.decode(BatchJob.self, from: Data(json.utf8))
        let m = BatchModel(); m.job = job
        XCTAssertEqual(m.addedIDs, [7, 9])
    }

    func testOlderServersWithoutAutoAddFieldsStillDecode() throws {
        let json = #"{"job_id":"j1","status":"running","total":2,"done":0,"outfits":0,"garments":0,"confirmed":0,"photos":[]}"#
        let job = try decoder.decode(BatchJob.self, from: Data(json.utf8))
        XCTAssertNil(job.autoAdded); XCTAssertNotEqual(job.autoAddEnabled, true)
    }
}
