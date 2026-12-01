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
}

struct StylistResponse: Decodable { let outfits: [Look]; let message: String?; let understood: [String]?; let notUnderstood: [String]? }
struct StylistBody: Encodable { let text: String }

struct FaceSide: Decodable { let itemIds: [Int]; let items: [Garment]; let style: StyleInfo? }
struct FaceOffPair: Decodable { let ok: Bool; let message: String?; let a: FaceSide?; let b: FaceSide?; let aiPick: String?; let reason: String? }
struct FaceChoiceBody: Encodable { let a: [Int]; let b: [Int]; let aiPick: String; let choice: String }
struct FaceOffPast: Decodable, Identifiable { let id: Int; let choice: String; let aiPick: String; let createdAt: String? }

struct ProfilePrefs: Decodable {
    let preferredName: String?; let bodyType: String?; let clothingSize: String?; let shoeSize: String?
    let preferredStyles: [String]?; let favoriteColors: [String]?; let silhouettes: [String]?
}
struct ProfilePrefsPatch: Encodable {
    var preferredName: String?; var bodyType: String?; var clothingSize: String?; var shoeSize: String?
    var preferredStyles: [String]?; var favoriteColors: [String]?
}
struct Summary: Decodable { let total: Int }
