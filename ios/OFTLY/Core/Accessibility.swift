import SwiftUI

/// OFTLY accessibility presets, ported from the website (frontend/a11y.js) so the same people get the same help on iPhone.
/// Everything is stored on this device only (UserDefaults). Presets are convenience starting points, not medical advice or a medical device,
/// and none of them has been clinically validated. Options that only exist for a mouse and keyboard on the web (focus outline, steady clicks, dragging)
/// are not needed on iPhone: the app has no drag gestures and every control is a single tap.
enum A11yCatalog {
    static let defaults: [String: String] = ["theme": "system", "contrast": "normal", "text": "100", "lh": "normal", "spacing": "normal", "font": "editorial",
        "bold": "off", "links": "normal", "dim": "0", "cvd": "off", "motion": "system", "targets": "normal", "simple": "off", "width": "normal"]
    static let rank: [String: [String]] = ["contrast": ["normal", "high", "max"], "lh": ["normal", "relaxed", "loose"], "spacing": ["normal", "wide", "wider"],
                                                       "targets": ["normal", "large", "xl"], "motion": ["system", "reduce", "none"]]
    static let numeric: Set<String> = ["text", "dim"]

    static let presets: [A11yPreset] = [
        .init(id: "low-vision", group: "Vision", title: "Low vision", detail: "Very large text, maximum contrast, bold type", settings: ["text": "150", "contrast": "max", "targets": "large", "links": "underline", "bold": "on", "lh": "relaxed"]),
        .init(id: "cataracts", group: "Vision", title: "Cataracts", detail: "Dark high-contrast screen to cut glare, larger bold text", settings: ["theme": "dark", "contrast": "high", "text": "130", "bold": "on", "lh": "relaxed"]),
        .init(id: "presbyopia", group: "Vision", title: "Presbyopia", detail: "Larger text, roomier spacing, firmer contrast", settings: ["text": "130", "lh": "relaxed", "spacing": "wide", "contrast": "high", "targets": "large"]),
        .init(id: "amd", group: "Vision", title: "Macular degeneration (AMD)", detail: "Largest text, widest spacing, short lines, fewer extras", settings: ["text": "175", "contrast": "max", "theme": "dark", "bold": "on", "spacing": "wider", "lh": "loose", "simple": "on", "width": "narrow", "targets": "xl", "links": "underline"]),
        .init(id: "fatigue", group: "Vision", title: "Visual fatigue", detail: "Warm low-blue night screen, dimmed, calmer motion", settings: ["theme": "warm", "dim": "20", "motion": "reduce", "text": "115", "lh": "relaxed"]),
        .init(id: "protan", group: "Colour vision", title: "Protanopia (red-weak)", detail: "Blue and orange interface colours, colour names on every item, underlined links", settings: ["cvd": "protan", "links": "underline", "contrast": "high"]),
        .init(id: "deutan", group: "Colour vision", title: "Deuteranopia (green-weak)", detail: "Blue and orange interface colours, colour names on every item, underlined links", settings: ["cvd": "deutan", "links": "underline", "contrast": "high"]),
        .init(id: "tritan", group: "Colour vision", title: "Tritanopia (blue-weak)", detail: "Red and teal interface colours, colour names on every item, underlined links", settings: ["cvd": "tritan", "links": "underline", "contrast": "high"]),
        .init(id: "achroma", group: "Colour vision", title: "Achromatopsia / no colour", detail: "Black-and-white interface that never relies on colour, bold type", settings: ["cvd": "achroma", "links": "underline", "contrast": "high", "bold": "on"]),
        .init(id: "dyslexia", group: "Reading & focus", title: "Dyslexia", detail: "Plain, highly legible typeface, wide spacing, short lines", settings: ["font": "readable", "spacing": "wider", "lh": "loose", "width": "narrow", "text": "115", "links": "underline", "motion": "reduce"]),
        .init(id: "simple", group: "Reading & focus", title: "Simple & calm", detail: "Hides extras, calmer motion, larger targets", settings: ["simple": "on", "motion": "reduce", "width": "narrow", "targets": "large", "text": "115"]),
        .init(id: "photosensitivity", group: "Motion & sensitivity", title: "Photosensitivity", detail: "All animation off, warm dimmed screen", settings: ["motion": "none", "theme": "warm", "dim": "10"]),
        .init(id: "tremor", group: "Movement", title: "Tremor", detail: "Extra-large targets, calmer motion", settings: ["targets": "xl", "motion": "reduce"]),
        .init(id: "parkinsons", group: "Movement", title: "Parkinson’s", detail: "Extra-large targets, calmer motion, fewer choices", settings: ["targets": "xl", "motion": "reduce", "text": "115", "simple": "on"]),
        .init(id: "arthritis", group: "Movement", title: "Osteoarthritis / sore hands", detail: "Large targets, fewer choices", settings: ["targets": "large", "simple": "on"]),
        .init(id: "night", group: "Comfort", title: "Night comfort", detail: "Warm low-blue theme, dimmed", settings: ["theme": "warm", "dim": "20"]),
        .init(id: "bright", group: "Comfort", title: "Bright light / outdoors", detail: "Light theme, high contrast, slightly larger text", settings: ["theme": "light", "contrast": "high", "text": "115"]),
    ]

    /// Combine presets: numbers take the larger, ranked options the stronger, protective options win, otherwise the first non-default wins.
    static func merge(_ ids: [String]) -> [String: String] {
        var out = defaults
        for p in presets where ids.contains(p.id) {
            for (k, v) in p.settings {
                if numeric.contains(k) { out[k] = String(max(Int(out[k] ?? "0") ?? 0, Int(v) ?? 0)) }
                else if let r = rank[k] { out[k] = r[max(r.firstIndex(of: out[k] ?? "") ?? 0, r.firstIndex(of: v) ?? 0)] }
                else if v == "on" || v == "underline" { out[k] = v }
                else if out[k] == defaults[k] { out[k] = v }
            }
        }
        return out
    }

}

enum A11yGlobal {
    /// Read by Theme colours and fonts at draw time. Written only by A11yStore on the main actor.
    static var s: [String: String] = A11yCatalog.defaults
}

struct A11yPreset: Identifiable {
    let id: String; let group: String; let title: String; let detail: String; let settings: [String: String]
}

@MainActor
final class A11yStore: ObservableObject {
    static let shared = A11yStore()
    private struct Saved: Codable { var active: [String] = []; var over: [String: String] = [:]; var until: Date?; var prevActive: [String]?; var prevOver: [String: String]? }
    private static let key = "oftly.a11y.v1"

    @Published private(set) var active: [String] = []
    @Published private(set) var overrides: [String: String] = [:]
    @Published private(set) var until: Date?
    /// Bumped when colours must be re-resolved (the whole interface is rebuilt once). Text size, bold, dimming and motion apply live without it.
    @Published private(set) var appliedRevision = 0
    private var prevActive: [String]?
    private var prevOver: [String: String]?

    init() {
        if let d = UserDefaults.standard.data(forKey: Self.key), let s = try? JSONDecoder().decode(Saved.self, from: d) {
            active = s.active.filter { id in A11yCatalog.presets.contains { $0.id == id } }; overrides = s.over.filter { A11yCatalog.defaults[$0.key] != nil }
            until = s.until; prevActive = s.prevActive; prevOver = s.prevOver
        }
        _ = expireIfNeeded(); publish()
    }

    var settings: [String: String] { A11yCatalog.defaults.merging(A11yCatalog.merge(active)) { _, n in n }.merging(overrides) { _, n in n } }
    func value(_ k: String) -> String { settings[k] ?? A11yCatalog.defaults[k] ?? "" }

    func isActive(_ id: String) -> Bool { active.contains(id) }
    func toggle(_ id: String, for duration: TimeInterval = 0) {
        if let i = active.firstIndex(of: id) { active.remove(at: i) }
        else {
            if duration > 0, until == nil { prevActive = active; prevOver = overrides; until = Date().addingTimeInterval(duration) }
            active.append(id)
        }
        commit()
    }
    func setOverride(_ k: String, _ v: String) { overrides[k] = v; commit() }
    func clearOverrides() { overrides = [:]; commit() }
    func resetAll() { active = []; overrides = [:]; until = nil; prevActive = nil; prevOver = nil; commit() }

    /// Called at launch and when the app returns to the foreground. Returns true if a temporary setting just ended.
    @discardableResult func expireIfNeeded(now: Date = Date()) -> Bool {
        guard let u = until, now >= u else { return false }
        active = prevActive ?? []; overrides = prevOver ?? [:]; until = nil; prevActive = nil; prevOver = nil
        commit(); applyColours(); return true
    }
    func applyColours() { appliedRevision += 1 }

    private func commit() {
        publish()
        let s = Saved(active: active, over: overrides, until: until, prevActive: prevActive, prevOver: prevOver)
        if let d = try? JSONEncoder().encode(s) { UserDefaults.standard.set(d, forKey: Self.key) }
        objectWillChange.send()
    }
    private func publish() { A11yGlobal.s = settings }
}

/// Opens the accessibility screen from anywhere (You hub, sign-in).
private struct A11yKey: EnvironmentKey { static let defaultValue: () -> Void = {} }
extension EnvironmentValues { var openAccessibility: () -> Void { get { self[A11yKey.self] } set { self[A11yKey.self] = newValue } } }

/// Applies the settings that do not need a colour rebuild: text size, bold, line and letter spacing, line length, dimming and motion.
struct A11yApply: ViewModifier {
    @ObservedObject var store: A11yStore
    func body(content: Content) -> some View {
        let s = store.settings
        let lines: CGFloat = s["lh"] == "loose" ? 8 : s["lh"] == "relaxed" ? 4 : 0
        let track: CGFloat = s["spacing"] == "wider" ? 0.8 : s["spacing"] == "wide" ? 0.3 : 0
        content
            .preferredColorScheme(s["theme"] == "dark" ? .dark : (s["theme"] == "light" || s["theme"] == "warm") ? .light : nil)
            .modifier(TextScale(percent: Int(s["text"] ?? "100") ?? 100))
            .environment(\.legibilityWeight, s["bold"] == "on" ? .bold : nil)
            .lineSpacing(lines).tracking(track)
            .frame(maxWidth: s["width"] == "narrow" ? 640 : .infinity)
            .overlay { if let d = Double(s["dim"] ?? "0"), d > 0 { Color.black.opacity(d / 100).ignoresSafeArea().allowsHitTesting(false).accessibilityHidden(true) } }
            .transaction { if s["motion"] != "system" { $0.animation = nil } }
    }
}
private struct TextScale: ViewModifier {
    let percent: Int
    func body(content: Content) -> some View {
        switch percent {
        case ..<110: content
        case ..<125: content.dynamicTypeSize(DynamicTypeSize.xLarge...DynamicTypeSize.accessibility5)
        case ..<140: content.dynamicTypeSize(DynamicTypeSize.xxLarge...DynamicTypeSize.accessibility5)
        case ..<160: content.dynamicTypeSize(DynamicTypeSize.xxxLarge...DynamicTypeSize.accessibility5)
        default: content.dynamicTypeSize(DynamicTypeSize.accessibility2...DynamicTypeSize.accessibility5)
        }
    }
}
extension View { func a11yApplied(_ store: A11yStore) -> some View { modifier(A11yApply(store: store)) } }

/// Interface colour overrides for contrast, warm theme and colour-vision support. Called from Theme colour providers.
enum A11yPalette {
    enum Role { case paper, ink, mute, line, accent, rose, sage }
    static func override(_ role: Role, dark: Bool) -> UInt32? {
        let s = A11yGlobal.s
        let contrast = s["contrast"] ?? "normal", cvd = s["cvd"] ?? "off", warm = s["theme"] == "warm"
        switch role {
        case .paper: return warm && !dark ? 0xF2E6D4 : nil
        case .ink: return contrast == "normal" ? nil : (dark ? 0xFFFFFF : 0x000000)
        case .mute: return contrast == "max" ? (dark ? 0xFFFFFF : 0x000000) : contrast == "high" ? (dark ? 0xD8D6E4 : 0x4A3A42) : nil
        case .line: return contrast == "normal" ? nil : (dark ? 0x7B7F9F : 0x7A6D66)
        case .accent:
            switch cvd { case "protan", "deutan": return dark ? 0x8DB6F0 : 0x1F4E8C
                         case "tritan": return dark ? 0x6FD3C6 : 0x00695C
                         case "achroma": return dark ? 0xFFFFFF : 0x000000
                         default: return contrast == "max" ? (dark ? 0xFFFFFF : 0x000000) : nil }
        case .rose:
            switch cvd { case "protan", "deutan": return dark ? 0xF0A860 : 0xB35A00
                         case "tritan": return dark ? 0xF08A8A : 0x9B2C2C
                         case "achroma": return dark ? 0xCCCCCC : 0x444444
                         default: return nil }
        case .sage:
            switch cvd { case "protan", "deutan", "tritan": return dark ? 0xC8C8D8 : 0x55555F
                         case "achroma": return dark ? 0xAAAAAA : 0x666666
                         default: return nil }
        }
    }
}
