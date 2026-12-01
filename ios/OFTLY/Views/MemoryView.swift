import SwiftUI

/// Style Memory and colour-pair learning: switch it off, or forget one pairing. Learning is statistical, from the person's own wears, likes and skips.
struct MemoryView: View {
    @State private var memory: StyleMemory?
    @State private var error: String?
    @State private var confirmClear = false

    var body: some View {
        Group {
            List {
                if let error { Text(error).foregroundStyle(Theme.danger) }
                if let m = memory {
                    Section { Toggle("Learn which colours I pair", isOn: Binding(get: { m.preferences.learnColourPairs }, set: { v in Task { await patch(PrefsPatch(learnColourPairs: v, ignoredColourPairs: nil)) } })) }
                        footer: { Text("A pairing only affects suggestions after \(m.colourMinObservations) observations from your own wears, likes and skips.") }
                    Section("Your colour pairings") {
                        if m.colourPairs.isEmpty { Text("Nothing yet. Wear or like a few outfits and pairings appear here.").foregroundStyle(Theme.mute) }
                        ForEach(m.colourPairs) { p in
                            HStack {
                                VStack(alignment: .leading) {
                                    Text("\(p.a.capitalized) with \(p.b)").font(.headline)
                                    Text("\(p.lean.capitalized), \(p.observations) observations\(p.forgotten ? ", forgotten" : "")").font(.footnote).foregroundStyle(Theme.mute)
                                }
                                Spacer()
                                Button(p.forgotten ? "Use again" : "Forget") { Task { await toggle(p, m) } }.buttonStyle(.bordered)
                            }.accessibilityElement(children: .combine)
                        }
                    }
                    Section { Button("Clear what OFTLY has learned", role: .destructive) { confirmClear = true } } footer: { Text("Your garments, outfits and preferences stay.") }
                } else if error == nil { ProgressView() }
            }
            .scrollContentBackground(.hidden).background(Theme.paper).tint(Theme.accent)
            .navigationTitle("Style memory")
            .confirmationDialog("Clear learned likes and skips?", isPresented: $confirmClear, titleVisibility: .visible) {
                Button("Clear", role: .destructive) { Task { do { try await APIClient.shared.send("DELETE", "/api/style-memory"); await load() } catch { self.error = error.localizedDescription } } }
            }
            .task { await load() }
            .refreshable { await load() }
        }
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
