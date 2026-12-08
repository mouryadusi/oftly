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
            VStack(alignment: .leading, spacing: Atelier.section) {
                PageHeader(eyebrow: "Face-Off", title: "Which look do you", emphasis: "prefer?", subtitle: "Two different outfits from your own wardrobe. Your pick teaches Style Me what you like.")
                if let error { PremiumError(message: error) { Task { await draw() } } }
                if let toast { Toast(text: toast) }
                if loading && pair == nil { Skeleton(height: 320) }
                else if let p = pair {
                    if p.ok, let a = p.a, let b = p.b { contest(p, a, b) }
                    else { PremiumEmpty(icon: "square.on.square", title: "Not enough variety yet", message: p.message ?? "Add a few more pieces and try again.").softCard(padding: 0) }
                }
                VStack(alignment: .leading, spacing: 10) {
                    SectionHeader(title: "Your past picks")
                    if past.isEmpty { Text("No picks yet.").font(.subheadline).foregroundStyle(Theme.mute) }
                    else {
                        RowGroup {
                            ForEach(Array(past.enumerated()), id: \.element.id) { i, p in
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(p.choice == "skip" ? "Skipped" : "You chose Look \(p.choice.uppercased())").font(.body.weight(.medium)).foregroundStyle(Theme.ink)
                                    Text("OFTLY suggested \(p.aiPick == "tie" ? "neither" : "Look \(p.aiPick.uppercased())")\(p.createdAt.map { " · " + String($0.prefix(10)) } ?? "")").font(.footnote).foregroundStyle(Theme.mute)
                                }.frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, 16).padding(.vertical, 12)
                                if i < past.count - 1 { Divider().overlay(Theme.line).padding(.leading, 16) }
                            }
                        }
                    }
                }
            }.padding(.horizontal, Atelier.gutter).padding(.vertical, Theme.space)
        }
        .background(Theme.paper)
        .oftlyChrome()
        .refreshable { await draw(); await loadPast() }
        .task { await draw(); await loadPast() }
    }

    @ViewBuilder private func contest(_ p: FaceOffPair, _ a: FaceSide, _ b: FaceSide) -> some View {
        VStack(spacing: 14) {
            side("A", a, p)
            HStack { Rectangle().fill(Theme.line).frame(height: 1); Text("VS").font(.system(size: 12, weight: .semibold, design: .serif)).foregroundStyle(Theme.mute); Rectangle().fill(Theme.line).frame(height: 1) }.accessibilityHidden(true)
            side("B", b, p)
        }
        VStack(alignment: .leading, spacing: 6) {
            Eyebrow("Engine suggestion")
            Text(p.aiPick == "tie" ? "Too close to call." : "OFTLY suggests Look \((p.aiPick ?? "").uppercased()).").font(.system(.title3, design: .serif).weight(.medium)).foregroundStyle(Theme.ink)
            Text(p.reason ?? "").font(.subheadline).foregroundStyle(Theme.ink)
            Text("A recommendation from the scoring engine. Your choice is what is saved.").font(.footnote).foregroundStyle(Theme.mute)
        }.softCard()
        Button("Skip this pair") { Task { await choose("skip", p, a, b) } }.buttonStyle(QuietButtonStyle())
    }

    private func side(_ k: String, _ s: FaceSide, _ p: FaceOffPair) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            Eyebrow("Look \(k)")
            LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 8), count: 2), spacing: 8) {
                ForEach(s.items.prefix(4)) { g in
                    RemoteImage(path: g.imagePath, label: g.name).aspectRatio(3.0 / 4.0, contentMode: .fit).photoFrame(radius: 16)
                }
            }
            if let t = s.style?.title { Text(t).font(.system(.title3, design: .serif).weight(.medium)).foregroundStyle(Theme.ink) }
            Text(s.items.map(\.name).joined(separator: ", ")).font(.footnote).foregroundStyle(Theme.mute)
            Button { Task { if let a = p.a, let b = p.b { await choose(k.lowercased(), p, a, b) } } } label: { Text("I prefer \(k)").frame(maxWidth: .infinity) }
                .buttonStyle(PrimaryButtonStyle())
        }.softCard()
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
