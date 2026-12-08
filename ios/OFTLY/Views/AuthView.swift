import SwiftUI

/// Sign in / create account, in the website's style: ivory page, serif headline, white fields with hairline borders, one plum button.
struct AuthView: View {
    @EnvironmentObject var session: Session
    @State private var showA11y = false
    @State private var creating = false
    @State private var email = ""
    @State private var password = ""
    @State private var name = ""
    @State private var confirm = ""
    @State private var showPassword = false
    @State private var touched = Set<Field>()
    @State private var band: AgeBand?
    @State private var busy = false
    @State private var error: String?
    @State private var web: WebPage?
    @FocusState private var focus: Field?
    enum Field: Hashable { case name, email, password, confirm }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                AuthHero(creating: creating)
                if let n = session.notice { Text(n).font(.footnote).foregroundStyle(Theme.mute) }
                VStack(spacing: 12) {
                    if creating {
                        field("First name") { TextField("First name", text: $name).textContentType(.givenName).focused($focus, equals: .name).submitLabel(.next) }
                        hint(.name, AuthValidation.firstName(name))
                    }
                    field("Email") {
                        TextField("Email", text: $email).textContentType(.username).keyboardType(.emailAddress)
                            .textInputAutocapitalization(.never).autocorrectionDisabled().focused($focus, equals: .email).submitLabel(.next)
                    }
                    if creating { hint(.email, AuthValidation.email(email)) }
                    field("Password") {
                        HStack {
                            Group {
                                if showPassword { TextField(creating ? "Password (12 or more characters)" : "Password", text: $password).textInputAutocapitalization(.never).autocorrectionDisabled() }
                                else { SecureField(creating ? "Password (12 or more characters)" : "Password", text: $password) }
                            }.textContentType(creating ? .newPassword : .password).focused($focus, equals: .password)
                            Button { showPassword.toggle() } label: { Image(systemName: showPassword ? "eye.slash" : "eye").frame(minWidth: Theme.minTap, minHeight: Theme.minTap) }
                                .foregroundStyle(Theme.mute).accessibilityLabel(showPassword ? "Hide password" : "Show password")
                        }
                    }
                    if creating {
                        Text("At least 12 characters. A few random words make a strong, memorable password.").font(.footnote).foregroundStyle(Theme.mute).frame(maxWidth: .infinity, alignment: .leading)
                        hint(.password, AuthValidation.password(password, email: email))
                        field("Confirm password") {
                            Group {
                                if showPassword { TextField("Confirm password", text: $confirm).textInputAutocapitalization(.never).autocorrectionDisabled() }
                                else { SecureField("Confirm password", text: $confirm) }
                            }.textContentType(.newPassword).focused($focus, equals: .confirm)
                        }
                        hint(.confirm, AuthValidation.confirm(password, confirm))
                    }
                    if creating {
                        VStack(alignment: .leading, spacing: 6) {
                            Picker("Your age", selection: $band) {
                                Text("Choose your age range").tag(AgeBand?.none)
                                ForEach(AgeBand.allCases) { Text($0.label).tag(AgeBand?.some($0)) }
                            }.tint(Theme.ink).frame(maxWidth: .infinity, alignment: .leading)
                            Text("OFTLY asks for an age range only, never a birth date. People under 13 can't create an account.").font(.footnote).foregroundStyle(Theme.mute)
                        }.padding(.horizontal, 14).padding(.vertical, 10).background(RoundedRectangle(cornerRadius: Theme.buttonRadius, style: .continuous).fill(Theme.panel))
                            .overlay(RoundedRectangle(cornerRadius: Theme.buttonRadius, style: .continuous).stroke(Theme.line, lineWidth: 1))
                    }
                }
                if let error { PremiumError(message: error).accessibilityLabel("Error: \(error)") }
                Button(action: submit) { Group { if busy { ProgressView().tint(Theme.onAccent) } else { Text(creating ? "Create account" : "Sign in") } }.frame(maxWidth: .infinity) }
                    .buttonStyle(PrimaryButtonStyle()).disabled(busy || !valid)
                Button(creating ? "I already have an account" : "Create an account") { creating.toggle(); error = nil; touched = []; confirm = "" }
                    .buttonStyle(QuietButtonStyle()).frame(maxWidth: .infinity)
                AppleSignInSection()
                if !creating { Button("Forgot your password?") { web = WebPage(url: Legal.resetURL) }.buttonStyle(GhostButtonStyle()).frame(maxWidth: .infinity) }
                HStack(spacing: 16) {
                    Button("Privacy") { web = WebPage(url: Legal.privacyURL) }
                    Button("Terms") { web = WebPage(url: Legal.termsURL) }
                    Button("Help") { web = WebPage(url: Legal.supportURL) }
                    Button("Accessibility") { showA11y = true }
                }.font(.footnote).foregroundStyle(Theme.mute).frame(maxWidth: .infinity)
            }.padding(.horizontal, Atelier.gutter).padding(.vertical, Theme.space)
        }
        .background(Theme.paper.ignoresSafeArea())
        .scrollDismissesKeyboard(.interactively)
        .sheet(item: $web) { SafariView(url: $0.url).ignoresSafeArea() }
        .sheet(isPresented: $showA11y) { NavigationStack { AccessibilityView().toolbar { ToolbarItem(placement: .confirmationAction) { Button("Done") { showA11y = false } } } } }
        .onSubmit { if valid { submit() } }
        .onChange(of: focus) { old, _ in if let old { touched.insert(old) } }
    }

    private func field<C: View>(_ label: String, @ViewBuilder _ c: () -> C) -> some View {
        c().padding(.horizontal, 16).frame(minHeight: Theme.minTap)
            .background(RoundedRectangle(cornerRadius: 14, style: .continuous).fill(Theme.paper2))
            .overlay(RoundedRectangle(cornerRadius: 14, style: .continuous).stroke(Theme.line, lineWidth: 1))
            .accessibilityLabel(label)
    }

    /// Inline message shown once a field has been visited (or a submit was attempted), never while the person is still on their first keystroke.
    @ViewBuilder private func hint(_ f: Field, _ message: String?) -> some View {
        if touched.contains(f), let message {
            Text(message).font(.footnote).foregroundStyle(Theme.danger).frame(maxWidth: .infinity, alignment: .leading).accessibilityLabel("Problem: \(message)")
        }
    }

    private var problems: [(Field, String)] {
        guard creating else { return [] }
        return [(Field.name, AuthValidation.firstName(name)), (.email, AuthValidation.email(email)), (.password, AuthValidation.password(password, email: email)), (.confirm, AuthValidation.confirm(password, confirm))]
            .compactMap { f, m in m.map { (f, $0) } }
    }
    private var valid: Bool { !email.isEmpty && !password.isEmpty && (!creating || (band != nil && band != .under13)) }

    private func submit() {
        if let first = problems.first {                    // stop before the network: say exactly what to fix
            touched = Set(problems.map(\.0)); error = first.1; focus = first.0; return
        }
        focus = nil; busy = true; error = nil
        Task {
            defer { busy = false }
            do {
                if creating { try await session.register(email: email.trimmingCharacters(in: .whitespaces), password: password, name: AuthValidation.cleanName(name), band: band ?? .adult) }
                else { try await session.signIn(email: email, password: password) }
                password = ""; confirm = ""
            } catch { self.error = (error as? LocalizedError)?.errorDescription ?? "Something went wrong." }
        }
    }
}

/// Shown once to accounts created before the age option existed.
struct AgeView: View {
    @EnvironmentObject var session: Session
    @State private var band: AgeBand?
    @State private var error: String?
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Wordmark().padding(.top, 24)
                PageHeader(title: "One quick", emphasis: "question", subtitle: "A range only, never a birth date. It can't be changed afterwards.")
                Picker("Your age", selection: $band) {
                    Text("Choose your age range").tag(AgeBand?.none)
                    ForEach(AgeBand.allCases) { Text($0.label).tag(AgeBand?.some($0)) }
                }.tint(Theme.ink).frame(maxWidth: .infinity, alignment: .leading).padding(14).background(RoundedRectangle(cornerRadius: Theme.buttonRadius, style: .continuous).fill(Theme.panel))
                    .overlay(RoundedRectangle(cornerRadius: Theme.buttonRadius, style: .continuous).stroke(Theme.line, lineWidth: 1))
                if let error { Text(error).foregroundStyle(Theme.danger) }
                Button { Task { do { try await session.confirmAge(band ?? .adult) } catch { self.error = error.localizedDescription } } } label: { Text("Continue").frame(maxWidth: .infinity) }
                    .buttonStyle(PrimaryButtonStyle()).disabled(band == nil)
                Button("Sign out") { Task { await session.signOut() } }.buttonStyle(GhostButtonStyle()).frame(maxWidth: .infinity)
            }.padding(Theme.space)
        }.background(Theme.paper.ignoresSafeArea())
    }
}

enum Legal {
    /// Set in Info.plist through Config/*.xcconfig. A missing or invalid value falls back to the live website, never to a placeholder or an unrelated site.
    static var privacyURL: URL { url("OFTLYPrivacyURL", page: "privacy") }
    static var termsURL: URL { url("OFTLYTermsURL", page: "terms") }
    static var supportURL: URL { url("OFTLYSupportURL", page: "help") }
    static var resetURL: URL { url("OFTLYResetURL", page: "forgot") }
    static func pageURL(_ page: String) -> URL { URL(string: "\(origin)/#/\(page)")! }
    private static var origin: String {
        let base = (Bundle.main.object(forInfoDictionaryKey: "OFTLYAPIBase") as? String) ?? ""
        return base.hasPrefix("http") && !base.contains("supabase") ? base.trimmingCharacters(in: CharacterSet(charactersIn: "/")) : "https://oftly.onrender.com"
    }
    private static func url(_ key: String, page: String) -> URL {
        let s = (Bundle.main.object(forInfoDictionaryKey: key) as? String) ?? ""
        if let u = URL(string: s), s.hasPrefix("http"), !s.contains("YOUR_WEBSITE") { return u }
        return pageURL(page)
    }
}


/// Welcome panel: the mark, a serif headline and the three things OFTLY does. Shown on sign in and create account (the first-run onboarding is this screen plus the "Let's build your wardrobe" sheet; there is no long walkthrough).
struct AuthHero: View {
    let creating: Bool
    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            Wordmark().padding(.top, 8)
            VStack(alignment: .leading, spacing: 10) {
                PageHeader(eyebrow: creating ? "Welcome to OFTLY" : "Good to see you", title: creating ? "Build your" : "Welcome", emphasis: creating ? "wardrobe" : "back",
                           subtitle: "Edit your closet, not your budget.")
                if creating {
                    VStack(alignment: .leading, spacing: 12) {
                        point("camera", "Photograph your clothes", "Several at once, or a whole outfit.")
                        point("wand.and.stars", "OFTLY sorts them", "Garments are found, cut out and organised for you to check.")
                        point("sparkles", "Get styled from what you own", "Outfits and ideas built from your own wardrobe.")
                    }.padding(.top, 6)
                }
            }
            .padding(Atelier.gutter)
            .background(RoundedRectangle(cornerRadius: Atelier.cardRadius + 4, style: .continuous).fill(Theme.paper2))
            .overlay(RoundedRectangle(cornerRadius: Atelier.cardRadius + 4, style: .continuous).stroke(Theme.line, lineWidth: 1))
        }
    }
    private func point(_ icon: String, _ title: String, _ detail: String) -> some View {
        HStack(alignment: .top, spacing: 12) {
            Image(systemName: icon).font(.system(size: 15, weight: .medium)).foregroundStyle(Theme.ink)
                .frame(width: 32, height: 32).background(Circle().fill(Theme.panel)).overlay(Circle().stroke(Theme.line, lineWidth: 1)).accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 2) {
                Text(title).font(.subheadline.weight(.semibold)).foregroundStyle(Theme.ink)
                Text(detail).font(.footnote).foregroundStyle(Theme.mute).fixedSize(horizontal: false, vertical: true)
            }
        }.accessibilityElement(children: .combine)
    }
}
