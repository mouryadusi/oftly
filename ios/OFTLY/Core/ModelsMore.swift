import Foundation

/// Responses for the screens that mirror the website's Today, Face-Off, Refresh and Ask pages. Fields the server may omit are optional,
/// so a missing optional module never stops a screen from loading.

struct ColourShare: Decodable, Identifiable {
    var id: String { name }
    let name: String; let count: Int
    init(from decoder: Decoder) throws {
        var c = try decoder.unkeyedContainer()
        name = try c.decode(String.self); count = try c.decode(Int.self)
    }
}
struct CostPerWear: Decodable, Identifiable { let id: Int; let name: String; let perWear: Double }
struct InsightGap: Decodable, Identifiable { var id: String { message }; let message: String; let severity: String? }
struct InsightDuplicate: Decodable, Identifiable { var id: String { itemIds.map(String.init).joined(separator: "-") }; let itemIds: [Int]; let names: [String]?; let reason: String? }
struct InsightUnlock: Decodable { let label: String; let gain: Int; let basis: String?; let slot: String? }
struct Insights: Decodable {
    let total: Int
    let worn30d: Int
    let neverWorn: Int
    let dormant60d: Int
    let dormant90d: Int?
    let colours: [ColourShare]?
    let neutralShare: Double?
    let costPerWear: [CostPerWear]?
    let unlock: InsightUnlock?
    let gaps: [InsightGap]?
    let duplicates: [InsightDuplicate]?

    private enum K: String, CodingKey { case total, worn30d, neverWorn, dormant60d, dormant90d, colours, neutralShare, costPerWear, unlock, gaps, duplicates }
    /// Tolerant: every field is optional on the wire. A server that is a version behind (or a null) shows zeros and hides that module instead of failing Home.
    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: K.self)
        total = c.soft(.total) ?? 0; worn30d = c.soft(.worn30d) ?? 0; neverWorn = c.soft(.neverWorn) ?? 0; dormant60d = c.soft(.dormant60d) ?? 0
        dormant90d = c.soft(.dormant90d); neutralShare = c.soft(.neutralShare); unlock = c.soft(.unlock)
        colours = c.softList(.colours); costPerWear = c.softList(.costPerWear); gaps = c.softList(.gaps); duplicates = c.softList(.duplicates)
    }
}

struct VersatilePiece: Decodable, Identifiable { let id: Int; let name: String; let imageUrl: String?; let note: String }
struct ColourToTry: Decodable, Identifiable { var id: String { colour }; let colour: String; let note: String }
struct EditorialItem: Decodable, Identifiable { let id: Int; let name: String; let imageUrl: String? }
struct EditorialStyle: Decodable { let title: String?; let colourStory: String? }
struct EditorialWay: Decodable, Identifiable { var id: String { (style?.title ?? "") + items.map { String($0.id) }.joined() }; let items: [EditorialItem]; let style: EditorialStyle? }
struct OnePieceWays: Decodable { let item: EditorialItem; let ways: [EditorialWay] }
struct WeekEditOutfit: Decodable, Identifiable { var id: String { items.map { String($0.id) }.joined(separator: "-") }; let items: [EditorialItem] }
struct Editorial: Decodable {
    let versatile: [VersatilePiece]
    let coloursToTry: [ColourToTry]
    let onePieceWays: OnePieceWays?
    let weekEdit: [WeekEditOutfit]

    private enum K: String, CodingKey { case versatile, coloursToTry, onePieceWays, weekEdit }
    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: K.self)
        versatile = c.softList(.versatile); coloursToTry = c.softList(.coloursToTry); onePieceWays = c.soft(.onePieceWays); weekEdit = c.softList(.weekEdit)
    }
}

struct StylistResponse: Decodable { let outfits: [Look]; let message: String?; let understood: [String]?; let notUnderstood: [String]? }
struct StylistBody: Encodable { let text: String }

struct FaceSide: Decodable { let itemIds: [Int]; let items: [Garment]; let style: StyleInfo? }
struct FaceOffPair: Decodable { let ok: Bool; let message: String?; let a: FaceSide?; let b: FaceSide?; let aiPick: String?; let reason: String? }
struct FaceChoiceBody: Encodable { let a: [Int]; let b: [Int]; let aiPick: String; let choice: String }
struct FaceOffPast: Decodable, Identifiable { let id: Int; let choice: String; let aiPick: String; let createdAt: String? }

struct ProfilePrefs: Decodable {
    let city: String?; let useWeather: Bool?
    let preferredName: String?; let bodyType: String?; let clothingSize: String?; let shoeSize: String?
    let preferredStyles: [String]?; let favoriteColors: [String]?; let silhouettes: [String]?
}
struct ProfilePrefsPatch: Encodable {
    var city: String?; var useWeather: Bool?
    var preferredName: String?; var bodyType: String?; var clothingSize: String?; var shoeSize: String?
    var preferredStyles: [String]?; var favoriteColors: [String]?
}
struct Summary: Decodable { let total: Int }

// MARK: Discover and collections
struct InspoLook: Decodable, Identifiable, Hashable {
    let id: String; let group: String; let title: String; let tags: [String]; let occasion: String
    let about: String; let palette: [String]; let pieces: [String]; let savedIn: [Int]?
}
struct InspoList: Decodable { let groups: [String]?; let looks: [InspoLook] }
struct MatchPiece: Decodable, Identifiable { var id: String { slot + want }; let slot: String; let want: String; let required: Bool; let itemId: Int?; let itemName: String?; let match: String }
struct MatchItem: Decodable { let id: Int; let name: String; let imageUrl: String? }
struct LookMatch: Decodable { let pieces: [MatchPiece]; let itemIds: [Int]; let complete: Bool; let notes: [String]?; let summary: String; let items: [MatchItem] }
struct LookCollection: Decodable, Identifiable, Hashable { let id: Int; let name: String; let cover: String?; let looks: Int? }
struct CollectionDetail: Decodable { let id: Int; let name: String; let cover: String?; let looks: [InspoLook] }
struct CollectionName: Encodable { let name: String }
struct CollectionCover: Encodable { let cover: String }
struct MoveBody: Encodable { let to: Int }

// MARK: Import from a product link
struct LooseString: Decodable {
    let value: String?
    init(from decoder: Decoder) throws {
        let c = try decoder.singleValueContainer()
        if let s = try? c.decode(String.self) { value = s }
        else if let i = try? c.decode(Int.self) { value = String(i) }
        else if let d = try? c.decode(Double.self) { value = String(d) }
        else { value = nil }
    }
}
struct ImportBody: Encodable { let url: String }
struct ImportResult: Decodable {
    let ok: Bool; let status: String?; let error: String?
    let fields: [String: LooseString]?
    let image: String?; let suggestedColor: String?
    let warnings: [String]?
}

// MARK: Photo outfit log
struct ExtractEvaluation: Decodable { let measured: Bool; let claimsAllowed: Bool }
/// `evaluation` is nil until the operator has measured the model on labelled photos and the result passed the server's thresholds.
struct ExtractStatus: Decodable { let available: Bool; let reason: String?; let engine: String?; let evaluation: ExtractEvaluation? }
struct LogCandidate: Decodable, Identifiable { let id: Int; let name: String; let imageUrl: String? }
struct LogMatchRef: Decodable { let id: Int; let name: String }
struct LogEntry: Decodable, Identifiable {
    var id: String { key }
    let key: String; let name: String; let state: String
    let colour: String?; let confidence: Double?; let reason: String?
    let match: LogMatchRef?; let candidates: [LogCandidate]?; let cutUrl: String?
}
struct LogOutfit: Decodable { let id: Int; let items: [EditorialItem] }
struct LogView: Decodable {
    let id: Int; let status: String; let message: String?; let duplicate: Bool?
    let date: String?; let photoUrl: String?
    let entries: [LogEntry]; let notices: [String]?; let newItemIds: [Int]?
    let outfit: LogOutfit?
}
struct LogDecisionBody: Encodable { let action: String; let itemId: Int? }
struct LogConfirmBody: Encodable { let decisions: [String: LogDecisionBody]; let addItemIds: [Int]; let allowPartial: Bool }
struct LogCorrectBody: Encodable { let itemIds: [Int] }

struct Weather: Decodable {
    let available: Bool; let reason: String?; let off: Bool?
    let city: String?; let country: String?; let day: Int?; let date: String?
    let tempC: Double?; let tempMin: Double?; let tempMax: Double?
    let humidity: Double?; let windKph: Double?; let rainChance: Double?; let band: String?
    let source: String?
}
struct WeatherOptIn: Encodable { let useWeather: Bool }

// MARK: garment extraction (/api/extract)
struct ExtractItem: Decodable, Identifiable {
    let status: String; let id: Int?; let name: String; let category: String; let groupLabel: String?
    let imageUrl: String?; let confidence: Double?; let uncertain: [String]?; let reason: String?
    /// Present while the item is only a draft (status "staged"): it is not in the closet until the person confirms it.
    let stageToken: String?; let primaryColor: String?
    /// "solid" or "patterned", measured from the cut-out's pixels. Nothing finer is claimed.
    let pattern: String?
    /// Where the garment sits in the photo as fractions [x0, y0, x1, y1]; used to group garments into outfits.
    let box: [Double]?
    /// Other categories this garment could be, and whether the person must confirm the category before it can be added.
    let alternatives: [CategoryGuess]?; let needsConfirmation: Bool?; let confirmReason: String?
    var uid: String { "\(stageToken ?? "\(id ?? -1)")-\(name)-\(status)" }
}
struct CategoryGuess: Decodable, Equatable { let category: String; let confidence: Double?; let source: String? }
struct ExtractPhoto: Decodable, Identifiable {
    let filename: String; let status: String; let message: String?; let items: [ExtractItem]
    var id: String { filename + status + String(items.count) }
}
struct ExtractResult: Decodable { let photos: [ExtractPhoto]; let staged: Int?; let saved: Int; let duplicates: Int; let failed: Int }

/// A detected garment waiting for the person's decision (POST /api/extract?stage=true, then /api/extract/confirm or /discard).
struct ExtractDraft: Identifiable, Equatable {
    let token: String
    var name: String
    var category: String
    var colour: String
    let pattern: String
    let imageUrl: String?
    let uncertain: [String]
    let confidence: Double?
    let alternatives: [CategoryGuess]
    let confirmReason: String
    /// True while the category was uncertain and the person has not yet accepted or chosen one. Such a draft cannot be added.
    var needsCheck: Bool
    var included = true
    var id: String { token }
    init?(_ it: ExtractItem) {
        guard it.status == "staged", let t = it.stageToken else { return nil }
        token = t; name = it.name; category = it.category; colour = it.primaryColor ?? ""; pattern = it.pattern ?? ""; imageUrl = it.imageUrl; uncertain = it.uncertain ?? []; confidence = it.confidence
        alternatives = it.alternatives ?? []; confirmReason = it.confirmReason ?? ""; needsCheck = it.needsConfirmation ?? false
    }
}
struct ConfirmEntry: Encodable { let token: String; let name: String; let category: String; let primaryColor: String; var categoryConfirmed = true }
struct ConfirmBody: Encodable { let items: [ConfirmEntry] }
struct DiscardBody: Encodable { let tokens: [String] }
struct ConfirmOutcome: Decodable { let token: String; let status: String; let reason: String?; let item: Garment? }
extension ConfirmResult { var savedIds: [Int] { results.filter { $0.status == "saved" }.compactMap { $0.item?.id } } }
struct ConfirmResult: Decodable { let results: [ConfirmOutcome]; let saved: Int; let failed: Int }

/// The stylist's verdict on one outfit (server: verdict.py). Rule-based, built only from the person's own garments.
struct VerdictSuggestion: Decodable { let id: Int; let name: String; let gain: Double }
struct VerdictAction: Decodable, Identifiable {
    let kind: String; let slot: String?; let label: String
    var id: String { kind + (slot ?? "") }
}
struct Verdict: Decodable {
    let key: String; let title: String; let detail: String; let slot: String?
    let suggest: VerdictSuggestion?; let actions: [VerdictAction]
    var isWearAsIs: Bool { key == "wear_as_is" }
}
struct SwapBody: Encodable { let itemIds: [Int]; let replaceId: Int?; let occasion: String? }
struct SwapOption: Decodable, Identifiable { let item: Garment; let score: Double; let itemIds: [Int]; var id: Int { item.id } }
struct SwapResponse: Decodable { let alternatives: [SwapOption] }

// MARK: batch recognition (/api/extract/jobs)
struct BatchOutfit: Decodable { let index: Int; let items: [Int] }
struct BatchPhoto: Decodable, Identifiable {
    let index: Int; let filename: String?; let status: String; let message: String?
    let items: [ExtractItem]; let outfits: [BatchOutfit]?; let remaining: Int?
    /// Whole-outfit read of this photograph. Wrapped so an unexpected shape can never break decoding of the job itself.
    let outfit: LenientOutfitRead?
    var id: Int { index }
}
struct LenientOutfitRead: Decodable { let value: OutfitRead?; init(from decoder: Decoder) throws { value = try? OutfitRead(from: decoder) } }
/// Deterministic reading of the garments found in one photo. Brand and material are never part of it.
struct OutfitRead: Decodable {
    struct Formality: Decodable { let value: Double?; let label: String? }
    struct Palette: Decodable { let kind: String?; let colours: [String]?; let story: String? }
    struct Mismatch: Decodable { let piece: String?; let detail: String? }
    let complete: Bool?; let notVisible: [String]?; let layering: String?
    struct Labelled: Decodable { let label: String?; let basis: String? }
    let weather: Labelled?; let occasion: Labelled?
    let formality: Formality?; let palette: Palette?; let mismatches: [Mismatch]?
    let score: Double?; let reasons: [String]?; let notes: [String]?; let basis: String?
}
struct BatchJob: Decodable {
    let jobId: String; let status: String; let total: Int; let done: Int; let outfits: Int; let garments: Int; let confirmed: Int
    let photos: [BatchPhoto]
    /// True only when a measured evaluation of the running model passed the server's gate; until then every draft waits for the person.
    let autoAddEnabled: Bool?; let autoAdded: [Int]?
    var finished: Bool { status == "done" || status == "cancelled" }
}
struct BatchConfirmBody: Encodable { let items: [ConfirmEntry]; let allowDuplicates: Bool }
/// An outfit OFTLY built by itself from one confirmed photo (and, when `wearLogged`, today's wear). Optional: older servers do not send it.
struct AutoOutfit: Decodable, Hashable { let outfitId: Int; let name: String; let wearLogged: Bool; let wearDate: String?; let note: String? }
struct BatchConfirmResult: Decodable { let results: [ConfirmOutcome]; let saved: Int; let alreadySaved: Int; let duplicates: Int; let failed: Int; let outfits: [AutoOutfit]? }
struct CancelResult: Decodable { let cancelled: Bool }
