import SwiftUI

/// All of OFTLY's movement goes through here so it obeys both iPhone's Reduce Motion and OFTLY's own Animation setting (Accessibility: match iPhone / reduced / off).
enum Motion {
    /// true when things may move (slide, scale). false means fade at most.
    static func moves(_ systemReduce: Bool) -> Bool {
        let own = A11yGlobal.s["motion"] ?? "system"
        return own == "system" && !systemReduce
    }
    /// true when nothing may animate at all (the "Off" setting, for photosensitivity).
    static var off: Bool { (A11yGlobal.s["motion"] ?? "system") == "none" }
}

/// Fade-and-rise entrance. With Reduce Motion (either setting) it only fades; with Animation "Off" it appears at once.
struct AppearModifier: ViewModifier {
    var delay: Double
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var shown = false
    func body(content: Content) -> some View {
        content
            .opacity(shown ? 1 : 0)
            .offset(y: shown || !Motion.moves(reduceMotion) ? 0 : 14)
            .onAppear {
                if Motion.off { shown = true; return }
                withAnimation(Motion.moves(reduceMotion) ? .spring(response: 0.5, dampingFraction: 0.85).delay(delay) : .easeOut(duration: 0.2)) { shown = true }
            }
    }
}

extension View {
    /// Entrance animation. `delay` staggers a list; keep it small (index * 0.04, capped) so long lists do not feel slow.
    func oftlyAppear(delay: Double = 0) -> some View { modifier(AppearModifier(delay: min(delay, 0.4))) }
}

/// A calm placeholder block shown while content loads. Pulses gently unless motion is reduced or off. Read out as "Loading".
struct Skeleton: View {
    var height: CGFloat = 160
    var radius: CGFloat = Theme.radius
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var dim = false
    var body: some View {
        RoundedRectangle(cornerRadius: radius, style: .continuous).fill(Theme.sand)
            .frame(maxWidth: .infinity).frame(height: height)
            .opacity(dim ? 0.55 : 1)
            .onAppear {
                guard Motion.moves(reduceMotion) else { return }
                withAnimation(.easeInOut(duration: 0.9).repeatForever(autoreverses: true)) { dim = true }
            }
            .accessibilityElement(children: .ignore).accessibilityLabel("Loading")
    }
}
