import SwiftUI

/// Accessibility presets and fine-tuning. Kept on this device only. Text size, bold, spacing, dimming and motion apply at once;
/// colour changes (contrast, colour-vision palette, warm theme) are applied to the whole app when you leave this screen, and shown live in the preview.
@MainActor
struct AccessibilityView: View {
    @ObservedObject private var store = A11yStore.shared
    @State private var duration: TimeInterval = 0
    @State private var confirmReset = false

    private let durations: [(String, TimeInterval)] = [("Until I change it", 0), ("For 1 hour", 3600), ("For 1 day", 86_400), ("For 1 week", 604_800)]
    private var groups: [String] { var seen: [String] = []; for p in A11yCatalog.presets where !seen.contains(p.group) { seen.append(p.group) }; return seen }

    private let fields: [(String, String, [(String, String)])] = [
        ("theme", "Theme", [("system", "Match my iPhone"), ("light", "Light"), ("dark", "Dark"), ("warm", "Warm night")]),
        ("contrast", "Contrast", [("normal", "Standard"), ("high", "High"), ("max", "Maximum")]),
        ("text", "Text size", [("100", "Standard"), ("115", "115%"), ("130", "130%"), ("150", "150%"), ("175", "175%")]),
        ("dim", "Dim screen", [("0", "Off"), ("10", "10%"), ("20", "20%"), ("30", "30%")]),
        ("cvd", "Colour support", [("off", "Off"), ("protan", "Protan (red-weak)"), ("deutan", "Deutan (green-weak)"), ("tritan", "Tritan (blue-weak)"), ("achroma", "No colour")]),
        ("font", "Typeface", [("editorial", "OFTLY editorial"), ("readable", "Plain, highly legible")]),
        ("lh", "Line spacing", [("normal", "Standard"), ("relaxed", "Relaxed"), ("loose", "Loose")]),
        ("spacing", "Letter and word spacing", [("normal", "Standard"), ("wide", "Wide"), ("wider", "Wider")]),
        ("width", "Line length", [("normal", "Standard"), ("narrow", "Short lines")]),
        ("motion", "Animation", [("system", "Match my iPhone"), ("reduce", "Reduced"), ("none", "Off")]),
        ("targets", "Button and tap size", [("normal", "Standard"), ("large", "Large"), ("xl", "Extra large")]),
    ]

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: Atelier.section) {
                PageHeader(eyebrow: "Accessibility", title: "Make OFTLY", emphasis: "fit you", subtitle: "Presets are convenience starting points. They are not medical advice, a medical device or clinically validated. They combine, and you can fine-tune each setting. Nothing leaves this iPhone.")
                VStack(alignment: .leading, spacing: 8) { Eyebrow("Preview"); preview.id(store.settings.description) }
                VStack(alignment: .leading, spacing: 8) {
                    Eyebrow("Presets last")
                    Picker("How long", selection: $duration) { ForEach(durations, id: \.1) { Text($0.0).tag($0.1) } }.pickerStyle(.menu).tint(Theme.ink).softCard()
                    if let u = store.until { Text("A temporary preset ends \(u.formatted(date: .abbreviated, time: .shortened)), then your earlier settings return.").font(.footnote).foregroundStyle(Theme.mute) }
                }
                ForEach(groups, id: \.self) { g in
                    RowGroup(title: g) {
                        let list = A11yCatalog.presets.filter { $0.group == g }
                        ForEach(Array(list.enumerated()), id: \.element.id) { i, p in
                            Button { store.toggle(p.id, for: duration); Haptics.tap() } label: {
                                HStack(alignment: .top, spacing: 12) {
                                    Image(systemName: store.isActive(p.id) ? "checkmark.circle.fill" : "circle").foregroundStyle(store.isActive(p.id) ? Theme.accent : Theme.mute).font(.title3).accessibilityHidden(true)
                                    VStack(alignment: .leading, spacing: 2) {
                                        Text(p.title).foregroundStyle(Theme.ink).font(.body.weight(.semibold))
                                        Text(p.detail).font(.footnote).foregroundStyle(Theme.mute).multilineTextAlignment(.leading)
                                    }
                                    Spacer(minLength: 0)
                                }.padding(14).frame(minHeight: 56).contentShape(Rectangle())
                            }.buttonStyle(.plain)
                            .accessibilityAddTraits(store.isActive(p.id) ? [.isSelected] : [])
                            if i < list.count - 1 { Divider().overlay(Theme.line).padding(.leading, 14) }
                        }
                    }
                }
                VStack(alignment: .leading, spacing: 8) {
                    RowGroup(title: "Fine-tune") {
                        ForEach(Array(fields.enumerated()), id: \.element.0) { i, f in
                            Picker(f.1, selection: Binding(get: { store.value(f.0) }, set: { store.setOverride(f.0, $0) })) { ForEach(f.2, id: \.0) { Text($0.1).tag($0.0) } }
                                .tint(Theme.ink).padding(.horizontal, 14).frame(minHeight: 52)
                            Divider().overlay(Theme.line).padding(.leading, 14)
                        }
                        Toggle("Bold text", isOn: Binding(get: { store.value("bold") == "on" }, set: { store.setOverride("bold", $0 ? "on" : "off") })).tint(Theme.accent).padding(.horizontal, 14).frame(minHeight: 52)
                        Divider().overlay(Theme.line).padding(.leading, 14)
                        Toggle("Always underline links", isOn: Binding(get: { store.value("links") == "underline" }, set: { store.setOverride("links", $0 ? "underline" : "normal") })).tint(Theme.accent).padding(.horizontal, 14).frame(minHeight: 52)
                        Divider().overlay(Theme.line).padding(.leading, 14)
                        Toggle("Simple view (hide extras)", isOn: Binding(get: { store.value("simple") == "on" }, set: { store.setOverride("simple", $0 ? "on" : "off") })).tint(Theme.accent).padding(.horizontal, 14).frame(minHeight: 52)
                    }
                    Text("Colour support swaps the interface colours for a palette that does not depend on red or green, and shows colour names on every item. It changes OFTLY’s own screens, not your garment photos. iPhone’s own Larger Text, Bold Text, Increase Contrast, Reduce Motion and VoiceOver settings are honoured as well.").font(.footnote).foregroundStyle(Theme.mute)
                }
                Button(role: .destructive) { confirmReset = true } label: { Text("Reset all accessibility settings").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle()).foregroundStyle(Theme.danger)
            }.padding(.horizontal, Atelier.gutter).padding(.vertical, Theme.space)
        }
        .background(Theme.paper).tint(Theme.accent)
        .navigationTitle("Accessibility").navigationBarTitleDisplayMode(.inline)
        .confirmationDialog("Reset every preset and setting to the defaults?", isPresented: $confirmReset, titleVisibility: .visible) {
            Button("Reset", role: .destructive) { store.resetAll() }
        }
        .onDisappear { store.applyColours() }
    }

    /// A small sample drawn with the current palette so colour changes are visible before leaving the screen.
    private var preview: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Your closet").font(.system(.title3, design: .serif).weight(.medium)).foregroundStyle(Theme.ink)
            Text("White linen shirt · navy trousers").foregroundStyle(Theme.mute)
            HStack(spacing: 8) { ForEach(["navy", "olive", "burgundy", "beige"], id: \.self) { c in Circle().fill(ColourName.color(c)).frame(width: 22, height: 22) } }
            Text("Heart, saved").foregroundStyle(Theme.rose)
            Button("Primary button") {}.buttonStyle(PrimaryButtonStyle()).allowsHitTesting(false)
        }
        .padding(12).frame(maxWidth: .infinity, alignment: .leading)
        .background(RoundedRectangle(cornerRadius: Atelier.cardRadius, style: .continuous).fill(Theme.paper))
        .overlay(RoundedRectangle(cornerRadius: Atelier.cardRadius, style: .continuous).stroke(Theme.line, lineWidth: 1))
        .accessibilityElement(children: .ignore).accessibilityLabel("Preview of the current colours and text")
    }
}
