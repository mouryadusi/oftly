import SwiftUI

/// Style Memory and colour-pair learning: switch it off, or forget one pairing. Learning is statistical, from the person's own wears, likes and skips.
struct MemoryView: View {
    @State private var memory: StyleMemory?
    @State private var error: String?
    @State private var confirmClear = false

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                PageHeader(eyebrow: "Personalisation", title: "Style", emphasis: "memory", subtitle: "Learning is statistical, from your own wears, likes and skips. Switch it off or forget a pairing at any time.")
                if let error { PremiumError(message: error) { Task { await load() } } }
                if let m = memory {
                    VStack(alignment: .leading, spacing: 8) {
                        Toggle("Learn which colours I pair", isOn: Binding(get: { m.preferences.learnColourPairs }, set: { v in Task { await patch(PrefsPatch(learnColourPairs: v, ignoredColourPairs: nil)) } })).tint(Theme.accent).font(.body.weight(.medium))
                        Text("A pairing only affects suggestions after \(m.colourMinObservations) observations from your own wears, likes and skips.").font(.footnote).foregroundStyle(Theme.mute)
                    }.softCard()
                    VStack(alignment: .leading, spacing: 10) {
                        SectionHeader(title: "Your colour pairings")
                        if m.colourPairs.isEmpty { PremiumEmpty(icon: "paintpalette", title: "Nothing yet", message: "Wear or like a few outfits and pairings appear here.").softCard(padding: 0) }
                        ForEach(m.colourPairs) { p in
                            HStack(spacing: 12) {
                                HStack(spacing: -6) { Circle().fill(ColourName.color(p.a)).frame(width: 26, height: 26); Circle().fill(ColourName.color(p.b)).frame(width: 26, height: 26) }
                                    .overlay(alignment: .center) { EmptyView() }.accessibilityHidden(true)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text("\(p.a.capitalized) with \(p.b)").font(.system(.subheadline, design: .serif).weight(.semibold)).foregroundStyle(Theme.ink)
                                    Text("\(p.lean.capitalized), \(p.observations) observations\(p.forgotten ? ", forgotten" : "")").font(.footnote).foregroundStyle(Theme.mute)
                                }
                                Spacer()
                                Button(p.forgotten ? "Use again" : "Forget") { Task { await toggle(p, m) } }.buttonStyle(QuietButtonStyle())
                            }.softCard().accessibilityElement(children: .combine)
                        }
                    }
                    VStack(alignment: .leading, spacing: 8) {
                        Button(role: .destructive) { confirmClear = true } label: { Text("Clear what OFTLY has learned").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle()).foregroundStyle(Theme.danger)
                        Text("Your garments, outfits and preferences stay.").font(.footnote).foregroundStyle(Theme.mute)
                    }
                } else if error == nil { Skeleton(height: 160) }
            }.padding(.horizontal, Atelier.gutter).padding(.vertical, Theme.space)
        }
        .background(Theme.paper)
        .navigationTitle("Style memory").navigationBarTitleDisplayMode(.inline)
        .confirmationDialog("Clear learned likes and skips?", isPresented: $confirmClear, titleVisibility: .visible) {
            Button("Clear", role: .destructive) { Task { do { try await APIClient.shared.send("DELETE", "/api/style-memory"); await load() } catch { self.error = error.localizedDescription } } }
        }
        .task { await load() }
        .refreshable { await load() }
    }

    private func load() async { do { memory = try await APIClient.shared.get("/api/style-memory"); error = nil } catch { self.error = error.localizedDescription } }

    private func patch(_ p: PrefsPatch) async {
        do { let _: EmptyResponse = try await APIClient.shared.put("/api/preferences", body: p); await load() } catch { self.error = error.localizedDescription }
    }

    private func toggle(_ p: ColourPair, _ m: StyleMemory) async {
        var ign = Set(m.preferences.ignoredColourPairs); if ign.contains(p.pair) { ign.remove(p.pair) } else { ign.insert(p.pair) }
        await patch(PrefsPatch(learnColourPairs: nil, ignoredColourPairs: Array(ign).sorted()))
    }
}
