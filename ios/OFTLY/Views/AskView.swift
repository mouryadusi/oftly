import SwiftUI

/// Ask the stylist: a rule-based request (not a language model). It reads an occasion, a direction or one of your own pieces and builds outfits from clothes you own.
struct AskView: View {
    @State private var text: String
    @State private var model: LooksModel
    @State private var run = 0
    init(initial: String) { _text = State(initialValue: initial); _asked = State(initialValue: !initial.isEmpty); _model = State(initialValue: LooksModel(.ask(initial))) }

    private let suggestions = ["Create an elegant dinner-date outfit", "Create a weekend outfit using clothes I already own", "Suggest a more casual version"]
    @State private var asked: Bool

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                PageHeader(eyebrow: "Stylist", title: "Ask for a", emphasis: "look", subtitle: "Say the occasion, a direction (more casual, more elegant) or one of your own pieces. Outfits are built only from clothes you own. This stylist is rule-based, not a language model.")
                SearchField(text: $text, prompt: "Style my white shirt for work") { submit() }
                ScrollView(.horizontal, showsIndicators: false) { HStack(spacing: 8) { ForEach(suggestions, id: \.self) { s in Chip(title: s, selected: false) { text = s; submit() } } } }
                if asked { Results(model: model).id(run).transition(.opacity) }
                else { PremiumEmpty(icon: "sparkles", title: "What are you dressing for?", message: "Pick a suggestion above or type your own request. Nothing runs until you ask.") }
            }.padding(.horizontal, Atelier.gutter).padding(.vertical, Theme.space)
        }
        .background(Theme.paper)
        .navigationTitle("Stylist").navigationBarTitleDisplayMode(.inline)
    }

    private func submit() {
        let t = text.trimmingCharacters(in: .whitespacesAndNewlines); guard !t.isEmpty else { return }
        model = LooksModel(.ask(t)); run += 1; asked = true
    }

    private struct Results: View {
        @ObservedObject var model: LooksModel
        var body: some View {
            VStack(alignment: .leading, spacing: 12) {
                if !model.understood.isEmpty {
                    VStack(alignment: .leading, spacing: 4) { Eyebrow("Understood"); Text(model.understood.joined(separator: ", ")).font(.subheadline).foregroundStyle(Theme.ink) }.softCard()
                }
                LooksList(model: model)
            }.task { await model.load() }
        }
    }
}
