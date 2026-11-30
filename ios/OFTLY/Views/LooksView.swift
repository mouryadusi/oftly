import SwiftUI

/// Rule-based outfit suggestions from the person's own wardrobe. This is not a language model and the screen does not call it AI.
struct LooksView: View {
    /// "Style around this piece": every outfit contains this owned garment (server enforces it).
    var anchor: Garment? = nil
    private let occasions = ["", "casual", "college", "work", "party", "date", "formal", "travel", "wedding"]
    @State private var occasion = ""
    @State private var looks: [Look] = []
    @State private var seed = Int.random(in: 1...10_000)
    @State private var loading = false
    @State private var message: String?
    @State private var saved: Set<String> = []

    var body: some View {
        if anchor == nil { NavigationStack { content } } else { content }
    }

    private var content: some View {
            List {
                if let anchor { Section { Text("Styled around \(anchor.name)").font(.subheadline.weight(.semibold)) } }
                Section { Picker("Occasion", selection: $occasion) { ForEach(occasions, id: \.self) { Text($0.isEmpty ? "Any occasion" : $0.capitalized).tag($0) } } }
                if let message { Section { Text(message).foregroundStyle(.secondary) } }
                ForEach(looks) { look in LookCard(look: look, saved: saved.contains(look.id), onSave: { await save(look) }, onWear: { await wear(look) }, onReject: { await reject(look) }, onPlan: { d in await plan(look, d) }) }
            }
            .navigationTitle("Style me")
            .toolbar {
                ToolbarItem(placement: .topBarLeading) { NavigationLink { SavedOutfitsView() } label: { Label("Saved outfits", systemImage: "bookmark") } }
                ToolbarItem(placement: .primaryAction) { Button { seed = Int.random(in: 1...10_000); Task { await load() } } label: { Label("Show other outfits", systemImage: "arrow.clockwise") } }
            }
            .overlay { if loading && looks.isEmpty { ProgressView() } }
            .onChange(of: occasion) { _, _ in Task { await load() } }
            .refreshable { await load() }
            .task { await load() }
    }

    private func load() async {
        loading = true; defer { loading = false }
        do {
            var q = ["count": "4", "seed": String(seed)]; if !occasion.isEmpty { q["occasion"] = occasion }; if let anchor { q["anchor"] = String(anchor.id) }
            let r: LooksResponse = try await APIClient.shared.get("/api/outfits/generate", query: q)
            looks = r.outfits; message = r.outfits.isEmpty ? (r.message ?? "Add a top, bottom and shoes to your wardrobe and OFTLY can suggest outfits.") : nil
        } catch { message = error.localizedDescription }
    }

    private func create(_ look: Look) async throws -> SavedOutfit {
        try await APIClient.shared.post("/api/outfits", body: OutfitSave(name: look.style?.title ?? "", itemIds: look.itemIds, reason: look.reason), idempotent: true)
    }
    private func save(_ look: Look) async { do { _ = try await create(look); saved.insert(look.id); message = nil } catch { message = error.localizedDescription } }
    /// "Not for me" is an explicit signal sent to the server; a suggestion that was merely shown is never counted as a preference.
    private func reject(_ look: Look) async {
        do {
            try await APIClient.shared.send("POST", "/api/feedback", body: FeedbackBody(itemIds: look.itemIds, action: "reject"))
            looks.removeAll { $0.id == look.id }; message = "Noted. Whether this changes later suggestions depends on your Style memory settings."
        } catch { message = error.localizedDescription }
    }
    private func plan(_ look: Look, _ date: Date) async {
        do {
            let o = try await create(look)
            let _: EmptyResponse = try await APIClient.shared.post("/api/calendar", body: PlanBody(date: date.localISO, outfitId: o.id, worn: false), idempotent: true)
            saved.insert(look.id); message = "Planned for \(date.formatted(.dateTime.day().month(.wide)))."; Haptics.success()
        } catch { message = error.localizedDescription }
    }
    private func wear(_ look: Look) async {
        do {
            let o = try await create(look)
            let _: EmptyResponse = try await APIClient.shared.post("/api/outfits/\(o.id)/wear", body: WearBody(date: Date().localISO), idempotent: true)
            saved.insert(look.id); message = "Recorded as worn today."
        } catch { message = error.localizedDescription }
    }
}

struct LookCard: View {
    let look: Look; let saved: Bool; let onSave: () async -> Void; let onWear: () async -> Void
    let onReject: () async -> Void; let onPlan: (Date) async -> Void
    @State private var planning = false
    @State private var date = Date()
    var body: some View {
        Section {
            ScrollView(.horizontal, showsIndicators: false) {
                HStack { ForEach(look.items) { g in RemoteImage(path: g.imagePath, label: g.name).frame(width: 110, height: 140).clipShape(RoundedRectangle(cornerRadius: 10)) } }
            }
            if let t = look.style?.title { Text(t).font(.oftlySubheading) }
            Text(look.items.map(\.name).joined(separator: ", ")).font(.subheadline)
            if let story = look.style?.story, !story.isEmpty { Text(story).font(.footnote).foregroundStyle(.secondary) }
            else if !look.reason.isEmpty { Text(look.reason).font(.footnote).foregroundStyle(.secondary) }
            HStack {
                Button("I wore this today") { Task { await onWear() } }.buttonStyle(PrimaryButtonStyle())
                Button(saved ? "Saved" : "Save") { Task { await onSave() } }.disabled(saved).buttonStyle(QuietButtonStyle())
            }.buttonStyle(.borderless)
            HStack {
                Button("Plan for a date") { planning = true }.buttonStyle(.bordered)
                Button("Not for me", role: .destructive) { Task { await onReject() } }.buttonStyle(.bordered)
            }.buttonStyle(.borderless)
        }
        .sheet(isPresented: $planning) {
            NavigationStack {
                DatePicker("Date", selection: $date, in: Date()..., displayedComponents: .date).datePickerStyle(.graphical).padding()
                    .navigationTitle("Plan this outfit").navigationBarTitleDisplayMode(.inline)
                    .toolbar { ToolbarItem(placement: .cancellationAction) { Button("Cancel") { planning = false } }
                               ToolbarItem(placement: .confirmationAction) { Button("Plan") { planning = false; Task { await onPlan(date) } } } }
            }.presentationDetents([.large])
        }
    }
}
