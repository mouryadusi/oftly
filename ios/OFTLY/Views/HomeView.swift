import SwiftUI

/// Home: a greeting, a short look at each part of the wardrobe, and what the diary says. Every number comes from the server; nothing is decorative.
struct HomeView: View {
    @EnvironmentObject var session: Session
    var open: (Int) -> Void          // tab index to jump to
    @State private var previews: [WardrobeSection: ItemPage] = [:]
    @State private var diary: Diary?
    @State private var favourites: [OutfitRecord] = []
    @State private var error: String?
    @State private var loaded = false

    private var greeting: String {
        let h = Calendar.current.component(.hour, from: Date())
        let part = h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening"
        if case .signedIn(let u) = session.state, !u.displayName.isEmpty { return "\(part), \(u.displayName)" }
        return part
    }
    private var todayEntries: [DiaryEntry] { diary?.days.first { $0.date == diary?.today }?.entries ?? [] }
    private var recent: [DiaryEntry] { (diary?.days.reversed().flatMap { $0.entries.filter(\.worn) } ?? []).prefix(3).map { $0 } }
    private var planned: [(String, DiaryEntry)] {
        guard let d = diary else { return [] }
        return d.days.filter { $0.date >= d.today }.flatMap { day in day.entries.filter { !$0.worn }.map { (day.date, $0) } }
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 24) {
                    Text(greeting).font(.oftlyTitle).accessibilityAddTraits(.isHeader)
                    if let error { ErrorState(message: error) { Task { await load() } }.frame(height: 200) }
                    section("Today") {
                        if let e = todayEntries.first { OutfitStrip(entry: e) }
                        else { Text("Nothing recorded for today.").foregroundStyle(Theme.mute)
                            Button("Style me") { open(2) }.buttonStyle(PrimaryButtonStyle()) }
                    }
                    section("Your wardrobe") {
                        ForEach(WardrobeSection.allCases) { s in
                            let p = previews[s]
                            Button { open(1) } label: {
                                HStack {
                                    VStack(alignment: .leading) { Text(s.title).font(.headline); Text(p.map { "\($0.total) item\($0.total == 1 ? "" : "s")" } ?? " ").foregroundStyle(Theme.mute) }
                                    Spacer()
                                    ForEach((p?.items ?? []).prefix(3)) { g in RemoteImage(path: g.imagePath, label: g.name).frame(width: 44, height: 56).clipShape(RoundedRectangle(cornerRadius: 4)) }
                                }.frame(minHeight: Theme.minTap)
                            }.buttonStyle(.plain).accessibilityElement(children: .combine)
                            Divider()
                        }
                        Button("Add a garment") { open(1) }.buttonStyle(QuietButtonStyle())
                    }
                    if !recent.isEmpty { section("Recently worn") { ForEach(recent) { OutfitStrip(entry: $0) } } }
                    if !planned.isEmpty { section("Planned") { ForEach(planned, id: \.1.id) { p in Text(p.0).font(.footnote).foregroundStyle(Theme.mute); OutfitStrip(entry: p.1) } } }
                    if !favourites.isEmpty { section("Favourite outfits") { ForEach(favourites.prefix(3)) { o in
                        Text(o.name ?? "Outfit \(o.id)").font(.subheadline.weight(.semibold))
                        ScrollView(.horizontal, showsIndicators: false) { HStack { ForEach(o.items) { g in RemoteImage(path: g.imagePath, label: g.name).frame(width: 70, height: 90).clipShape(RoundedRectangle(cornerRadius: 4)) } } } } } }
                    HStack { Button("Open the diary") { open(3) }.buttonStyle(QuietButtonStyle()); Button("Style memory") { open(4) }.buttonStyle(QuietButtonStyle()) }
                }.padding(Theme.space)
            }
            .background(Theme.paper).navigationTitle("Home").navigationBarTitleDisplayMode(.inline)
            .refreshable { await load() }
            .task { await load() }
        }
    }

    @ViewBuilder private func section<C: View>(_ title: String, @ViewBuilder _ c: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 10) { Text(title).font(.oftlyHeading).accessibilityAddTraits(.isHeader); c() }
    }

    private func load() async {
        do {
            for s in WardrobeSection.allCases { previews[s] = try await APIClient.shared.get("/api/items", query: ["section": s.rawValue, "page_size": "3"]) }
            let m = Calendar.current.dateComponents([.year, .month], from: Date())
            diary = try await APIClient.shared.get("/api/diary", query: ["month": String(format: "%04d-%02d", m.year ?? 2026, m.month ?? 1)])
            let all: [OutfitRecord] = try await APIClient.shared.get("/api/outfits")
            favourites = all.filter { $0.favorite == true }
            error = nil
        } catch { self.error = error.localizedDescription }
        loaded = true
    }
}

struct OutfitStrip: View {
    let entry: DiaryEntry
    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            ScrollView(.horizontal, showsIndicators: false) { HStack { ForEach(entry.items) { g in RemoteImage(path: g.imageUrl, label: g.name).frame(width: 70, height: 90).clipShape(RoundedRectangle(cornerRadius: 4)) } } }
            Text(entry.name).font(.subheadline.weight(.semibold))
        }.accessibilityElement(children: .combine)
    }
}
