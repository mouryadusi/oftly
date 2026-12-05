import Foundation

/// Decoding helpers for screens that show OPTIONAL extras (insights, editorial rails, weather). A missing, null or oddly-typed extra becomes "not available",
/// never a failed screen. Essential identity fields (an item's id, name, category) stay strict elsewhere on purpose.
struct LossyBox<T: Decodable>: Decodable {
    let value: T?
    init(from decoder: Decoder) throws { value = try? T(from: decoder) }
}

extension KeyedDecodingContainer {
    /// The value, or nil when the key is missing, null or the wrong type.
    func soft<T: Decodable>(_ key: Key) -> T? { (try? decodeIfPresent(T.self, forKey: key)) ?? nil }
    /// The valid elements of an array. One bad element is dropped; a missing or malformed array is empty.
    func softList<T: Decodable>(_ key: Key) -> [T] {
        ((try? decodeIfPresent([LossyBox<T>].self, forKey: key)) ?? nil)?.compactMap(\.value) ?? []
    }
}
