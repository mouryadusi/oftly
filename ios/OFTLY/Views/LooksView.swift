import SwiftUI

/// The server (engine.OCCASIONS) has a profile for each of these; a test keeps the two lists in step.
/// Style leanings offered to the engine (server: GET /api/outfits/generate?style=). A style only favours pieces the person has tagged with it.
let styleOptions = ["", "casual", "smart-casual", "formal", "sporty", "streetwear", "classic", "minimalist", "ethnic", "bohemian"]

/// Colours the person owns (server: GET /api/facets), offered as the "wear a colour" requirement.
private struct FacetsResponse: Decodable { let colors: [String] }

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
    /// Set only when the request itself failed (offline, server starting, bad reply). "No outfit possible" is a `message`, not a failure.
    @Published var failure: SectionFailure?
    @Published var understood: [String] = []
    @Published var saved: Set<String> = []
    @Published var weather: Weather?
    var destination = ""
    var day = 0
    /// A colour is a requirement (every look contains an owned piece in it); a style only favours tagged pieces. Both are request-only.
    var colour = ""
    var style = ""
    private var occasionNow = ""
    private var seed = Int.random(in: 1...10_000)
    let source: Source
    init(_ source: Source) { self.source = source }

    /// Every load gets a number. Only the newest one may change the screen, so switching occasion and then pressing Refresh can never let a slower,
    /// older answer (for the previous occasion) overwrite the new one, and `loading` only turns off when the newest request finishes.
    private var generation = 0

    func load(occasion: String = "", reshuffle: Bool = false) async {
        if reshuffle { seed = Int.random(in: 1...10_000) }
        occasionNow = occasion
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
                if !colour.isEmpty { q["colour"] = colour }
                if !style.isEmpty { q["style"] = style }
                let r: LooksResponse = try await APIClient.shared.get("/api/outfits/generate", query: q)
                guard mine == generation, !Task.isCancelled else { return }
                looks = r.outfits; weather = r.weather; failure = nil
                message = r.outfits.isEmpty ? (r.message ?? "Add a top, bottom and shoes to your wardrobe and OFTLY can suggest outfits.") : nil
            case .ask(let text):
                let r: StylistResponse = try await APIClient.shared.post("/api/stylist", body: StylistBody(text: text))
                guard mine == generation, !Task.isCancelled else { return }
                looks = r.outfits; understood = r.understood ?? []; failure = nil
                message = r.outfits.isEmpty ? (r.message ?? "Nothing matched. Try naming an occasion or one of your own pieces.") : nil
            }
        } catch {
            guard mine == generation, !Task.isCancelled, !SectionFailure.isCancellation(error) else { return }       // a superseded or cancelled request is not an error to show
            let f = SectionFailure(error)
            if !f.needsSignIn { failure = f }          // the last good outfits stay on screen; the notice offers "Try again"
        }
    }

    /// Re-runs the most recent request (same occasion), for the "Try again" button.
    func reload() { Task { await load(occasion: occasionNow) } }

    /// Other owned pieces for one slot of this look, best first (server: POST /api/outfits/alternatives).
    func options(for look: Look, slot: String) async -> [SwapOption] {
        guard let old = look.items.first(where: { $0.slot == slot }) else { return [] }
        do {
            let r: SwapResponse = try await APIClient.shared.post("/api/outfits/alternatives", body: SwapBody(itemIds: look.itemIds, replaceId: old.id, occasion: occasionNow.isEmpty ? nil : occasionNow))
            return r.alternatives
        } catch { notice = error.localizedDescription; return [] }
    }
    /// Swaps one piece and asks the server to judge the new outfit again, so the verdict, score and wording always describe what is on screen.
    func swap(_ look: Look, to option: SwapOption) async {
        do {
            let r: Look = try await APIClient.shared.post("/api/outfits/evaluate", body: SwapBody(itemIds: option.itemIds, replaceId: nil, occasion: occasionNow.isEmpty ? nil : occasionNow))
            if let i = looks.firstIndex(where: { $0.id == look.id }) { looks[i] = r }
            notice = "Changed to \(option.item.name)."; Haptics.success()
        } catch { notice = error.localizedDescription }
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
            if model.loading && model.looks.isEmpty && model.failure == nil { VStack(spacing: 14) { Skeleton(height: 200); Skeleton(height: 120) } }
            else if let f = model.failure, model.looks.isEmpty { SectionNotice(title: "Your outfits didn’t load", failure: f) { model.reload() } }
            else if let m = model.message, model.looks.isEmpty {
                PremiumEmpty(icon: "hanger", title: "Nothing to style yet", message: m)
            }
            if let f = model.failure, !model.looks.isEmpty { SectionNotice(title: "Couldn’t refresh your outfits", failure: f) { model.reload() } }
            ForEach(Array(model.looks.enumerated()), id: \.element.id) { index, look in
                LookCard(look: look, saved: model.saved.contains(look.id),
                         onSave: { await model.save(look) }, onWear: { await model.wear(look) },
                         onReject: { await model.reject(look) }, onPlan: { d in await model.plan(look, d) },
                         onOptions: { slot in await model.options(for: look, slot: slot) }, onSwap: { o in await model.swap(look, to: o) })
                .oftlyAppear(delay: Double(index) * 0.06)
            }
        }
    }
}

/// "Style around this piece": every outfit contains this owned garment (the server enforces it).
struct LooksView: View {
    var anchor: Garment? = nil
    @StateObject private var model: LooksModel
    @State private var occasion = ""
    @State private var colour = ""
    @State private var style = ""
    @State private var ownedColours: [String] = []
    init(anchor: Garment? = nil) { self.anchor = anchor; _model = StateObject(wrappedValue: LooksModel(.generate(anchor: anchor))) }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                PageHeader(eyebrow: "Stylist", title: anchor == nil ? "Style" : "Styled around", emphasis: anchor?.name ?? "me", subtitle: "Outfits built only from clothes you own.")
                OccasionChips(selection: $occasion)
                HStack(spacing: 12) {
                    Menu {
                        Picker("Colour", selection: $colour) {
                            Text("Any colour").tag("")
                            ForEach(ownedColours, id: \.self) { Text($0.capitalized).tag($0) }
                        }
                    } label: { Label(colour.isEmpty ? "Any colour" : colour.capitalized, systemImage: "circle.lefthalf.filled") }
                    Menu {
                        Picker("Style", selection: $style) {
                            ForEach(styleOptions, id: \.self) { Text($0.isEmpty ? "Any style" : $0.capitalized).tag($0) }
                        }
                    } label: { Label(style.isEmpty ? "Any style" : style.capitalized, systemImage: "tag") }
                }.font(.subheadline.weight(.medium)).foregroundStyle(Theme.ink)
                Text("A colour is a requirement: every look includes one of your pieces in it. A style only favours pieces you have tagged with it.").font(.footnote).foregroundStyle(Theme.mute)
                LooksList(model: model)
                Button("Show other outfits") { Task { await model.load(occasion: occasion, reshuffle: true) } }.buttonStyle(QuietButtonStyle())
            }.padding(Theme.space)
        }
        .background(Theme.paper)
        .navigationTitle("Style around this").navigationBarTitleDisplayMode(.inline)
        .onChange(of: occasion) { _, o in Task { await model.load(occasion: o) } }
        .onChange(of: colour) { _, c in model.colour = c; Task { await model.load(occasion: occasion) } }
        .onChange(of: style) { _, st in model.style = st; Task { await model.load(occasion: occasion) } }
        .refreshable { await model.load(occasion: occasion, reshuffle: true) }
        .task {
            if let f: FacetsResponse = try? await APIClient.shared.get("/api/facets", query: [:]) { ownedColours = f.colors }
            await model.load(occasion: occasion)
        }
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
    let onOptions: (String) async -> [SwapOption]; let onSwap: (SwapOption) async -> Void
    @State private var planning = false
    @State private var changingSlot: String?
    @State private var options: [SwapOption] = []
    @State private var loadingOptions = false
    @State private var date = Date()
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 8) {
                    ForEach(look.items) { g in
                        RemoteImage(path: g.imagePath, label: g.name).frame(width: 132, height: 172)
                            .photoFrame(radius: 14)
                    }
                }
            }
            if let t = look.style?.title, !t.isEmpty { Text(t).font(.system(.title3, design: .serif).weight(.semibold)).foregroundStyle(Theme.ink).accessibilityAddTraits(.isHeader) }
            Text(look.items.map(\.name).joined(separator: ", ")).font(.subheadline).foregroundStyle(Theme.ink)
            if let story = look.style?.story, !story.isEmpty { Text(story).font(.footnote).foregroundStyle(Theme.mute) }
            else if !look.reason.isEmpty { Text(look.reason).font(.footnote).foregroundStyle(Theme.mute) }
            if let v = look.verdict { VerdictBanner(verdict: v) }
            actionRow
            HStack(spacing: 4) {
                Button("Plan for a date") { planning = true }.buttonStyle(GhostButtonStyle())
                Spacer()
                Button("Not for me") { Task { await onReject() } }.buttonStyle(GhostButtonStyle()).foregroundStyle(Theme.mute)
            }
        }
        .softCard()
        .sheet(item: Binding(get: { changingSlot.map { SlotID(id: $0) } }, set: { if $0 == nil { changingSlot = nil } })) { s in
            ChoosePieceSheet(slot: s.id, current: look.items.first(where: { $0.slot == s.id }), options: options, loading: loadingOptions) { o in
                changingSlot = nil; Task { await onSwap(o) }
            }
        }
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

private struct SlotID: Identifiable { let id: String }

extension LookCard {
    /// The buttons come from the server's verdict: "Wear as it is" for a finished look, "Change the shoes" when one swap clearly helps, "Keep this combination" always.
    /// With no verdict (an older server) the original two buttons are shown.
    @ViewBuilder var actionRow: some View {
        let actions = look.verdict?.actions ?? [VerdictAction(kind: "wear", slot: nil, label: "I wore this"), VerdictAction(kind: "keep", slot: nil, label: "Save")]
        VStack(spacing: 10) {
            ForEach(actions) { a in
                switch a.kind {
                case "wear":
                    Button(a.label) { Task { await onWear() } }.buttonStyle(PrimaryButtonStyle())
                case "change":
                    Button(a.label) { openChange(a.slot ?? "") }.buttonStyle(QuietButtonStyle())
                default:
                    Button(saved ? "Saved" : a.label) { Task { await onSave() } }.disabled(saved).buttonStyle(QuietButtonStyle())
                }
            }
        }
    }
    func openChange(_ slot: String) {
        guard !slot.isEmpty else { return }
        options = []; loadingOptions = true; changingSlot = slot
        Task { options = await onOptions(slot); loadingOptions = false }
    }
}

/// The verdict line on a look: a short headline and one sentence of reasoning.
struct VerdictBanner: View {
    let verdict: Verdict
    var body: some View {
        HStack(alignment: .top, spacing: 10) {
            Image(systemName: verdict.isWearAsIs ? "checkmark.seal.fill" : "wand.and.stars").foregroundStyle(verdict.isWearAsIs ? Theme.ok : Theme.accent).accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 2) {
                Text(verdict.title).font(.subheadline.weight(.semibold)).foregroundStyle(Theme.ink)
                Text(verdict.detail).font(.footnote).foregroundStyle(Theme.mute).fixedSize(horizontal: false, vertical: true)
            }
        }
        .padding(12).frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: 14, style: .continuous).fill(Theme.paper2))
        .accessibilityElement(children: .combine)
    }
}

/// Pick a different owned piece for one slot. Only available garments are offered; the server ranks them for this outfit.
struct ChoosePieceSheet: View {
    let slot: String; let current: Garment?; let options: [SwapOption]; let loading: Bool; let onPick: (SwapOption) -> Void
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        NavigationStack {
            ScrollView {
                if loading { Skeleton(height: 200).frame(maxWidth: .infinity, minHeight: 200) }
                else if options.isEmpty {
                    Text("You have no other available \(slot) to try. Add more to your wardrobe and they will show up here.").foregroundStyle(Theme.mute).padding(Theme.space)
                } else {
                    LazyVGrid(columns: [GridItem(.adaptive(minimum: 140), spacing: 12)], spacing: 12) {
                        ForEach(options) { o in
                            Button { onPick(o) } label: {
                                VStack(alignment: .leading, spacing: 6) {
                                    RemoteImage(path: o.item.imagePath, label: o.item.name).frame(height: 160).clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                                    Text(o.item.name).font(.subheadline.weight(.semibold)).foregroundStyle(Theme.ink).lineLimit(2)
                                    Text("\(Int(o.score.rounded())) / 100 with this outfit").font(.caption).foregroundStyle(Theme.mute)
                                }
                            }.buttonStyle(.plain).accessibilityLabel("\(o.item.name), \(Int(o.score.rounded())) out of 100")
                        }
                    }.padding(Theme.space)
                }
            }
            .background(Theme.paper)
            .navigationTitle(current.map { "Instead of \($0.name)" } ?? "Change piece").navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } } }
        }.presentationDetents([.large])
    }
}
