import XCTest
@testable import OFTLY

final class AccessibilityTests: XCTestCase {
    func testDefaultsWhenNoPresets() {
        XCTAssertEqual(A11yCatalog.merge([]), A11yCatalog.defaults)
    }

    func testPresetIdsAreUniqueAndKeysKnown() {
        let ids = A11yCatalog.presets.map(\.id)
        XCTAssertEqual(ids.count, Set(ids).count)
        for p in A11yCatalog.presets { for k in p.settings.keys { XCTAssertNotNil(A11yCatalog.defaults[k], "unknown key \(k) in \(p.id)") } }
    }

    func testColourVisionPresetsExist() {
        for id in ["protan", "deutan", "tritan", "achroma"] {
            let m = A11yCatalog.merge([id]); XCTAssertEqual(m["cvd"], id)
        }
    }

    func testMergeTakesLargerTextAndStrongerContrast() {
        let m = A11yCatalog.merge(["presbyopia", "low-vision"])
        XCTAssertEqual(m["text"], "150"); XCTAssertEqual(m["contrast"], "max")
    }

    func testMergeIsOrderIndependentForRankedAndNumeric() {
        let a = A11yCatalog.merge(["tremor", "arthritis"]); let b = A11yCatalog.merge(["arthritis", "tremor"])
        XCTAssertEqual(a["targets"], "xl"); XCTAssertEqual(b["targets"], "xl")
    }

    @MainActor func testStoreTemporaryPresetExpiresAndRestores() {
        let s = A11yStore.shared; s.resetAll()
        s.toggle("night", for: 60)
        XCTAssertTrue(s.isActive("night")); XCTAssertNotNil(s.until)
        XCTAssertTrue(s.expireIfNeeded(now: Date().addingTimeInterval(120)))
        XCTAssertFalse(s.isActive("night")); XCTAssertNil(s.until)
        s.resetAll()
    }

    @MainActor func testResetClearsOverrides() {
        let s = A11yStore.shared; s.resetAll()
        s.setOverride("text", "175"); XCTAssertEqual(s.value("text"), "175")
        s.resetAll(); XCTAssertEqual(s.value("text"), "100")
    }
}
