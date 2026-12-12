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
            VStack(alignment: .leading, spacing: Atelier.section) {
                header
                styleCard
                lovedRail
                RowGroup(title: "Create") {
                    link("wand.and.stars", "Log outfit from a photo", "Record what you are wearing") { LogOutfitView() }; RowDivider()
                    link("photo.on.rectangle.angled", "Add garments from photos", "Cut items out of outfit photos") { ExtractView() }; RowDivider()
                    link("rectangle.stack", "Collections", "Looks saved from Discover") { CollectionsView() }; RowDivider()
                    link("bookmark", "Saved outfits", "Looks you kept") { SavedOutfitsView() }; RowDivider()
                    link("calendar", "Planner & diary", "What you wore and what you planned") { DiaryView() }
                }
                RowGroup(title: "Tools") {
                    link("arrow.left.arrow.right", "Face-Off", "Compare two outfits") { FaceOffView() }; RowDivider()
                    link("arrow.triangle.2.circlepath", "Refresh", "Rediscover what you already own") { RefreshView() }; RowDivider()
                    link("brain.head.profile", "Style memory", "What OFTLY has learned") { MemoryView() }; RowDivider()
                    link("book", "Style guides", "Fabrics, fits, colour and care") { StyleGuidesView() }
                }
                RowGroup(title: "Account") {
                    link("textformat.size", "Accessibility & display", "Appearance and text size") { AccessibilityView() }; RowDivider()
                    link("gearshape", "Settings", "Your data, privacy and account") { SettingsView() }
                }
                RowGroup(title: "About") {
                    page("questionmark.circle", "Help & support", .help); RowDivider()
                    page("person.2", "Community", .community); RowDivider()
                    page("lock", "Privacy", .privacy); RowDivider()
                    page("doc.text", "Terms", .terms)
                }
            }.padding(.horizontal, Atelier.gutter).padding(.vertical, Theme.space)
        }
        .background(Theme.paper)
        .oftlyChrome()
        .sheet(item: $web) { SafariView(url: $0.url).ignoresSafeArea() }
        .refreshable { await load() }
        .task { await load() }
    }

    private var header: some View {
        HStack(spacing: 16) {
            Avatar(name: displayName, size: 72)
            VStack(alignment: .leading, spacing: 4) {
                Eyebrow("Your profile")
                Text(displayName).font(.oftlyTitle).foregroundStyle(Theme.ink).lineLimit(1).minimumScaleFactor(0.7).accessibilityAddTraits(.isHeader)
                Text("\(total) piece\(total == 1 ? "" : "s") · \(loved.count) saved look\(loved.count == 1 ? "" : "s")").font(.subheadline).foregroundStyle(Theme.mute)
            }
            Spacer(minLength: 0)
        }
    }

    private var styleCard: some View {
        VStack(alignment: .leading, spacing: 12) {
            SectionHeader(title: "My style")
            fact("Body type", prefs?.bodyType)
            fact("Style preference", list(prefs?.preferredStyles))
            fact("Favourite colours", list(prefs?.favoriteColors))
            fact("Preferred silhouettes", list(prefs?.silhouettes))
            fact("Clothing size", prefs?.clothingSize)
            fact("Shoe size", prefs?.shoeSize)
            Text("Only what you have saved. Sizes and body type are kept for you and are not used to score outfits.").font(.footnote).foregroundStyle(Theme.mute)
            NavigationLink { PreferencesView { Task { await load() } } } label: { Text("Edit profile").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle())
        }.softCard(padding: 18)
    }

    @ViewBuilder private var lovedRail: some View {
        VStack(alignment: .leading, spacing: 12) {
            SectionHeader(title: "Looks you loved")
            if loved.isEmpty { PremiumEmpty(icon: "heart", title: "Nothing saved yet", message: "Outfits you save appear here.").softCard(padding: 0) }
            else {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 12) {
                        ForEach(loved) { o in
                            HStack(spacing: 4) { ForEach(o.items.prefix(3)) { g in RemoteImage(path: g.imagePath, label: g.name).frame(width: 62, height: 82).photoFrame(radius: 10) } }
                                .padding(8).background(RoundedRectangle(cornerRadius: Atelier.cardRadius, style: .continuous).fill(Theme.panel))
                                .overlay(RoundedRectangle(cornerRadius: Atelier.cardRadius, style: .continuous).stroke(Theme.line, lineWidth: 1))
                                .accessibilityElement(children: .ignore).accessibilityLabel(o.name ?? "Saved look")
                        }
                    }.padding(.vertical, 6)
                }
            }
        }
    }

    private func list(_ a: [String]?) -> String? { (a?.isEmpty ?? true) ? nil : a?.map { $0.capitalized }.joined(separator: ", ") }
    private func fact(_ k: String, _ v: String?) -> some View {
        HStack(alignment: .firstTextBaseline) {
            Text(k).foregroundStyle(Theme.mute); Spacer(minLength: 12)
            Text((v?.isEmpty ?? true) ? "Not set" : v!).foregroundStyle(Theme.ink).multilineTextAlignment(.trailing)
        }.font(.subheadline)
    }
    private func link<D: View>(_ icon: String, _ title: String, _ detail: String, @ViewBuilder _ dest: @escaping () -> D) -> some View {
        NavigationLink { dest() } label: { IconRow(icon: icon, title: title, detail: detail) }.buttonStyle(.plain)
    }
    private func page(_ icon: String, _ title: String, _ p: InfoPage) -> some View {
        Button { web = WebPage(url: p.url) } label: { IconRow(icon: icon, title: title) }.buttonStyle(.plain)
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
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                PageHeader(eyebrow: "Profile", title: "Edit your", emphasis: "profile")
                VStack(alignment: .leading, spacing: 16) {
                    LabeledField(title: "Preferred name", text: $name)
                    LabeledField(title: "Body type (optional)", text: $body_)
                    LabeledField(title: "Clothing size (optional)", text: $clothing)
                    LabeledField(title: "Shoe size (optional)", text: $shoe)
                }.softCard()
                VStack(alignment: .leading, spacing: 14) {
                    LabeledField(title: "Home city (for weather)", text: $city)
                    Toggle("Use weather for suggestions", isOn: $useWeather).tint(Theme.accent).font(.body.weight(.medium))
                    Text("Off by default. When on, only the place name is sent to the Open-Meteo weather service, never your account, photos or wardrobe.").font(.footnote).foregroundStyle(Theme.mute)
                }.softCard()
                VStack(alignment: .leading, spacing: 14) {
                    LabeledField(title: "Styles", text: $styles, prompt: "minimal, classic", lowercase: true)
                    LabeledField(title: "Favourite colours", text: $colours, prompt: "navy, cream", lowercase: true)
                    Text("Separate with commas. Sizes and body type are kept for you and are not used to score outfits.").font(.footnote).foregroundStyle(Theme.mute)
                }.softCard()
                if let error { PremiumError(message: error) }
                Button { Task { await save() } } label: { Group { if busy { ProgressView().tint(Theme.onAccent) } else { Text("Save") } }.frame(maxWidth: .infinity) }.buttonStyle(PrimaryButtonStyle()).disabled(busy)
            }.padding(.horizontal, Atelier.gutter).padding(.vertical, Theme.space)
        }
        .background(Theme.paper).tint(Theme.accent)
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
