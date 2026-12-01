import SwiftUI

/// Display choices kept on this device only (UserDefaults, never sent to the server).
/// The website's accessibility presets are a web-only system; on iPhone the native equivalents are the system settings (Larger Text, Bold Text,
/// Increase Contrast, Reduce Motion, Display Zoom, VoiceOver), which the app honours, plus the three in-app choices below.
enum DisplayPrefs {
    static let appearanceKey = "oftly.appearance"      // "system" | "light" | "dark"
    static let textKey = "oftly.textSize"              // 0 standard, 1 large, 2 larger, 3 largest
}

struct AppDisplay: ViewModifier {
    @AppStorage(DisplayPrefs.appearanceKey) private var appearance = "system"
    @AppStorage(DisplayPrefs.textKey) private var text = 0
    func body(content: Content) -> some View {
        content
            .preferredColorScheme(appearance == "light" ? .light : appearance == "dark" ? .dark : nil)
            .modifier(MinTextSize(level: text))
    }
}
private struct MinTextSize: ViewModifier {
    let level: Int
    func body(content: Content) -> some View {
        switch level {
        case 1: content.dynamicTypeSize(DynamicTypeSize.xLarge...DynamicTypeSize.accessibility5)
        case 2: content.dynamicTypeSize(DynamicTypeSize.xxxLarge...DynamicTypeSize.accessibility5)
        case 3: content.dynamicTypeSize(DynamicTypeSize.accessibility2...DynamicTypeSize.accessibility5)
        default: content
        }
    }
}

struct AccessibilityView: View {
    @AppStorage(DisplayPrefs.appearanceKey) private var appearance = "system"
    @AppStorage(DisplayPrefs.textKey) private var text = 0
    var body: some View {
        Form {
            Section { Picker("Appearance", selection: $appearance) { Text("Match my iPhone").tag("system"); Text("Light").tag("light"); Text("Dark").tag("dark") }.pickerStyle(.inline).labelsHidden() }
                header: { Text("Appearance") }
            Section { Picker("Text size", selection: $text) { Text("Standard").tag(0); Text("Large").tag(1); Text("Larger").tag(2); Text("Largest").tag(3) }.pickerStyle(.inline).labelsHidden() }
                header: { Text("Minimum text size") }
                footer: { Text("Text never gets smaller than your iPhone setting; this only raises the minimum. Change Larger Text, Bold Text and Increase Contrast in iPhone Settings > Accessibility. OFTLY follows them, and also Reduce Motion and VoiceOver.") }
            Section { Text("The website offers colour-vision and condition-specific presets. Those are not part of the app. They were not clinically validated, and the system settings above cover the same needs on iPhone.").font(.footnote).foregroundStyle(Theme.mute) }
        }
        .scrollContentBackground(.hidden).background(Theme.paper).tint(Theme.accent)
        .navigationTitle("Accessibility & display").navigationBarTitleDisplayMode(.inline)
    }
}
