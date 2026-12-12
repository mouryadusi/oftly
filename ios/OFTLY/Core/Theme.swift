import SwiftUI
import UIKit

/// OFTLY design tokens. They mirror the web "Atelier" palette in frontend/atelier.css (Warm Ivory page, Soft Beige secondary, Pure White panels, Deep Charcoal ink, Muted Taupe and Sage as text-safe darker inks, Soft Grey). tests/test_design_tokens.py pins the two together.
/// Headings use Fraunces (bundled, OFL licence); body text uses the system font, exactly as the website does on iPhone.
enum Theme {
    static let paper = Color.dynamic(light: 0xF5F1EB, dark: 0x1C1A17, role: .paper)       // --bg
    static let paper2 = Color.dynamic(light: 0xE8DED1, dark: 0x24211D)      // --bg2
    static let panel = Color.dynamic(light: 0xFFFFFF, dark: 0x26231F)       // --panel
    static let ink = Color.dynamic(light: 0x292722, dark: 0xF5F1EB, role: .ink)         // --ink
    static let mute = Color.dynamic(light: 0x625B50, dark: 0xBDB4A6, role: .mute)        // --mute
    static let line = Color.dynamic(light: 0xDCD2C5, dark: 0x3A352F, role: .line)        // --line
    static let sand = Color.dynamic(light: 0xEAE8E4, dark: 0x302C27)        // --sand
    static let accent = Color.dynamic(light: 0x292722, dark: 0xF5F1EB, role: .accent)      // --accent (near-black ink; the plum is retired)
    static let onAccent = Color.dynamic(light: 0xF5F1EB, dark: 0x1C1A17)    // --on-accent
    static let rose = Color.dynamic(light: 0x6E5441, dark: 0xC9AE97, role: .rose)        // --rose (deepened from #BB8288, which was only 2.9:1 on ivory; now 5.7:1)
    static let sage = Color.dynamic(light: 0x56604B, dark: 0xA9B79A, role: .sage)        // --sage (deepened for text contrast)
    static let gold = Color.dynamic(light: 0x6E5441, dark: 0xC9AE97)        // --gold: the hanger hook in the mark, small highlights
    static let danger = Color.dynamic(light: 0x8E2F2A, dark: 0xF0A39D)
    static let ok = Color.dynamic(light: 0x56604B, dark: 0xA9B79A)

    static let space: CGFloat = 16
    static let radius: CGFloat = 16
    static let buttonRadius: CGFloat = 12
    /// 48 pt, larger when the person chose bigger tap targets in Accessibility.
    static var minTap: CGFloat { switch A11yGlobal.s["targets"] { case "xl": return 68; case "large": return 56; default: return 48 } }
}

extension Color {
    /// A colour that changes with light or dark appearance. Values are 0xRRGGBB.
    static func dynamic(light: UInt32, dark: UInt32, role: A11yPalette.Role? = nil) -> Color {
        Color(UIColor { trait in
            let isDark = trait.userInterfaceStyle == .dark
            let v = role.flatMap { A11yPalette.override($0, dark: isDark) } ?? (isDark ? dark : light)
            return UIColor(red: CGFloat((v >> 16) & 0xFF) / 255, green: CGFloat((v >> 8) & 0xFF) / 255, blue: CGFloat(v & 0xFF) / 255, alpha: 1)
        })
    }
}

/// Fraunces files live in Resources/Fonts and are registered through UIAppFonts. If a file is ever missing, SwiftUI falls back to the system font.
extension Font {
    static func fraunces(_ size: CGFloat, _ weight: String = "Medium", relativeTo style: Font.TextStyle = .title) -> Font {
        // "Highly legible" typeface option (dyslexia preset): the plain system face instead of the editorial serif.
        if A11yGlobal.s["font"] == "readable" { return .system(style, design: .default).weight(weight == "Italic" ? .regular : .semibold) }
        return Font.custom("Fraunces-\(weight)", size: size, relativeTo: style)
    }
    static var oftlyHero: Font { fraunces(38, "Medium", relativeTo: .largeTitle) }
    static var oftlyTitle: Font { fraunces(32, "Medium", relativeTo: .largeTitle) }
    static var oftlyHeading: Font { fraunces(24, "Medium", relativeTo: .title2) }
    static var oftlySubheading: Font { fraunces(19, "SemiBold", relativeTo: .title3) }
    static var oftlyTagline: Font { fraunces(17, "Italic", relativeTo: .body) }
    static var oftlyWordmark: Font { fraunces(22, "SemiBold", relativeTo: .title2) }
    static var oftlyCaption: Font { .system(.caption, design: .default).weight(.semibold) }
}

/// Primary button: Deep Plum, white text, 14 pt corners, 48 pt tall.
struct PrimaryButtonStyle: ButtonStyle {
    @Environment(\.isEnabled) private var enabled
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.body.weight(.semibold)).foregroundStyle(Theme.onAccent)
            .frame(minHeight: Theme.minTap).padding(.horizontal, 20)
            .background(Capsule().fill(Theme.accent.opacity(enabled ? 1 : 0.35)))
            .shadow(color: enabled ? Atelier.shadow : .clear, radius: 8, y: 4)
            .opacity(configuration.isPressed ? 0.85 : 1)
            .scaleEffect(configuration.isPressed && Motion.moves(reduceMotion) ? 0.98 : 1)
            .animation(Motion.moves(reduceMotion) ? .spring(response: 0.25, dampingFraction: 0.8) : nil, value: configuration.isPressed)
    }
}

/// Secondary button: white, hairline border.
struct QuietButtonStyle: ButtonStyle {
    @Environment(\.isEnabled) private var enabled
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.body.weight(.medium)).foregroundStyle(Theme.ink.opacity(enabled ? 1 : 0.4))
            .frame(minHeight: Theme.minTap).padding(.horizontal, 18)
            .background(Capsule().fill(Theme.panel))
            .overlay(Capsule().stroke(Theme.ink.opacity(0.18), lineWidth: 1))
            .opacity(configuration.isPressed ? 0.8 : 1)
    }
}

/// Text-only button (website .btn.ghost / .link).
struct GhostButtonStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label.font(.subheadline.weight(.medium)).foregroundStyle(Theme.accent)
            .underline(A11yGlobal.s["links"] == "underline")
            .frame(minHeight: max(44, Theme.minTap)).opacity(configuration.isPressed ? 0.6 : 1)
    }
}

/// A rounded filter chip (website .chip, .on = selected).
struct Chip: View {
    let title: String
    let selected: Bool
    let action: () -> Void
    var body: some View {
        Button(action: action) {
            Text(title).font(.subheadline.weight(.medium)).lineLimit(1)
                .foregroundStyle(selected ? Theme.onAccent : Theme.ink)
                .padding(.horizontal, 16).frame(minHeight: 40)
                .background(Capsule().fill(selected ? Theme.accent : Theme.paper2))
                .overlay(Capsule().stroke(selected ? Color.clear : Theme.line, lineWidth: 1))
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(selected ? [.isSelected] : [])
    }
}

/// The OFTLY mark v2 (ring, gold hanger hook, solid centre), drawn as paths. Same geometry as frontend/brand/mark.svg (64 x 64).
struct BrandMark: View {
    var size: CGFloat = 28
    var body: some View {
        Canvas { ctx, canvas in
            let s: CGFloat = min(canvas.width, canvas.height) / 64
            var ring = Path()
            ring.addEllipse(in: CGRect(x: (32 - 18.5) * s, y: (41 - 18.5) * s, width: 37 * s, height: 37 * s))
            ctx.stroke(ring, with: .color(Theme.ink), lineWidth: 3.5 * s)
            ctx.fill(Path(ellipseIn: CGRect(x: (32 - 5) * s, y: (41 - 5) * s, width: 10 * s, height: 10 * s)), with: .color(Theme.accent))
            var hook = Path()
            hook.move(to: CGPoint(x: 32 * s, y: 22.5 * s))
            hook.addLine(to: CGPoint(x: 32 * s, y: 11.5 * s))
            // Three-quarter arc about (39, 11.5), drawn as short segments so arc-direction conventions can never flip it.
            for step in 1...27 {
                let a = (180.0 + 270.0 * Double(step) / 27.0) * Double.pi / 180.0
                hook.addLine(to: CGPoint(x: (39.0 + 7.0 * cos(a)) * Double(s), y: (11.5 + 7.0 * sin(a)) * Double(s)))
            }
            ctx.stroke(hook, with: .color(Theme.gold), style: StrokeStyle(lineWidth: 3.5 * s, lineCap: .round, lineJoin: .round))
        }
        .frame(width: size, height: size)
        .accessibilityHidden(true)
    }
}

/// "OFTLY" wordmark with the mark, as in the website header.
struct Wordmark: View {
    var body: some View {
        HStack(spacing: 8) {
            BrandMark(size: 28)
            Text("OFTLY").font(.oftlyWordmark).foregroundStyle(Theme.ink)
        }
        .accessibilityElement(children: .ignore).accessibilityLabel("OFTLY")
    }
}

/// Short haptic confirmations for real outcomes only.
enum Haptics {
    static func success() { UINotificationFeedbackGenerator().notificationOccurred(.success) }
    static func warning() { UINotificationFeedbackGenerator().notificationOccurred(.warning) }
    static func tap() { UIImpactFeedbackGenerator(style: .light).impactOccurred() }
}

/// Navigation bar and tab bar styled like the website: ivory, hairline, serif titles, plum selection.
enum Appearance {
    static func apply() {
        let paper = UIColor(Theme.paper), ink = UIColor(Theme.ink), mute = UIColor(Theme.mute), accent = UIColor(Theme.accent), line = UIColor(Theme.line)
        let nav = UINavigationBarAppearance()
        nav.configureWithOpaqueBackground()
        nav.backgroundColor = paper
        nav.shadowColor = line
        nav.titleTextAttributes = [.foregroundColor: ink, .font: UIFont(name: "Fraunces-Medium", size: 20) ?? UIFont.systemFont(ofSize: 20, weight: .semibold)]
        nav.largeTitleTextAttributes = [.foregroundColor: ink, .font: UIFont(name: "Fraunces-Medium", size: 34) ?? UIFont.systemFont(ofSize: 34, weight: .semibold)]
        UINavigationBar.appearance().standardAppearance = nav
        UINavigationBar.appearance().scrollEdgeAppearance = nav
        UINavigationBar.appearance().compactAppearance = nav
        UINavigationBar.appearance().tintColor = accent

        let tab = UITabBarAppearance()
        tab.configureWithDefaultBackground()                   // translucent blur, so photographs scroll softly under the bar
        tab.backgroundEffect = UIBlurEffect(style: .systemChromeMaterial)
        tab.backgroundColor = paper.withAlphaComponent(0.72)
        tab.shadowColor = line
        for item in [tab.stackedLayoutAppearance, tab.inlineLayoutAppearance, tab.compactInlineLayoutAppearance] {
            item.normal.iconColor = mute
            item.normal.titleTextAttributes = [.foregroundColor: mute]
            item.selected.iconColor = accent
            item.selected.titleTextAttributes = [.foregroundColor: accent]
        }
        UITabBar.appearance().standardAppearance = tab
        UITabBar.appearance().scrollEdgeAppearance = tab
    }
}

/// The website header on every top-level screen: wordmark at left, optional "Add item" at right.
struct OftlyChrome: ViewModifier {
    var onAdd: (() -> Void)?
    func body(content: Content) -> some View {
        content
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) { Wordmark() }
                if let onAdd {
                    ToolbarItem(placement: .topBarTrailing) {
                        Button(action: onAdd) {
                            Image(systemName: "plus").font(.body.weight(.semibold)).foregroundStyle(Theme.onAccent)
                                .frame(width: 40, height: 40).background(Circle().fill(Theme.accent))
                        }
                        .accessibilityLabel("Add item")
                    }
                }
            }
    }
}
extension View {
    func oftlyChrome(onAdd: (() -> Void)? = nil) -> some View { modifier(OftlyChrome(onAdd: onAdd)) }
}
