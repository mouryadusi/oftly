import SwiftUI

/// Closet Refresh: underused pieces, new ways to wear one piece, and missing pieces. Real wear history only; nothing is estimated.
struct RefreshView: View {
    @State private var ins: Insights?
    @State private var ed: Editorial?
    @State private var resting: [Garment] = []
    @State private var once: Garment?
    @State private var error: String?
    @State private var loading = true
    @State private var askText: String?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 22) {
                MagHero(title: "Your wardrobe has more potential.", emphasis: "Let’s unlock it.", text: "Based on your actual wear history and pieces. Nothing here is estimated.")
                if let error { ErrorState(message: error) { Task { await load() } }.frame(height: 180) }
                if loading && ins == nil { ProgressView().frame(maxWidth: .infinity, minHeight: 160) }
                if let ins {
                    block("Underused items") {
                        if resting.isEmpty { Text("Everything has had a recent outing.").foregroundStyle(Theme.mute) }
                        else {
                            let n = ins.dormant90d ?? resting.count
                            Text("\(n) item\(n == 1 ? "" : "s") not worn in the last 90 days (\(ins.neverWorn) never worn).").font(.footnote).foregroundStyle(Theme.mute)
                            ScrollView(.horizontal, showsIndicators: false) {
                                HStack(alignment: .top, spacing: 12) {
                                    ForEach(resting) { g in
                                        VStack(alignment: .leading, spacing: 6) {
                                            RemoteImage(path: g.imagePath, label: g.name).frame(width: 130, height: 168).background(Theme.sand).clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                                            Text(g.name).font(.subheadline.weight(.semibold)).foregroundStyle(Theme.ink).lineLimit(2).frame(width: 130, alignment: .leading)
                                            Text(g.lastWorn.map { "Last worn " + $0 } ?? "Never worn").font(.caption).foregroundStyle(Theme.mute)
                                        }
                                    }
                                }
                            }
                        }
                    }
                    block("Style differently") {
                        if let once {
                            Text("You’ve only worn your \(once.name) once.").foregroundStyle(Theme.mute)
                            Button("See new looks with it") { askText = "Style my \(once.name)" }.buttonStyle(GhostButtonStyle())
                        }
                        if let w = ed?.onePieceWays, !w.ways.isEmpty {
                            Text("Your \(w.item.name) works in \(w.ways.count) different outfits.").foregroundStyle(Theme.mute)
                            ScrollView(.horizontal, showsIndicators: false) {
                                HStack(alignment: .top, spacing: 12) {
                                    ForEach(w.ways) { way in
                                        VStack(alignment: .leading, spacing: 6) {
                                            LazyVGrid(columns: [GridItem(.fixed(72), spacing: 6), GridItem(.fixed(72), spacing: 6)], spacing: 6) {
                                                ForEach(way.items.prefix(4)) { x in RemoteImage(path: x.imageUrl, label: x.name).frame(width: 72, height: 90).background(Theme.sand).clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous)) }
                                            }.frame(width: 150, alignment: .leading)
                                            Text(way.style?.title ?? "").font(.subheadline.weight(.semibold)).foregroundStyle(Theme.ink).frame(width: 150, alignment: .leading)
                                        }
                                    }
                                }
                            }
                        } else if once == nil { Text("Add a few more pieces and OFTLY will show new ways to wear them.").foregroundStyle(Theme.mute) }
                    }
                    block("Missing pieces") {
                        if let u = ins.unlock {
                            Text("1 \(u.label.replacingOccurrences(of: "^an? ", with: "", options: .regularExpression)) could add \(u.gain) new outfit combination\(u.gain == 1 ? "" : "s").").font(.body.weight(.semibold)).foregroundStyle(Theme.ink)
                            if let b = u.basis { Text("Counted from \(b). It counts combinations, not how good each one is.").font(.footnote).foregroundStyle(Theme.mute) }
                        }
                        if let g = ins.gaps, !g.isEmpty { ForEach(g) { Text("• " + $0.message).foregroundStyle(Theme.ink) } }
                        else { Text("No gaps found in your core pieces.").foregroundStyle(Theme.mute) }
                        if let d = ins.duplicates, !d.isEmpty {
                            Text("Possible duplicates").font(.oftlySubheading).foregroundStyle(Theme.ink).padding(.top, 6)
                            ForEach(d) { x in Text("• " + (x.names ?? []).joined(separator: " and ") + (x.reason.map { " · " + $0 } ?? "")).font(.subheadline).foregroundStyle(Theme.ink) }
                        }
                    }
                }
            }.padding(Theme.space)
        }
        .background(Theme.paper)
        .oftlyChrome()
        .navigationDestination(item: $askText) { AskView(initial: $0) }
        .refreshable { await load() }
        .task { await load() }
    }

    private func block<C: View>(_ title: String, @ViewBuilder _ c: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 10) { SectionTitle(title); c() }.oftlyCard()
    }

    private func load() async {
        loading = true; defer { loading = false }
        do {
            ins = try await APIClient.shared.get("/api/insights")
            ed = try? await APIClient.shared.get("/api/editorial")
            let page: ItemPage = try await APIClient.shared.get("/api/items", query: ["sort": "least_worn", "page_size": "60"])
            let cutoff = Calendar.current.date(byAdding: .day, value: -90, to: Date()) ?? Date()
            let fmt = ISO8601DateFormatter(); fmt.formatOptions = [.withFullDate]
            resting = Array(page.items.filter { g in
                guard g.status == "available" else { return false }
                guard let lw = g.lastWorn, let d = fmt.date(from: String(lw.prefix(10))) else { return true }
                return d < cutoff
            }.prefix(8))
            once = page.items.first { $0.status == "available" && $0.wearCount == 1 }
            error = nil
        } catch { self.error = error.localizedDescription }
    }
}
