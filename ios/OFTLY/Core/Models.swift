import Foundation

struct User: Decodable, Equatable {
    let id: String
    let email: String
    let displayName: String
    let ageBand: String?
    let ageNeeded: Bool
    let appleLinked: Bool?          // nil from an older server; true when Sign in with Apple is linked (deletion can then be confirmed with Apple)
}

enum AgeBand: String, CaseIterable, Identifiable {
    case under13 = "under_13", teen = "13_17", adult = "18_plus"
    var id: String { rawValue }
    var label: String {
        switch self { case .under13: return "Under 13"; case .teen: return "13 to 17"; case .adult: return "18 or over" }
    }
}

struct Garment: Decodable, Identifiable, Hashable {
    let id: Int
    let name: String
    let category: String
    let categoryLabel: String?
    let primaryColor: String
    let pattern: String
    let brand: String
    let material: String
    let notes: String
    let favorite: Bool
    let status: String
    let formality: Int
    let image: String?
    let section: String
    let price: Double?
    let slot: String?
    let createdAt: String?
    let wearCount: Int?
    let lastWorn: String?
    let style: String?
    let occasions: [String]?
    let seasons: [String]?
    var imagePath: String? { image.map { "/media/\($0)" } }
    var wardrobeSection: WardrobeSection { WardrobeSection(rawValue: section) ?? .clothes }

    enum CodingKeys: String, CodingKey {
        case id, name, category, categoryLabel, primaryColor, pattern, brand, material, notes, favorite, status, formality, image, section
        case price, slot, createdAt, wearCount, lastWorn, style, occasions, seasons
    }

    /// Tolerant on purpose: only `id`, `name` and `category` are essential. A null or missing optional detail (an older item, an item added from a link)
    /// must never make the whole closet fail to load, which is what "Something went wrong reading the server's reply" was.
    init(from d: Decoder) throws {
        let c = try d.container(keyedBy: CodingKeys.self)
        id = try c.decode(Int.self, forKey: .id)
        name = try c.decode(String.self, forKey: .name)
        category = try c.decode(String.self, forKey: .category)
        categoryLabel = try? c.decodeIfPresent(String.self, forKey: .categoryLabel)
        primaryColor = (try? c.decodeIfPresent(String.self, forKey: .primaryColor)) ?? ""
        pattern = (try? c.decodeIfPresent(String.self, forKey: .pattern)) ?? "solid"
        brand = (try? c.decodeIfPresent(String.self, forKey: .brand)) ?? ""
        material = (try? c.decodeIfPresent(String.self, forKey: .material)) ?? ""
        notes = (try? c.decodeIfPresent(String.self, forKey: .notes)) ?? ""
        favorite = (try? c.decodeIfPresent(Bool.self, forKey: .favorite)) ?? false
        status = (try? c.decodeIfPresent(String.self, forKey: .status)) ?? "available"
        formality = (try? c.decodeIfPresent(Int.self, forKey: .formality)) ?? 3
        image = try? c.decodeIfPresent(String.self, forKey: .image)
        section = (try? c.decodeIfPresent(String.self, forKey: .section)) ?? "clothes"
        price = try? c.decodeIfPresent(Double.self, forKey: .price)
        slot = try? c.decodeIfPresent(String.self, forKey: .slot)
        createdAt = try? c.decodeIfPresent(String.self, forKey: .createdAt)
        wearCount = try? c.decodeIfPresent(Int.self, forKey: .wearCount)
        lastWorn = try? c.decodeIfPresent(String.self, forKey: .lastWorn)
        style = try? c.decodeIfPresent(String.self, forKey: .style)
        occasions = try? c.decodeIfPresent([String].self, forKey: .occasions)
        seasons = try? c.decodeIfPresent([String].self, forKey: .seasons)
    }
}

struct ItemPage: Decodable {
    let items: [Garment]; let total: Int; let page: Int; let pages: Int
    enum CodingKeys: String, CodingKey { case items, total, page, pages }
    init(from d: Decoder) throws {
        let c = try d.container(keyedBy: CodingKeys.self)
        items = try c.decode([Garment].self, forKey: .items)
        total = (try? c.decode(Int.self, forKey: .total)) ?? items.count
        page = (try? c.decode(Int.self, forKey: .page)) ?? 1
        pages = max(1, (try? c.decode(Int.self, forKey: .pages)) ?? 1)
    }
}

struct Category: Decodable, Identifiable, Hashable {
    let id: String; let label: String; let slot: String; let parent: String?
    /// Same mapping as the server (service.SECTION_OF_SLOT). The server decides where an item is shown; this only groups the category picker.
    var section: WardrobeSection { switch slot { case "shoes": return .shoes; case "bag", "accessory": return .accessories; default: return .clothes } }
}

struct NewGarment: Encodable {
    var name: String
    var category: String
    var primaryColor: String = ""
    var pattern: String = "solid"
    var brand: String = ""
    var material: String = ""
    var notes: String = ""
    var formality: Int = 3
    var image: String? = nil
    var patch: GarmentPatch { GarmentPatch(name: name, category: category, primaryColor: primaryColor, brand: brand, material: material, notes: notes, formality: formality, image: image) }
}

struct Suggestion: Decodable { let category: String; let confidence: Double }
struct RecAttribute: Decodable { let name: String; let label: String; let confidence: Double }
struct RecognitionInfo: Decodable { let available: Bool; let suggestion: Suggestion?; let attributes: [RecAttribute]? }
struct ColourAlternative: Decodable { let name: String; let share: Double }
/// How sure the server is about the colour it suggested. `uncertain` means the person must be asked, not told.
struct ColourReport: Decodable { let name: String; let confidence: Double; let uncertain: Bool; let reason: String?; let alternatives: [ColourAlternative]? }
struct UploadResult: Decodable { let image: String; let suggestedColor: String?; let colour: ColourReport?; let recognition: RecognitionInfo? }

struct GarmentPatch: Encodable {
    var name: String?; var category: String?; var primaryColor: String?; var brand: String?; var material: String?
    var notes: String?; var formality: Int?; var favorite: Bool?; var status: String?; var image: String?
}
struct UsageOutfit: Decodable, Identifiable { let id: Int; let name: String; let favorite: Bool; let pieces: Int }
struct UsageWear: Decodable, Identifiable { var id: Int { calendarId }; let date: String; let outfitId: Int; let calendarId: Int }
struct Usage: Decodable { let outfits: [UsageOutfit]; let wears: [UsageWear] }
struct FeedbackBody: Encodable { let itemIds: [Int]; let action: String }
struct PlanBody: Encodable { let date: String; let outfitId: Int; let worn: Bool }

enum WardrobeSection: String, CaseIterable, Identifiable {
    case clothes, shoes, accessories
    var id: String { rawValue }
    var title: String { switch self { case .clothes: return "Clothes stand"; case .shoes: return "Shoe rack"; case .accessories: return "Accessories" } }
    var tab: String { switch self { case .clothes: return "Clothes"; case .shoes: return "Shoes"; case .accessories: return "Accessories" } }
    /// (group title, category ids). A category the person created lands in the last group, so nothing is hidden.
    var groups: [(String, [String])] {
        switch self {
        case .clothes: return [("Shirts", ["shirts"]), ("T-shirts", ["tshirts"]), ("Tops & blouses", ["tops_blouses"]), ("Jackets", ["jackets"]), ("Coats", ["coats"]), ("Dresses", ["dresses"]),
                               ("Trousers & jeans", ["pants", "jeans_shorts"]), ("Skirts", ["skirts"]), ("Traditional clothing", ["traditional"]), ("Other clothing", ["other_clothing"])]
        case .shoes: return [("Sneakers", ["sneakers"]), ("Formal shoes", ["formal_shoes"]), ("Boots", ["boots"]), ("Sandals", ["sandals"]), ("Heels", ["heels"]), ("Flats", ["flats"]), ("Other footwear", ["other_shoes", "shoes"])]
        case .accessories: return [("Bags", ["bags"]), ("Belts", ["belts"]), ("Watches", ["watches"]), ("Sunglasses", ["sunglasses"]), ("Jewellery", ["jewelry"]), ("Other accessories", ["accessories"])]
        }
    }
    func grouped(_ items: [Garment]) -> [(String, [Garment])] {
        let g = groups
        var buckets = [String: [Garment]]()
        for i in items { buckets[(g.first { $0.1.contains(i.category) } ?? g[g.count - 1]).0, default: []].append(i) }
        return g.compactMap { group in
            buckets[group.0].map { groupedItems in
                (group.0, groupedItems)
            }
        }
    }
}

struct StyleInfo: Decodable { let title: String?; let intention: String?; let colourStory: String?; let story: String?; let advice: String? }

struct Look: Decodable, Identifiable {
    var id: String { itemIds.map(String.init).joined(separator: "-") }
    let itemIds: [Int]
    let items: [Garment]
    let score: Double
    let reason: String
    let style: StyleInfo?
    let verdict: Verdict?

    private enum K: String, CodingKey { case itemIds, items, score, reason, style, verdict }
    /// An outfit needs its pieces; everything else about it is an extra. A missing score, reason, style or verdict never rejects the outfit.
    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: K.self)
        items = c.softList(.items)
        let ids: [Int] = c.soft(.itemIds) ?? items.map(\.id)
        guard !items.isEmpty, !ids.isEmpty else { throw DecodingError.dataCorruptedError(forKey: .items, in: c, debugDescription: "outfit has no usable pieces") }
        itemIds = ids; score = c.soft(.score) ?? 0; reason = c.soft(.reason) ?? ""; style = c.soft(.style); verdict = c.soft(.verdict)
    }
}
struct LooksResponse: Decodable {
    let outfits: [Look]; let message: String?; let weather: Weather?
    private enum K: String, CodingKey { case outfits, message, weather }
    /// One malformed outfit is skipped, a missing or malformed forecast is "no forecast"; the rest of the answer still shows.
    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: K.self)
        outfits = c.softList(.outfits); message = c.soft(.message); weather = c.soft(.weather)
    }
}

struct OutfitSave: Encodable { let name: String; let itemIds: [Int]; let reason: String }
struct SavedOutfit: Decodable, Identifiable { let id: Int; let name: String? }
struct WearBody: Encodable { let date: String? }

extension Date {
    /// The person's own calendar day (device time zone, Gregorian) as YYYY-MM-DD. The server's clock is UTC, so "today" must come from the device.
    var localISO: String {
        var cal = Calendar(identifier: .gregorian); cal.timeZone = .current
        let c = cal.dateComponents([.year, .month, .day], from: self)
        return String(format: "%04d-%02d-%02d", c.year ?? 1970, c.month ?? 1, c.day ?? 1)
    }
}

struct DiaryItem: Decodable, Identifiable { let id: Int; let name: String; let category: String; let imageUrl: String? }
struct DiaryEntry: Decodable, Identifiable {
    var id: Int { calendarId }
    let calendarId: Int; let outfitId: Int; let name: String; let worn: Bool; let fromPhoto: Bool; let items: [DiaryItem]
}
struct DiaryDay: Decodable, Identifiable { var id: String { date }; let date: String; let entries: [DiaryEntry] }
struct Diary: Decodable { let month: String; let today: String; let days: [DiaryDay]; let weekdayOfFirst: Int }

struct ColourPair: Decodable, Identifiable {
    var id: String { pair }
    let pair: String; let a: String; let b: String; let observations: Int; let lean: String
    let enoughEvidence: Bool; let forgotten: Bool; let influencing: Bool
}
struct Prefs: Decodable { let learnColourPairs: Bool; let ignoredColourPairs: [String] }
struct StyleMemory: Decodable { let preferences: Prefs; let colourPairs: [ColourPair]; let colourLearning: Bool; let colourMinObservations: Int }
struct PrefsPatch: Encodable { var learnColourPairs: Bool?; var ignoredColourPairs: [String]? }

struct RecognitionStatus: Decodable { let available: Bool? }
struct Credentials: Encodable { let email: String; let password: String }
struct Registration: Encodable { let email: String; let password: String; let displayName: String; let ageBand: String }
struct AgeBody: Encodable { let ageBand: String }
struct PasswordBody: Encodable { let password: String }

struct OutfitRecord: Decodable, Identifiable {
    let id: Int
    let name: String?
    let favorite: Bool?
    let items: [Garment]
    let allAvailable: Bool
}
