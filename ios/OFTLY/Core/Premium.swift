import SwiftUI

// OFTLY "Atelier" design system, layer 2: the shared building blocks every screen uses so the whole app reads as one product.
// Rules: one display serif for titles, small tracked eyebrows, generous spacing, 18 pt continuous corners on cards and photographs,
// soft shadows (never heavy), capsule buttons, hairline #EEEEEE borders, near-black ink, motion only through `Motion` (Reduce Motion safe).

enum Atelier {
    static let cardRadius: CGFloat = 18
    static let imageRadius: CGFloat = 16
    static let gutter: CGFloat = 20
    static let section: CGFloat = 28
    static let shadow = Color.black.opacity(0.06)
}

/// Editorial page header: a small tracked eyebrow, a large serif title (optional italic tail) and one supporting line.
struct PageHeader: View {
    var eyebrow: String? = nil
    let title: String
    var emphasis: String? = nil
    var subtitle: String? = nil
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            if let eyebrow { Eyebrow(eyebrow) }
            Group {
                if let emphasis { Text(title + " ").foregroundStyle(Theme.ink) + Text(emphasis).italic().foregroundStyle(Theme.rose) }
                else { Text(title).foregroundStyle(Theme.ink) }
            }
            .font(.oftlyTitle).fixedSize(horizontal: false, vertical: true).accessibilityAddTraits(.isHeader)
            if let subtitle { Text(subtitle).font(.body).foregroundStyle(Theme.mute).fixedSize(horizontal: false, vertical: true) }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

/// Small uppercase label with letter-spacing.
struct Eyebrow: View {
    let text: String
    init(_ text: String) { self.text = text }
    var body: some View { Text(text.uppercased()).font(.system(size: 11, weight: .semibold)).tracking(1.4).foregroundStyle(Theme.mute) }
}

/// Section header with an optional trailing action ("See all").
struct SectionHeader: View {
    let title: String
    var action: String? = nil
    var perform: (() -> Void)? = nil
    var body: some View {
        HStack(alignment: .firstTextBaseline) {
            Text(title).font(.oftlyHeading).foregroundStyle(Theme.ink).accessibilityAddTraits(.isHeader)
            Spacer()
            if let action, let perform { Button(action, action: perform).font(.subheadline.weight(.medium)).foregroundStyle(Theme.mute).frame(minHeight: 44) }
        }
    }
}

struct SoftCard: ViewModifier {
    var padding: CGFloat = 16
    func body(content: Content) -> some View {
        content.padding(padding).frame(maxWidth: .infinity, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: Atelier.cardRadius, style: .continuous).fill(Theme.panel))
            .overlay(RoundedRectangle(cornerRadius: Atelier.cardRadius, style: .continuous).stroke(Theme.line, lineWidth: 1))
            .shadow(color: Atelier.shadow, radius: 14, y: 6)
    }
}
extension View {
    func softCard(padding: CGFloat = 16) -> some View { modifier(SoftCard(padding: padding)) }
    /// Photograph presentation: soft corners, hairline, light shadow.
    func photoFrame(radius: CGFloat = Atelier.imageRadius) -> some View {
        self.background(Theme.sand).clipShape(RoundedRectangle(cornerRadius: radius, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: radius, style: .continuous).stroke(Theme.line, lineWidth: 1))
            .shadow(color: Atelier.shadow, radius: 10, y: 4)
    }
}

/// Search field used on every screen that searches.
struct SearchField: View {
    @Binding var text: String
    let prompt: String
    var onSubmit: () -> Void = {}
    var body: some View {
        HStack(spacing: 10) {
            Image(systemName: "magnifyingglass").foregroundStyle(Theme.mute).accessibilityHidden(true)
            TextField(prompt, text: $text).submitLabel(.search).onSubmit(onSubmit).foregroundStyle(Theme.ink)
            if !text.isEmpty {
                Button { text = ""; onSubmit() } label: { Image(systemName: "xmark.circle.fill").foregroundStyle(Theme.mute) }
                    .accessibilityLabel("Clear search").frame(minWidth: 44, minHeight: 44)
            }
        }
        .padding(.horizontal, 14).frame(minHeight: 48)
        .background(Capsule().fill(Theme.paper2))
        .overlay(Capsule().stroke(Theme.line, lineWidth: 1))
    }
}

/// A finished empty state: icon, headline, a sentence, and (optionally) the one action that fixes it.
struct PremiumEmpty: View {
    let icon: String
    let title: String
    let message: String
    var action: String? = nil
    var perform: (() -> Void)? = nil
    var body: some View {
        VStack(spacing: 14) {
            Image(systemName: icon).font(.system(size: 30, weight: .light)).foregroundStyle(Theme.ink)
                .frame(width: 72, height: 72).background(Circle().fill(Theme.paper2)).overlay(Circle().stroke(Theme.line, lineWidth: 1)).accessibilityHidden(true)
            Text(title).font(.oftlyHeading).foregroundStyle(Theme.ink).multilineTextAlignment(.center).accessibilityAddTraits(.isHeader)
            Text(message).font(.subheadline).foregroundStyle(Theme.mute).multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)
            if let action, let perform { Button(action, action: perform).buttonStyle(PrimaryButtonStyle()).padding(.top, 4) }
        }
        .padding(.vertical, 36).padding(.horizontal, 28).frame(maxWidth: .infinity)
    }
}

/// A calm error with a retry (never a bare red line).
struct PremiumError: View {
    let message: String
    var retry: (() -> Void)? = nil
    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            Image(systemName: "exclamationmark.circle").foregroundStyle(Theme.danger).accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 8) {
                Text(message).font(.subheadline).foregroundStyle(Theme.ink).fixedSize(horizontal: false, vertical: true)
                if let retry { Button("Try again", action: retry).font(.subheadline.weight(.semibold)).foregroundStyle(Theme.accent).frame(minHeight: 44) }
            }
            Spacer(minLength: 0)
        }.padding(14).background(RoundedRectangle(cornerRadius: Atelier.imageRadius, style: .continuous).fill(Theme.paper2))
        .overlay(RoundedRectangle(cornerRadius: Atelier.imageRadius, style: .continuous).stroke(Theme.line, lineWidth: 1))
    }
}

/// "1 Choose · 2 Analyse · 3 Review · 4 Done" progress for multi-step flows.
struct StepIndicator: View {
    let steps: [String]
    let current: Int
    var body: some View {
        HStack(spacing: 6) {
            ForEach(Array(steps.enumerated()), id: \.offset) { i, s in
                HStack(spacing: 6) {
                    Text("\(i + 1)").font(.caption2.weight(.bold)).foregroundStyle(i <= current ? Theme.onAccent : Theme.mute)
                        .frame(width: 20, height: 20).background(Circle().fill(i <= current ? Theme.accent : Theme.paper2)).overlay(Circle().stroke(Theme.line, lineWidth: i <= current ? 0 : 1))
                    if i == current { Text(s).font(.footnote.weight(.semibold)).foregroundStyle(Theme.ink) }
                }
                if i < steps.count - 1 { Rectangle().fill(i < current ? Theme.accent : Theme.line).frame(height: 1).frame(maxWidth: .infinity) }
            }
        }
        .animation(Motion.off ? nil : .easeInOut(duration: 0.25), value: current)
        .accessibilityElement(children: .ignore).accessibilityLabel("Step \(current + 1) of \(steps.count): \(steps[min(current, steps.count - 1)])")
    }
}

/// A "photograph" for looks that only have a palette: layered tonal blocks with the title set on top. Honest: it is drawn from the look's own colours.
struct PaletteCover: View {
    let colours: [String]
    var title: String? = nil
    var height: CGFloat = 170
    var body: some View {
        let cols = colours.isEmpty ? ["grey"] : colours
        ZStack(alignment: .bottomLeading) {
            HStack(spacing: 0) { ForEach(Array(cols.enumerated()), id: \.offset) { _, c in Rectangle().fill(ColourName.color(c)) } }
            LinearGradient(colors: [.clear, .black.opacity(title == nil ? 0 : 0.32)], startPoint: .center, endPoint: .bottom)
            if let title {
                Text(title).font(.oftlySubheading).foregroundStyle(.white).shadow(color: .black.opacity(0.25), radius: 3, y: 1)
                    .padding(12).lineLimit(2).multilineTextAlignment(.leading)
            }
        }
        .frame(height: height).photoFrame()
        .accessibilityHidden(title == nil)
    }
}

/// Settings-style rows: icon tile, title, optional detail and a chevron.
struct IconRow: View {
    let icon: String
    let title: String
    var detail: String? = nil
    var tint: Color = Theme.ink
    var body: some View {
        HStack(spacing: 14) {
            Image(systemName: icon).font(.system(size: 16, weight: .medium)).foregroundStyle(tint)
                .frame(width: 36, height: 36).background(RoundedRectangle(cornerRadius: 10, style: .continuous).fill(Theme.paper2)).accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 2) {
                Text(title).font(.body.weight(.medium)).foregroundStyle(tint)
                if let detail { Text(detail).font(.footnote).foregroundStyle(Theme.mute).fixedSize(horizontal: false, vertical: true) }
            }
            Spacer(minLength: 8)
            Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(Theme.mute.opacity(0.7)).accessibilityHidden(true)
        }
        .padding(.horizontal, 14).padding(.vertical, 10).frame(minHeight: 56).contentShape(Rectangle())
    }
}

struct RowGroup<Content: View>: View {
    var title: String? = nil
    @ViewBuilder var content: () -> Content
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            if let title { Eyebrow(title).padding(.leading, 4) }
            VStack(spacing: 0) { content() }
                .background(RoundedRectangle(cornerRadius: Atelier.cardRadius, style: .continuous).fill(Theme.panel))
                .overlay(RoundedRectangle(cornerRadius: Atelier.cardRadius, style: .continuous).stroke(Theme.line, lineWidth: 1))
                .clipShape(RoundedRectangle(cornerRadius: Atelier.cardRadius, style: .continuous))
                .shadow(color: Atelier.shadow, radius: 12, y: 5)
        }
    }
}

/// Inset divider for RowGroup rows.
struct RowDivider: View { var body: some View { Divider().overlay(Theme.line).padding(.leading, 64) } }

/// Initials avatar.
struct Avatar: View {
    let name: String
    var size: CGFloat = 64
    var body: some View {
        Text(String(name.prefix(1)).uppercased()).font(.fraunces(size * 0.42, "Medium", relativeTo: .title)).foregroundStyle(Theme.onAccent)
            .frame(width: size, height: size).background(Circle().fill(Theme.accent)).accessibilityHidden(true)
    }
}

/// Success toast shown at the top of a screen for a moment (adding a garment, saving an outfit).
struct Toast: View {
    let text: String
    var body: some View {
        Label(text, systemImage: "checkmark.circle.fill").font(.subheadline.weight(.semibold)).foregroundStyle(Theme.onAccent)
            .padding(.horizontal, 16).padding(.vertical, 12).background(Capsule().fill(Theme.accent))
            .shadow(color: .black.opacity(0.15), radius: 10, y: 4).accessibilityAddTraits(.isStaticText)
    }
}

// MARK: - Closet and home building blocks (R4 correction)

/// The one garment card used everywhere a garment is shown (closet grid, home rails): a studio-lit portrait photograph, a serif name,
/// a colour dot with the category, and how often it was worn. Favourite and status are badges on the photograph.
struct GarmentCard: View {
    let garment: Garment
    var width: CGFloat? = nil
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            RemoteImage(path: garment.imagePath, label: "").aspectRatio(3.0 / 4.0, contentMode: .fit)
                .frame(width: width)
                .background(LinearGradient(colors: [Theme.paper2, Theme.sand], startPoint: .top, endPoint: .bottom))
                .clipShape(RoundedRectangle(cornerRadius: 20, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 20, style: .continuous).stroke(Theme.line, lineWidth: 1))
                .shadow(color: Atelier.shadow, radius: 10, y: 5)
                .overlay(alignment: .topTrailing) {
                    if garment.favorite {
                        Image(systemName: "heart.fill").font(.caption.weight(.bold)).foregroundStyle(Theme.rose)
                            .frame(width: 28, height: 28).background(Circle().fill(Theme.paper.opacity(0.94))).padding(8)
                    }
                }
                .overlay(alignment: .bottomLeading) {
                    if garment.status != "available" {
                        Text(garment.status.capitalized).font(.caption2.weight(.semibold)).foregroundStyle(Theme.onAccent)
                            .padding(.horizontal, 9).padding(.vertical, 4).background(Capsule().fill(Theme.accent)).padding(8)
                    }
                }
                .overlay(alignment: .bottomTrailing) {
                    if (A11yGlobal.s["cvd"] ?? "off") != "off", !garment.primaryColor.isEmpty {
                        Text(garment.primaryColor.capitalized).font(.caption2.weight(.semibold)).foregroundStyle(Theme.ink)
                            .padding(.horizontal, 8).padding(.vertical, 4).background(Capsule().fill(Theme.paper.opacity(0.94))).padding(8)
                    }
                }
            VStack(alignment: .leading, spacing: 3) {
                Text(garment.name).font(.system(.subheadline, design: .serif).weight(.semibold)).foregroundStyle(Theme.ink).lineLimit(1)
                HStack(spacing: 6) {
                    if !garment.primaryColor.isEmpty { Circle().fill(ColourName.color(garment.primaryColor)).frame(width: 9, height: 9).overlay(Circle().stroke(Theme.line, lineWidth: 1)).accessibilityHidden(true) }
                    Text(garment.categoryLabel ?? garment.category.capitalized).font(.caption).foregroundStyle(Theme.mute).lineLimit(1)
                }
                if let n = garment.wearCount { Text(n == 0 ? "Not worn yet" : "Worn \(n)×").font(.caption2).foregroundStyle(Theme.mute) }
            }.padding(.horizontal, 2)
        }
        .frame(width: width)
    }
}

/// Capsule segmented control (replaces rows of chips where exactly one choice is always active).
struct SegmentPill<T: Hashable>: View {
    let items: [T]
    let title: (T) -> String
    @Binding var selection: T
    var body: some View {
        HStack(spacing: 4) {
            ForEach(items, id: \.self) { i in
                Button { selection = i } label: {
                    Text(title(i)).font(.subheadline.weight(.semibold)).foregroundStyle(selection == i ? Theme.onAccent : Theme.ink)
                        .frame(maxWidth: .infinity, minHeight: 40).background(Capsule().fill(selection == i ? Theme.accent : Color.clear))
                }.buttonStyle(.plain).accessibilityAddTraits(selection == i ? [.isSelected] : [])
            }
        }
        .padding(4).background(Capsule().fill(Theme.paper2)).overlay(Capsule().stroke(Theme.line, lineWidth: 1))
        .animation(Motion.off ? nil : .easeInOut(duration: 0.2), value: selection)
    }
}

/// Round icon over a short label: Home's quick actions. Wrap in a Button or NavigationLink.
struct QuickAction: View {
    let icon: String
    let title: String
    var body: some View {
        VStack(spacing: 8) {
            Image(systemName: icon).font(.system(size: 20, weight: .regular)).foregroundStyle(Theme.ink)
                .frame(width: 58, height: 58).background(Circle().fill(Theme.paper2)).overlay(Circle().stroke(Theme.line, lineWidth: 1)).accessibilityHidden(true)
            Text(title).font(.caption.weight(.medium)).foregroundStyle(Theme.ink).multilineTextAlignment(.center)
        }.frame(maxWidth: .infinity, minHeight: 44).contentShape(Rectangle())
    }
}

/// A labelled text field in the app's own style (replaces Form rows).
struct LabeledField: View {
    let title: String
    @Binding var text: String
    var prompt: String = ""
    var keyboard: UIKeyboardType = .default
    var lowercase = false
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Eyebrow(title)
            TextField(prompt, text: $text).keyboardType(keyboard).textInputAutocapitalization(lowercase ? .never : .sentences).autocorrectionDisabled(lowercase)
                .foregroundStyle(Theme.ink).padding(.horizontal, 14).frame(minHeight: 48)
                .background(RoundedRectangle(cornerRadius: 14, style: .continuous).fill(Theme.paper2))
                .overlay(RoundedRectangle(cornerRadius: 14, style: .continuous).stroke(Theme.line, lineWidth: 1))
        }
    }
}

/// Horizontal rail of fixed-width items with the app's standard gutter.
struct Rail<Content: View>: View {
    @ViewBuilder var content: () -> Content
    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) { HStack(alignment: .top, spacing: 14) { content() }.padding(.horizontal, Atelier.gutter) }
            .padding(.horizontal, -Atelier.gutter)
    }
}
