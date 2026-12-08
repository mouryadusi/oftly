import SwiftUI

/// Today: the website's home page. A greeting, an "ask for a look" bar, today's picks and the wardrobe insights. Everything comes from the server.
struct TodayView: View {
    @EnvironmentObject var session: Session
    var onAdd: () -> Void
    @StateObject private var looks = LooksModel(.generate(anchor: nil))
    @State private var occasion = ""
    @State private var ask = ""
    @State private var askText: String?
    /// Home's pieces load independently: today's picks (LooksModel), insights and the editorial rails. One failing never blanks or banners the others.
    @StateObject private var insights = Loader<Insights>("insights") { try await APIClient.shared.get("/api/insights") }
    @StateObject private var editorial = Loader<Editorial>("editorial") { try await APIClient.shared.get("/api/editorial") }

    /// Recently added garments (a rail from the person's own closet). Independent of the other sections.
    @StateObject private var recent = Loader<ItemPage>("recent items") { try await APIClient.shared.get("/api/items", query: ["sort": "recent", "page_size": "10", "page": "1"]) }

    private var name: String { if case .signedIn(let u) = session.state { return u.displayName } else { return "" } }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 22) {
                greeting
                askBar
                if let ins = insights.value, ins.total == 0 { emptyWardrobe }
                else {
                    if let ins = insights.value { WardrobeSummary(total: ins.total, worn30: ins.worn30d, neverWorn: ins.neverWorn) }
                    SectionTitle("Today’s pick")
                    OccasionChips(selection: $occasion)
                    ForecastCard(model: looks) { Task { await looks.load(occasion: occasion, reshuffle: true) } }
                    LooksList(model: looks)
                    Button("Show other outfits") { Task { await looks.load(occasion: occasion, reshuffle: true) } }.buttonStyle(QuietButtonStyle())
                    if A11yGlobal.s["simple"] != "on" {      // "Simple view" hides the extra rails
                        if let r = recent.value, !r.items.isEmpty {
                            module("Recently added", nil) { rail { ForEach(r.items) { g in NavigationLink(value: g) { GarmentTile(garment: g) }.buttonStyle(.plain) } } }
                        }
                        if let ed = editorial.value { editorialModules(ed) }
                        if let ins = insights.value { measured(ins) }
                        else if let f = insights.failure { SectionNotice(title: "Your wardrobe insights didn’t load", failure: f) { insights.retry() } }
                        else if insights.loading { Skeleton(height: 120) }
                    }
                }
            }.padding(Theme.space)
        }
        .background(Theme.paper)
        .oftlyChrome(onAdd: onAdd)
        .navigationDestination(item: $askText) { AskView(initial: $0) }
        .navigationDestination(for: Garment.self) { GarmentDetail(garment: $0, onChange: { Task { await loadAll() } }) }
        .onChange(of: occasion) { _, o in Task { await looks.load(occasion: o) } }
        .refreshable { async let a: Void = loadAll(); async let b: Void = looks.load(occasion: occasion, reshuffle: true); _ = await (a, b) }
        .task { async let a: Void = loadAll(); async let b: Void = looks.load(occasion: occasion); _ = await (a, b) }
    }

    /// "Good Morning, Maya!" from the saved first name and the device's local time, then a friendly style question that changes day to day.
    @ViewBuilder private var greeting: some View {
        let n = AuthValidation.cleanName(name), p = Greeting.part(for: Date()).rawValue
        let recentItems = recent.value?.items ?? []
        if n.isEmpty { HomeHero(title: "Good \(p)!", question: Greeting.question(), recent: recentItems) }
        else { HomeHero(title: "Good \(p),", emphasis: n + "!", question: Greeting.question(), recent: recentItems) }
    }

    private var askBar: some View {
        HStack(spacing: 8) {
            TextField("Ask for a look: “style my white shirt for work”", text: $ask).submitLabel(.go).onSubmit(go)
                .padding(.horizontal, 14).frame(minHeight: Theme.minTap)
                .background(RoundedRectangle(cornerRadius: Theme.buttonRadius, style: .continuous).fill(Theme.panel))
                .overlay(RoundedRectangle(cornerRadius: Theme.buttonRadius, style: .continuous).stroke(Theme.line, lineWidth: 1))
            Button("Ask", action: go).buttonStyle(QuietButtonStyle())
        }
    }
    private func go() { let t = ask.trimmingCharacters(in: .whitespacesAndNewlines); if !t.isEmpty { askText = t; ask = "" } }

    private var emptyWardrobe: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("Your wardrobe is empty").font(.oftlySubheading)
            Text("Add a few pieces and OFTLY starts styling what you own.").foregroundStyle(Theme.mute)
            Button("Add your first item", action: onAdd).buttonStyle(PrimaryButtonStyle())
        }.oftlyCard()
    }

    @ViewBuilder private func editorialModules(_ ed: Editorial) -> some View {
        if !ed.versatile.isEmpty {
            module("Your most versatile pieces", "Each of these pairs well with several other things you own.") {
                rail { ForEach(ed.versatile) { v in tile(path: v.imageUrl, title: v.name, sub: v.note) } }
            }
        }
        if !ed.coloursToTry.isEmpty {
            module("Colours to try", "Ideas based on what you own. These are not items in your wardrobe.") {
                rail { ForEach(ed.coloursToTry) { c in
                    VStack(alignment: .leading, spacing: 6) {
                        RoundedRectangle(cornerRadius: 12, style: .continuous).fill(ColourName.color(c.colour)).frame(width: 150, height: 90)
                            .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous).stroke(Theme.line, lineWidth: 1))
                        Text(c.colour.capitalized).font(.subheadline.weight(.semibold)).foregroundStyle(Theme.ink)
                        Text(c.note).font(.caption).foregroundStyle(Theme.mute).lineLimit(4).frame(width: 150, alignment: .leading)
                    }
                } }
            }
        }
        if let w = ed.onePieceWays, !w.ways.isEmpty {
            module("Three ways to wear your \(w.item.name)", nil) {
                rail { ForEach(w.ways) { way in
                    VStack(alignment: .leading, spacing: 6) {
                        miniGrid(way.items)
                        Text(way.style?.title ?? "").font(.subheadline.weight(.semibold)).foregroundStyle(Theme.ink).frame(width: 150, alignment: .leading)
                        Text(way.style?.colourStory ?? "").font(.caption).foregroundStyle(Theme.mute).lineLimit(3).frame(width: 150, alignment: .leading)
                    }
                } }
            }
        }
        if ed.weekEdit.count > 1 {
            module("This week’s edit", "Distinct outfits from your own wardrobe, ready to plan.") {
                rail { ForEach(ed.weekEdit) { o in
                    VStack(alignment: .leading, spacing: 6) {
                        miniGrid(o.items)
                        Text("\(o.items.count) pieces").font(.caption).foregroundStyle(Theme.mute)
                    }
                } }
            }
        }
    }

    private func miniGrid(_ items: [EditorialItem]) -> some View {
        LazyVGrid(columns: [GridItem(.fixed(72), spacing: 6), GridItem(.fixed(72), spacing: 6)], spacing: 6) {
            ForEach(items.prefix(4)) { x in
                RemoteImage(path: x.imageUrl, label: x.name).frame(width: 72, height: 90).background(Theme.sand).clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
            }
        }.frame(width: 150, alignment: .leading)
    }

    private func tile(path: String?, title: String, sub: String) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            RemoteImage(path: path, label: title).frame(width: 130, height: 168).background(Theme.sand).clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
            Text(title).font(.subheadline.weight(.semibold)).foregroundStyle(Theme.ink).lineLimit(2).frame(width: 130, alignment: .leading)
            Text(sub).font(.caption).foregroundStyle(Theme.mute).lineLimit(3).frame(width: 130, alignment: .leading)
        }
    }

    private func rail<C: View>(@ViewBuilder _ c: () -> C) -> some View {
        ScrollView(.horizontal, showsIndicators: false) { HStack(alignment: .top, spacing: 12) { c() } }
    }
    private func module<C: View>(_ title: String, _ sub: String?, @ViewBuilder _ c: () -> C) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            SectionTitle(title)
            if let sub { Text(sub).font(.footnote).foregroundStyle(Theme.mute) }
            c()
        }
    }

    @ViewBuilder private func measured(_ ins: Insights) -> some View {
        let pct = Int((Double(ins.worn30d) / Double(max(1, ins.total)) * 100).rounded())
        VStack(alignment: .leading, spacing: 12) {
            SectionTitle("Your wardrobe, measured")
            HStack(alignment: .top, spacing: 12) {
                VStack(alignment: .leading, spacing: 6) {
                    Text("WORN THIS MONTH").font(.oftlyCaption).foregroundStyle(Theme.mute)
                    Text("\(pct)%").font(.oftlyTitle).foregroundStyle(Theme.accent)
                    Text("\(ins.worn30d) of \(ins.total) pieces in the last 30 days").font(.footnote).foregroundStyle(Theme.mute)
                }.oftlyCard()
                VStack(alignment: .leading, spacing: 6) {
                    Text("RESTING").font(.oftlyCaption).foregroundStyle(Theme.mute)
                    Text("\(ins.dormant60d)").font(.oftlyTitle).foregroundStyle(Theme.accent)
                    Text("not worn in 60+ days. \(ins.neverWorn) never worn.").font(.footnote).foregroundStyle(Theme.mute)
                }.oftlyCard()
            }
            VStack(alignment: .leading, spacing: 8) {
                Text("BEST VALUE PER WEAR").font(.oftlyCaption).foregroundStyle(Theme.mute)
                if let c = ins.costPerWear, !c.isEmpty {
                    ForEach(c) { x in HStack { Text(x.name).foregroundStyle(Theme.ink); Spacer(); Text(String(format: "%.2f", x.perWear)).bold().foregroundStyle(Theme.ink) }.font(.subheadline) }
                } else { Text("Add prices and wear history to see cost per wear.").font(.footnote).foregroundStyle(Theme.mute) }
            }.oftlyCard()
            if let cs = ins.colours, !cs.isEmpty {
                VStack(alignment: .leading, spacing: 10) {
                    Text("YOUR PALETTE").font(.oftlyCaption).foregroundStyle(Theme.mute)
                    GeometryReader { geo in
                        let total = CGFloat(max(1, cs.reduce(0) { $0 + $1.count }))
                        HStack(spacing: 0) { ForEach(cs) { c in Rectangle().fill(ColourName.color(c.name)).frame(width: geo.size.width * CGFloat(c.count) / total) } }
                    }.frame(height: 18).clipShape(Capsule()).overlay(Capsule().stroke(Theme.line, lineWidth: 1))
                    .accessibilityElement().accessibilityLabel("Colour share of your wardrobe: " + cs.map { "\($0.name) \($0.count)" }.joined(separator: ", "))
                    Text(cs.map { "\($0.name) \($0.count)" }.joined(separator: " · ")).font(.footnote).foregroundStyle(Theme.ink)
                    if let n = ins.neutralShare { Text("\(Int((n * 100).rounded()))% of your coloured pieces are neutrals, counted from the colours you entered.").font(.footnote).foregroundStyle(Theme.mute) }
                }.oftlyCard()
            }
            if !(ins.gaps ?? []).isEmpty || !(ins.duplicates ?? []).isEmpty {
                VStack(alignment: .leading, spacing: 8) {
                    Text("WORTH A LOOK").font(.oftlyCaption).foregroundStyle(Theme.mute)
                    ForEach(ins.gaps ?? []) { g in Text("• " + g.message).font(.subheadline).foregroundStyle(Theme.ink) }
                    if let d = ins.duplicates, !d.isEmpty {
                        Text("Possible duplicates (you decide):").font(.footnote).foregroundStyle(Theme.mute)
                        ForEach(d) { x in Text("• " + (x.names ?? []).joined(separator: " and ")).font(.subheadline).foregroundStyle(Theme.ink) }
                    }
                }.oftlyCard()
            }
        }
    }

    /// Insights and editorial are independent of each other and of today's picks, so they run together and fail separately.
    private func loadAll() async {
        async let a: Void = insights.load(); async let b: Void = editorial.load(); async let c: Void = recent.load(); _ = await (a, b, c)
    }
}

/// Basic colour-name to swatch mapping for the palette bar and "colours to try". Unknown names fall back to a neutral so nothing breaks.
enum ColourName {
    static func color(_ n: String) -> Color {
        let m: [String: UInt32] = ["black": 0x1C1B1D, "white": 0xF7F5F2, "grey": 0x8E8E93, "gray": 0x8E8E93, "navy": 0x1F2A44, "blue": 0x3B6EA8, "red": 0xB23A3A,
            "green": 0x4C7A55, "olive": 0x6B6B3A, "beige": 0xD8C7A8, "cream": 0xEFE6D2, "brown": 0x7A5237, "tan": 0xB48A5A, "pink": 0xE3A6B5, "purple": 0x6D4C8F,
            "yellow": 0xE0C04A, "orange": 0xD9822B, "burgundy": 0x6D1F2E, "khaki": 0xA89F6B, "teal": 0x2F7D7A, "denim": 0x4A6A8F, "charcoal": 0x3C3D42, "lavender": 0xB9A9D9, "mustard": 0xC9A227]
        return Color(hex: m[n.lowercased()] ?? 0xBDB3AE)
    }
}
extension Color {
    init(hex: UInt32) { self.init(red: Double((hex >> 16) & 0xFF) / 255, green: Double((hex >> 8) & 0xFF) / 255, blue: Double(hex & 0xFF) / 255) }
}
