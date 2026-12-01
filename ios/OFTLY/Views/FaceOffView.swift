import SwiftUI

/// Face-Off: two different looks from the person's own wardrobe. The pick is saved and teaches Style Me; the engine's suggestion is labelled as only a suggestion.
struct FaceOffView: View {
    @State private var pair: FaceOffPair?
    @State private var past: [FaceOffPast] = []
    @State private var loading = true
    @State private var error: String?
    @State private var toast: String?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                MagHero(title: "Which look do you", emphasis: "prefer?", text: "Two different outfits from your own wardrobe. Your pick teaches Style Me what you like.")
                if let error { Text(error).foregroundStyle(Theme.danger) }
                if let toast { Text(toast).font(.footnote).foregroundStyle(Theme.mute) }
                if loading && pair == nil { ProgressView().frame(maxWidth: .infinity, minHeight: 240) }
                else if let p = pair {
                    if p.ok, let a = p.a, let b = p.b { contest(p, a, b) }
                    else {
                        VStack(alignment: .leading, spacing: 8) {
                            Text("Not enough variety yet").font(.oftlySubheading)
                            Text(p.message ?? "Add a few more pieces and try again.").foregroundStyle(Theme.mute)
                        }.oftlyCard()
                    }
                }
                SectionTitle("Your past picks")
                if past.isEmpty { Text("No picks yet.").foregroundStyle(Theme.mute) }
                else {
                    MenuGroup {
                        ForEach(Array(past.enumerated()), id: \.element.id) { i, p in
                            VStack(alignment: .leading, spacing: 2) {
                                Text(p.choice == "skip" ? "Skipped" : "You chose Look \(p.choice.uppercased())").font(.body.weight(.semibold)).foregroundStyle(Theme.ink)
                                Text("OFTLY suggested \(p.aiPick == "tie" ? "neither" : "Look \(p.aiPick.uppercased())")\(p.createdAt.map { " · " + String($0.prefix(10)) } ?? "")").font(.footnote).foregroundStyle(Theme.mute)
                            }.frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, 16).padding(.vertical, 12)
                            if i < past.count - 1 { Divider().overlay(Theme.line) }
                        }
                    }
                }
            }.padding(Theme.space)
        }
        .background(Theme.paper)
        .oftlyChrome()
        .refreshable { await draw(); await loadPast() }
        .task { await draw(); await loadPast() }
    }

    @ViewBuilder private func contest(_ p: FaceOffPair, _ a: FaceSide, _ b: FaceSide) -> some View {
        VStack(spacing: 12) {
            side("A", a, p)
            Text("VS").font(.oftlyCaption).foregroundStyle(Theme.mute).frame(maxWidth: .infinity).accessibilityHidden(true)
            side("B", b, p)
        }
        VStack(alignment: .leading, spacing: 4) {
            Text(p.aiPick == "tie" ? "Too close to call." : "OFTLY suggests Look \((p.aiPick ?? "").uppercased()).").font(.body.weight(.semibold))
            Text(p.reason ?? "").foregroundStyle(Theme.ink)
            Text("A recommendation from the scoring engine. Your choice is what is saved.").font(.footnote).foregroundStyle(Theme.mute)
        }.oftlyCard()
        Button("Skip") { Task { await choose("skip", p, a, b) } }.buttonStyle(QuietButtonStyle())
    }

    private func side(_ k: String, _ s: FaceSide, _ p: FaceOffPair) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("Look \(k)").font(.oftlyCaption).foregroundStyle(Theme.mute)
            LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 8), count: 2), spacing: 8) {
                ForEach(s.items.prefix(4)) { g in
                    RemoteImage(path: g.imagePath, label: g.name).aspectRatio(3.0 / 4.0, contentMode: .fit)
                        .background(Theme.sand).clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                }
            }
            if let t = s.style?.title { Text(t).font(.oftlySubheading).foregroundStyle(Theme.ink) }
            Text(s.items.map(\.name).joined(separator: ", ")).font(.footnote).foregroundStyle(Theme.mute)
            Button { Task { if let a = p.a, let b = p.b { await choose(k.lowercased(), p, a, b) } } } label: { Text("I prefer \(k)").frame(maxWidth: .infinity) }
                .buttonStyle(PrimaryButtonStyle())
        }.oftlyCard()
    }

    private func draw() async {
        loading = true; defer { loading = false }
        do { pair = try await APIClient.shared.get("/api/faceoff/pair", query: ["seed": String(Int.random(in: 1...999_999_999))]); error = nil }
        catch { self.error = error.localizedDescription }
    }
    private func loadPast() async { if let r: [FaceOffPast] = try? await APIClient.shared.get("/api/faceoffs") { past = r } }

    private func choose(_ choice: String, _ p: FaceOffPair, _ a: FaceSide, _ b: FaceSide) async {
        do {
            let body = FaceChoiceBody(a: a.itemIds, b: b.itemIds, aiPick: p.aiPick ?? "tie", choice: choice)
            let _: EmptyResponse = try await APIClient.shared.post("/api/faceoffs", body: body, idempotent: true)
            toast = choice == "skip" ? "Skipped." : "Saved. OFTLY will favour that look."
            if choice != "skip" { Haptics.success() }
            await draw(); await loadPast()
        } catch { self.error = error.localizedDescription }
    }
}
