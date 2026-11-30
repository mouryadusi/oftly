import SwiftUI

/// In-memory only. The server marks photos no-store, and nothing is written to disk on the phone.
final class ImageCache {
    static let shared = ImageCache()
    private let cache = NSCache<NSString, UIImage>()
    init() { cache.countLimit = 150; cache.totalCostLimit = 60_000_000 }
    func image(_ key: String) -> UIImage? { cache.object(forKey: key as NSString) }
    func store(_ img: UIImage, _ key: String) { cache.setObject(img, forKey: key as NSString, cost: Int(img.size.width * img.size.height * 4)) }
    func removeAll() { cache.removeAllObjects() }
}

/// A photo from /media with its own placeholder and a spoken label.
struct RemoteImage: View {
    let path: String?
    let label: String
    @State private var image: UIImage?
    @State private var failed = false

    var body: some View {
        ZStack {
            Rectangle().fill(Color(.secondarySystemBackground))
            if let image { Image(uiImage: image).resizable().scaledToFill() }
            else if path == nil || failed { Image(systemName: "tshirt").font(.title).foregroundStyle(.secondary).accessibilityHidden(true) }
            else { ProgressView() }
        }
        .clipped()
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(label)
        .accessibilityAddTraits(.isImage)
        .task(id: path) { await load() }
    }

    private func load() async {
        guard let path else { return }
        if let hit = ImageCache.shared.image(path) { image = hit; return }
        do {
            let data = try await APIClient.shared.imageData(path)
            if let img = UIImage(data: data) { ImageCache.shared.store(img, path); image = img } else { failed = true }
        } catch { failed = true }
    }
}
