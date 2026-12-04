import SwiftUI

/// The server (engine.OCCASIONS) has a profile for each of these; a test keeps the two lists in step.
let occasionOptions = ["", "casual", "college", "work", "office", "formal", "party", "wedding", "date", "travel", "gym", "traditional", "business meeting"]

/// Outfit suggestions from the person's own wardrobe (rule-based, not a language model; the screens never call it AI).
/// One model drives Today, "Style around this piece" and Ask the stylist, so they behave identically.
@MainActor
final class LooksModel: ObservableObject {
    enum Source { case generate(anchor: Garment?), ask(String) }
    @Published var looks: [Look] = []
    @Published var loading = false
    @Published var message: String?
    @Published var notice: String?
    @Published var understood: [String] = []
    @Published var saved: Set<String> = []
    @Published var weather: Weather?
    var destination = ""
    var day = 0
    private var seed = Int.random(in: 1...10_000)
    let source: Source
    init(_ source: Source) { self.source = source }

    /// Every load gets a number. Only the newest one may change the screen, so switching occasion and then pressing Refresh can never let a slower,
    /// older answer (for the previous occasion) overwrite the new one, and `loading` only turns off when the newest request finishes.
    private var generation = 0

    func load(occasion: String = "", reshuffle: Bool = false) async {
        if reshuffle { seed = Int.random(in: 1...10_000) }
        generation += 1; let mine = generation
        loading = true; defer { if mine == generation { loading = false } }
        do {
            switch source {
            case .generate(let anchor):
                var q = ["count": "4", "seed": String(seed)]
                if !occasion.isEmpty { q["occasion"] = occasion }
                if let anchor { q["anchor"] = String(anchor.id) }
                if !destination.isEmpty { q["destination"] = destination }
                if day > 0 { q["day"] = String(day) }
                let r: LooksResponse = try await APIClient.shared.get("/api/outfits/generate", query: q)
                guard mine == generation, !Task.isCancelled else { return }
                looks = r.outfits; weather = r.weather
                message = r.outfits.isEmpty ? (r.message ?? "Add a top, bottom and shoes to your wardrobe and OFTLY can suggest outfits.") : nil
            case .ask(let text):
                let r: StylistResponse = try await APIClient.shared.post("/api/stylist", body: StylistBody(text: text))
                guard mine == generation, !Task.isCancelled else { return }
                looks = r.outfits; understood = r.understood ?? []
                message = r.outfits.isEmpty ? (r.message ?? "Nothing matched. Try naming an occasion or one of your own pieces.") : nil
            }
        } catch {
            guard mine == generation, !Task.isCancelled, (error as? URLError)?.code != .cancelled else { return }       // a superseded or cancelled request is not an error to show
            message = error.localizedDescription; looks = []
        }
    }

    private func create(_ look: Look) async throws -> SavedOutfit {
        try await APIClient.shared.post("/api/outfits", body: OutfitSave(name: look.style?.title ?? "", itemIds: look.itemIds, reason: look.reason), idempotent: true)
    }
    func save(_ look: Look) async {
        do { _ = try await create(look); saved.insert(look.id); notice = "Saved to your outfits."; Haptics.success() } catch { notice = error.localizedDescription }
    }
    /// "Not for me" is an explicit signal; a look that was merely shown is never counted as a preference.
    func reject(_ look: Look) async {
        do {
            try await APIClient.shared.send("POST", "/api/feedback", body: FeedbackBody(itemIds: look.itemIds, action: "reject"))
            looks.removeAll { $0.id == look.id }
            notice = "Noted. Whether this changes later suggestions depends on your Style memory settings."
        } catch { notice = error.localizedDescription }
    }
    func plan(_ look: Look, _ date: Date) async {
        do {
            let o = try await create(look)
            let _: EmptyResponse = try await APIClient.shared.post("/api/calendar", body: PlanBody(date: date.localISO, outfitId: o.id, worn: false), idempotent: true)
            saved.insert(look.id); notice = "Planned for \(date.formatted(.dateTime.day().month(.wide)))."; Haptics.success()
        } catch { notice = error.localizedDescription }
    }
    func wear(_ look: Look) async {
        do {
            let o = try await create(look)
            let _: EmptyResponse = try await APIClient.shared.post("/api/outfits/\(o.id)/wear", body: WearBody(date: Date().localISO), idempotent: true)
            saved.insert(look.id); notice = "Recorded as worn today."; Haptics.success()
        } catch { notice = error.localizedDescription }
    }
}

/// The cards, a loading state and any message. Embedded inside another scroll view.
struct LooksList: View {
    @ObservedObject var model: LooksModel
    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            if let n = model.notice { Text(n).font(.footnote).foregroundStyle(Theme.mute) }
            if model.loading && model.looks.isEmpty { ProgressView().frame(maxWidth: .infinity, minHeight: 160) }
            else if let m = model.message, model.looks.isEmpty {
                VStack(alignment: .leading, spacing: 8) { Text("Nothing to style yet").font(.oftlySubheading); Text(m).foregroundStyle(Theme.mute) }.oftlyCard()
            }
            ForEach(model.looks) { look in
                LookCard(look: look, saved: model.saved.contains(look.id),
                         onSave: { await model.save(look) }, onWear: { await model.wear(look) },
                         onReject: { await model.reject(look) }, onPlan: { d in await model.plan(look, d) })
            }
        }
    }
}

/// "Style around this piece": every outfit contains this owned garment (the server enforces it).
struct LooksView: View {
    var anchor: Garment? = nil
    @StateObject private var model: LooksModel
    @State private var occasion = ""
    init(anchor: Garment? = nil) { self.anchor = anchor; _model = StateObject(wrappedValue: LooksModel(.generate(anchor: anchor))) }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                MagHero(title: anchor == nil ? "Style" : "Styled around", emphasis: anchor?.name ?? "me", text: "Outfits built only from clothes you own.")
                OccasionChips(selection: $occasion)
                LooksList(model: model)
                Button("Show other outfits") { Task { await model.load(occasion: occasion, reshuffle: true) } }.buttonStyle(QuietButtonStyle())
            }.padding(Theme.space)
        }
        .background(Theme.paper)
        .navigationTitle("Style around this").navigationBarTitleDisplayMode(.inline)
        .onChange(of: occasion) { _, o in Task { await model.load(occasion: o) } }
        .refreshable { await model.load(occasion: occasion, reshuffle: true) }
        .task { await model.load(occasion: occasion) }
    }
}

struct OccasionChips: View {
    @Binding var selection: String
    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                ForEach(occasionOptions, id: \.self) { o in
                    Chip(title: o.isEmpty ? "Any occasion" : o.capitalized, selected: selection == o) { selection = o }
                }
            }.padding(.vertical, 2)
        }
    }
}

struct LookCard: View {
    let look: Look; let saved: Bool; let onSave: () async -> Void; let onWear: () async -> Void
    let onReject: () async -> Void; let onPlan: (Date) async -> Void
    @State private var planning = false
    @State private var date = Date()
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 8) {
                    ForEach(look.items) { g in
                        RemoteImage(path: g.imagePath, label: g.name).frame(width: 112, height: 144)
                            .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                    }
                }
            }
            if let t = look.style?.title, !t.isEmpty { Text(t).font(.oftlySubheading).foregroundStyle(Theme.ink) }
            Text(look.items.map(\.name).joined(separator: ", ")).font(.subheadline).foregroundStyle(Theme.ink)
            if let story = look.style?.story, !story.isEmpty { Text(story).font(.footnote).foregroundStyle(Theme.mute) }
            else if !look.reason.isEmpty { Text(look.reason).font(.footnote).foregroundStyle(Theme.mute) }
            HStack(spacing: 10) {
                Button("I wore this") { Task { await onWear() } }.buttonStyle(PrimaryButtonStyle())
                Button(saved ? "Saved" : "Save") { Task { await onSave() } }.disabled(saved).buttonStyle(QuietButtonStyle())
            }
            HStack(spacing: 4) {
                Button("Plan for a date") { planning = true }.buttonStyle(GhostButtonStyle())
                Spacer()
                Button("Not for me") { Task { await onReject() } }.buttonStyle(GhostButtonStyle()).foregroundStyle(Theme.mute)
            }
        }
        .oftlyCard()
        .sheet(isPresented: $planning) {
            NavigationStack {
                DatePicker("Date", selection: $date, in: Date()..., displayedComponents: .date).datePickerStyle(.graphical).padding().tint(Theme.accent)
                    .navigationTitle("Plan this outfit").navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) { Button("Cancel") { planning = false } }
                        ToolbarItem(placement: .confirmationAction) { Button("Plan") { planning = false; Task { await onPlan(date) } } }
                    }
            }.presentationDetents([.large])
        }
    }
}
