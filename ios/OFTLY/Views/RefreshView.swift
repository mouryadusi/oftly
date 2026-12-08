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
            VStack(alignment: .leading, spacing: Atelier.section) {
                PageHeader(eyebrow: "Closet refresh", title: "Your wardrobe has more", emphasis: "potential.", subtitle: "Based on your actual wear history and pieces. Nothing here is estimated.")
                if let error { PremiumError(message: error) { Task { await load() } } }
                if loading && ins == nil { Skeleton(height: 220) }
                if let ins {
                    section("Underused items", sub: resting.isEmpty ? nil : "\(ins.dormant90d ?? resting.count) not worn in the last 90 days (\(ins.neverWorn) never worn).") {
                        if resting.isEmpty { PremiumEmpty(icon: "checkmark.seal", title: "Everything has had an outing", message: "Nothing has been resting for 90 days.").softCard(padding: 0) }
                        else {
                            Rail { ForEach(resting) { g in
                                NavigationLink(value: g) {
                                    VStack(alignment: .leading, spacing: 4) {
                                        GarmentCard(garment: g, width: 150)
                                        Text(g.lastWorn.map { "Last worn " + $0 } ?? "Never worn").font(.caption2).foregroundStyle(Theme.rose).padding(.horizontal, 2)
                                    }
                                }.buttonStyle(.plain)
                            } }
                        }
                    }
                    section("Style differently", sub: nil) {
                        if let once {
                            HStack(spacing: 12) {
                                Text("You’ve only worn your \(once.name) once.").font(.subheadline).foregroundStyle(Theme.ink)
                                Spacer(minLength: 0)
                                Button("See new looks") { askText = "Style my \(once.name)" }.buttonStyle(QuietButtonStyle())
                            }.softCard()
                        }
                        if let w = ed?.onePieceWays, !w.ways.isEmpty {
                            Text("Your \(w.item.name) works in \(w.ways.count) different outfits.").font(.footnote).foregroundStyle(Theme.mute)
                            Rail { ForEach(w.ways) { way in
                                VStack(alignment: .leading, spacing: 8) {
                                    LazyVGrid(columns: [GridItem(.fixed(72), spacing: 6), GridItem(.fixed(72), spacing: 6)], spacing: 6) {
                                        ForEach(way.items.prefix(4)) { x in RemoteImage(path: x.imageUrl, label: x.name).frame(width: 72, height: 90).photoFrame(radius: 12) }
                                    }.frame(width: 150, alignment: .leading)
                                    Text(way.style?.title ?? "").font(.system(.subheadline, design: .serif).weight(.semibold)).foregroundStyle(Theme.ink).frame(width: 150, alignment: .leading)
                                }
                            } }
                        } else if once == nil { PremiumEmpty(icon: "sparkles", title: "Nothing to restyle yet", message: "Add a few more pieces and OFTLY will show new ways to wear them.").softCard(padding: 0) }
                    }
                    section("Missing pieces", sub: nil) {
                        VStack(alignment: .leading, spacing: 10) {
                            if let u = ins.unlock {
                                Text("1 \(u.label.replacingOccurrences(of: "^an? ", with: "", options: .regularExpression)) could add \(u.gain) new outfit combination\(u.gain == 1 ? "" : "s").").font(.system(.title3, design: .serif).weight(.medium)).foregroundStyle(Theme.ink)
                                if let b = u.basis { Text("Counted from \(b). It counts combinations, not how good each one is.").font(.footnote).foregroundStyle(Theme.mute) }
                            }
                            if let g = ins.gaps, !g.isEmpty { ForEach(g) { x in Label { Text(x.message).font(.subheadline).foregroundStyle(Theme.ink) } icon: { Image(systemName: "circle.fill").font(.system(size: 5)).foregroundStyle(Theme.mute) } } }
                            else { Text("No gaps found in your core pieces.").font(.subheadline).foregroundStyle(Theme.mute) }
                            if let d = ins.duplicates, !d.isEmpty {
                                Eyebrow("Possible duplicates").padding(.top, 6)
                                ForEach(d) { x in Text((x.names ?? []).joined(separator: " and ") + (x.reason.map { " · " + $0 } ?? "")).font(.subheadline).foregroundStyle(Theme.ink) }
                            }
                        }.softCard()
                    }
                }
            }.padding(.horizontal, Atelier.gutter).padding(.vertical, Theme.space)
        }
        .background(Theme.paper)
        .oftlyChrome()
        .navigationDestination(for: Garment.self) { GarmentDetail(garment: $0, onChange: { Task { await load() } }) }
        .navigationDestination(item: $askText) { AskView(initial: $0) }
        .refreshable { await load() }
        .task { await load() }
    }

    private func section<C: View>(_ title: String, sub: String?, @ViewBuilder _ c: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            SectionHeader(title: title)
            if let sub { Text(sub).font(.footnote).foregroundStyle(Theme.mute) }
            c()
        }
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
