import SwiftUI

/// OFTLY design tokens. Warm paper background, near-black ink, one accent. Serif display type (system New York) for headings, system sans for the rest.
/// Everything scales with Dynamic Type; nothing is a fixed point size except icons and photos.
enum Theme {
    static let paper = Color(red: 0.953, green: 0.933, blue: 0.894)
    static let panel = Color(red: 0.980, green: 0.969, blue: 0.941)
    static let ink = Color(red: 0.090, green: 0.078, blue: 0.059)
    static let mute = Color(red: 0.373, green: 0.345, blue: 0.298)
    static let line = Color(red: 0.851, green: 0.812, blue: 0.729)
    static let danger = Color(red: 0.608, green: 0.173, blue: 0.173)
    static let space: CGFloat = 16
    static let radius: CGFloat = 12
    static let minTap: CGFloat = 44
}

extension Font {
    static var oftlyTitle: Font { .system(.largeTitle, design: .serif) }
    static var oftlyHeading: Font { .system(.title2, design: .serif) }
    static var oftlySubheading: Font { .system(.title3, design: .serif) }
}

struct PrimaryButtonStyle: ButtonStyle {
    @Environment(\.isEnabled) private var enabled
    func makeBody(configuration: Configuration) -> some View {
        configuration.label.font(.body.weight(.semibold)).foregroundStyle(Theme.paper).frame(minHeight: Theme.minTap).padding(.horizontal, 20)
            .background(Theme.ink.opacity(enabled ? 1 : 0.35), in: Capsule()).opacity(configuration.isPressed ? 0.85 : 1)
    }
}
struct QuietButtonStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label.font(.body.weight(.medium)).foregroundStyle(Theme.ink).frame(minHeight: Theme.minTap).padding(.horizontal, 18)
            .overlay(Capsule().stroke(Theme.line, lineWidth: 1)).opacity(configuration.isPressed ? 0.7 : 1)
    }
}

/// A clothes hanger, drawn as a path so it scales with its frame.
struct HangerShape: Shape {
    func path(in r: CGRect) -> Path {
        var p = Path()
        let cx = r.midX, w = r.width, h = r.height
        p.move(to: CGPoint(x: cx, y: h * 0.45))
        p.addCurve(to: CGPoint(x: cx + w * 0.06, y: h * 0.12), control1: CGPoint(x: cx, y: h * 0.3), control2: CGPoint(x: cx + w * 0.1, y: h * 0.28))
        p.addArc(center: CGPoint(x: cx, y: h * 0.12), radius: w * 0.06, startAngle: .degrees(0), endAngle: .degrees(180), clockwise: true)
        p.move(to: CGPoint(x: cx, y: h * 0.45))
        p.addLine(to: CGPoint(x: r.minX + w * 0.04, y: h * 0.95))
        p.addLine(to: CGPoint(x: r.maxX - w * 0.04, y: h * 0.95))
        p.closeSubpath()
        return p
    }
}

/// Short haptic confirmations for real outcomes only (saved, deleted).
enum Haptics {
    static func success() { UINotificationFeedbackGenerator().notificationOccurred(.success) }
    static func warning() { UINotificationFeedbackGenerator().notificationOccurred(.warning) }
    static func tap() { UIImpactFeedbackGenerator(style: .light).impactOccurred() }
}
