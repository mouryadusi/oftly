import SwiftUI

/// Ask the stylist: a rule-based request (not a language model). It reads an occasion, a direction or one of your own pieces and builds outfits from clothes you own.
struct AskView: View {
    @State private var text: String
    @State private var model: LooksModel
    @State private var run = 0
    init(initial: String) { _text = State(initialValue: initial); _model = State(initialValue: LooksModel(.ask(initial))) }

    private let suggestions = ["Create an elegant dinner-date outfit", "Create a weekend outfit using clothes I already own", "Suggest a more casual version"]

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                MagHero(title: "Ask for a", emphasis: "look", text: "Say the occasion, a direction (more casual, more elegant) or one of your own items. This stylist is rule-based, not a language model.")
                HStack(spacing: 8) {
                    TextField("Style my white shirt for work", text: $text).submitLabel(.go).onSubmit(submit)
                        .padding(.horizontal, 14).frame(minHeight: Theme.minTap)
                        .background(RoundedRectangle(cornerRadius: Theme.buttonRadius, style: .continuous).fill(Theme.panel))
                        .overlay(RoundedRectangle(cornerRadius: Theme.buttonRadius, style: .continuous).stroke(Theme.line, lineWidth: 1))
                    Button("Style it", action: submit).buttonStyle(PrimaryButtonStyle())
                }
                ScrollView(.horizontal, showsIndicators: false) { HStack(spacing: 8) { ForEach(suggestions, id: \.self) { s in Chip(title: s, selected: false) { text = s; submit() } } } }
                Results(model: model).id(run)
            }.padding(Theme.space)
        }
        .background(Theme.paper)
        .navigationTitle("Ask").navigationBarTitleDisplayMode(.inline)
    }

    private func submit() {
        let t = text.trimmingCharacters(in: .whitespacesAndNewlines); guard !t.isEmpty else { return }
        model = LooksModel(.ask(t)); run += 1
    }

    private struct Results: View {
        @ObservedObject var model: LooksModel
        var body: some View {
            VStack(alignment: .leading, spacing: 12) {
                if !model.understood.isEmpty { Text("Understood: " + model.understood.joined(separator: ", ")).font(.footnote).foregroundStyle(Theme.mute) }
                LooksList(model: model)
            }.task { await model.load() }
        }
    }
}
