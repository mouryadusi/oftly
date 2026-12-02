import SwiftUI
import SafariServices

/// You: the website's Profile page. Avatar and name, style profile, looks you loved, and the same two menus (your style; account and help).
struct ProfileView: View {
    @EnvironmentObject var session: Session
    @State private var prefs: ProfilePrefs?
    @State private var outfits: [OutfitRecord] = []
    @State private var total = 0
    @State private var web: WebPage?

    private var displayName: String {
        if let n = prefs?.preferredName, !n.isEmpty { return n }
        if case .signedIn(let u) = session.state, !u.displayName.isEmpty { return u.displayName }
        return "You"
    }
    private var loved: [OutfitRecord] { outfits.filter { !$0.items.isEmpty } }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                VStack(alignment: .leading, spacing: 8) {
                    Text(String(displayName.prefix(1)).uppercased()).font(.oftlyHeading).foregroundStyle(Theme.onAccent)
                        .frame(width: 56, height: 56).background(Circle().fill(Theme.accent)).accessibilityHidden(true)
                    Text(displayName).font(.oftlyTitle).foregroundStyle(Theme.ink).accessibilityAddTraits(.isHeader)
                    Text("\(total) piece\(total == 1 ? "" : "s") in your wardrobe.").font(.oftlyTagline).foregroundStyle(Theme.mute)
                }
                VStack(alignment: .leading, spacing: 10) {
                    SectionTitle("My style profile")
                    fact("Body type", prefs?.bodyType)
                    fact("Style preference", list(prefs?.preferredStyles))
                    fact("Favourite colours", list(prefs?.favoriteColors))
                    fact("Preferred silhouettes", list(prefs?.silhouettes))
                    fact("Clothing size", prefs?.clothingSize)
                    fact("Shoe size", prefs?.shoeSize)
                    Text("Only what you have saved. Sizes and body type are kept for you and are not used to score outfits.").font(.footnote).foregroundStyle(Theme.mute)
                    NavigationLink { PreferencesView { Task { await load() } } } label: { Text("Edit profile").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle())
                }.oftlyCard()
                VStack(alignment: .leading, spacing: 10) {
                    HStack { SectionTitle("Looks you loved"); Text("\(loved.count)").font(.subheadline).foregroundStyle(Theme.mute) }
                    if loved.isEmpty { Text("Nothing saved yet. Saved looks appear here.").foregroundStyle(Theme.mute) }
                    else {
                        ScrollView(.horizontal, showsIndicators: false) {
                            HStack(spacing: 10) {
                                ForEach(loved) { o in
                                    HStack(spacing: 4) { ForEach(o.items.prefix(3)) { g in RemoteImage(path: g.imagePath, label: g.name).frame(width: 54, height: 70).background(Theme.sand).clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous)) } }
                                        .padding(6).background(RoundedRectangle(cornerRadius: 12, style: .continuous).fill(Theme.panel))
                                        .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous).stroke(Theme.line, lineWidth: 1))
                                        .accessibilityElement(children: .ignore).accessibilityLabel(o.name ?? "Saved look")
                                }
                            }
                        }
                    }
                }
                MenuGroup {
                    link("Log outfit from a photo", "Record what you are wearing") { LogOutfitView() }; Divider().overlay(Theme.line)
                    link("Add garments from photos", "Cut items out of outfit photos") { ExtractView() }; Divider().overlay(Theme.line)
                    link("Discover", "Looks to borrow from") { DiscoverView() }; Divider().overlay(Theme.line)
                    link("Collections", "Saved from Discover") { CollectionsView() }; Divider().overlay(Theme.line)
                    link("Planner & diary", "What you wore and what you planned") { DiaryView() }; Divider().overlay(Theme.line)
                    link("Saved outfits", "Looks you kept") { SavedOutfitsView() }; Divider().overlay(Theme.line)
                    link("Style memory", "What OFTLY has learned") { MemoryView() }; Divider().overlay(Theme.line)
                    link("Style guides", "Fabrics, fits, colour and care") { StyleGuidesView() }
                }
                MenuGroup {
                    link("Accessibility & display", "Appearance and text size") { AccessibilityView() }; Divider().overlay(Theme.line)
                    link("Settings", "Your data, privacy and account") { SettingsView() }; Divider().overlay(Theme.line)
                    page("Help & support", .help); Divider().overlay(Theme.line)
                    page("Community", .community); Divider().overlay(Theme.line)
                    page("Privacy", .privacy); Divider().overlay(Theme.line)
                    page("Terms", .terms)
                }
            }.padding(Theme.space)
        }
        .background(Theme.paper)
        .oftlyChrome()
        .sheet(item: $web) { SafariView(url: $0.url).ignoresSafeArea() }
        .refreshable { await load() }
        .task { await load() }
    }

    private func list(_ a: [String]?) -> String? { (a?.isEmpty ?? true) ? nil : a?.map { $0.capitalized }.joined(separator: ", ") }
    private func fact(_ k: String, _ v: String?) -> some View {
        HStack(alignment: .firstTextBaseline) {
            Text(k).foregroundStyle(Theme.mute); Spacer(minLength: 12)
            Text((v?.isEmpty ?? true) ? "Not set" : v!).foregroundStyle(Theme.ink).multilineTextAlignment(.trailing)
        }.font(.subheadline)
    }
    private func link<D: View>(_ title: String, _ detail: String, @ViewBuilder _ dest: @escaping () -> D) -> some View {
        NavigationLink { dest() } label: { MenuRow(title: title, detail: detail) }.buttonStyle(.plain)
    }
    private func page(_ title: String, _ p: InfoPage) -> some View {
        Button { web = WebPage(url: p.url) } label: { MenuRow(title: title) }.buttonStyle(.plain)
    }
    private func load() async {
        prefs = try? await APIClient.shared.get("/api/preferences")
        if let r: [OutfitRecord] = try? await APIClient.shared.get("/api/outfits") { outfits = r }
        if let s: Summary = try? await APIClient.shared.get("/api/summary") { total = s.total }
    }
}

/// Help, privacy, terms and community are the website's own pages, opened in an in-app browser sheet so the text is always the published version.
enum InfoPage {
    case help, community, privacy, terms
    var url: URL {
        switch self {
        case .help: return Legal.supportURL
        case .privacy: return Legal.privacyURL
        case .terms: return Legal.termsURL
        case .community: return Legal.pageURL("community")
        }
    }
}
struct WebPage: Identifiable { let url: URL; var id: URL { url } }
struct SafariView: UIViewControllerRepresentable {
    let url: URL
    func makeUIViewController(context: Context) -> SFSafariViewController { SFSafariViewController(url: url) }
    func updateUIViewController(_ vc: SFSafariViewController, context: Context) {}
}

/// Edit the saved style profile: name, body type, sizes, preferred styles and favourite colours (comma separated).
struct PreferencesView: View {
    var onSaved: () -> Void
    @Environment(\.dismiss) private var dismiss
    @State private var name = ""; @State private var body_ = ""; @State private var clothing = ""; @State private var shoe = ""
    @State private var styles = ""; @State private var colours = ""
    @State private var city = ""; @State private var useWeather = false
    @State private var busy = false; @State private var error: String?
    @State private var loaded = false

    var body: some View {
        Form {
            Section("About you") {
                TextField("Preferred name", text: $name).textContentType(.givenName)
                TextField("Body type (optional)", text: $body_)
                TextField("Clothing size (optional)", text: $clothing)
                TextField("Shoe size (optional)", text: $shoe)
            }
            Section { TextField("Home city (for weather)", text: $city).textContentType(.addressCity)
                      Toggle("Use weather for suggestions", isOn: $useWeather) }
                header: { Text("Weather") } footer: { Text("Off by default. When on, only the place name is sent to the Open-Meteo weather service, never your account, photos or wardrobe.") }
            Section { TextField("Styles, e.g. minimal, classic", text: $styles).textInputAutocapitalization(.never)
                      TextField("Favourite colours, e.g. navy, cream", text: $colours).textInputAutocapitalization(.never) }
                header: { Text("Your taste") } footer: { Text("Separate with commas. Sizes and body type are kept for you and are not used to score outfits.") }
            if let error { Section { Text(error).foregroundStyle(Theme.danger) } }
            Section { Button(busy ? "Saving" : "Save") { Task { await save() } }.disabled(busy).buttonStyle(PrimaryButtonStyle()).listRowInsets(EdgeInsets()) }
        }
        .scrollContentBackground(.hidden).background(Theme.paper).tint(Theme.accent)
        .navigationTitle("Edit profile").navigationBarTitleDisplayMode(.inline)
        .task {
            guard !loaded else { return }
            if let p: ProfilePrefs = try? await APIClient.shared.get("/api/preferences") {
                name = p.preferredName ?? ""; body_ = p.bodyType ?? ""; clothing = p.clothingSize ?? ""; shoe = p.shoeSize ?? ""
                city = p.city ?? ""; useWeather = p.useWeather ?? false
                styles = (p.preferredStyles ?? []).joined(separator: ", "); colours = (p.favoriteColors ?? []).joined(separator: ", ")
            }
            loaded = true
        }
    }

    private func split(_ s: String) -> [String] { s.split(separator: ",").map { $0.trimmingCharacters(in: .whitespaces).lowercased() }.filter { !$0.isEmpty }.prefix(30).map { String($0.prefix(40)) } }
    private func save() async {
        busy = true; defer { busy = false }
        let p = ProfilePrefsPatch(city: String(city.prefix(80)), useWeather: useWeather, preferredName: String(name.prefix(80)), bodyType: String(body_.prefix(80)), clothingSize: String(clothing.prefix(80)), shoeSize: String(shoe.prefix(80)),
                                  preferredStyles: split(styles), favoriteColors: split(colours))
        do { let _: EmptyResponse = try await APIClient.shared.put("/api/preferences", body: p); Haptics.success(); onSaved(); dismiss() }
        catch { self.error = error.localizedDescription }
    }
}
