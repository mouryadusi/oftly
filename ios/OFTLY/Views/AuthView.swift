import SwiftUI

struct AuthView: View {
    @EnvironmentObject var session: Session
    @State private var creating = false
    @State private var email = ""
    @State private var password = ""
    @State private var name = ""
    @State private var band: AgeBand?
    @State private var busy = false
    @State private var error: String?
    @FocusState private var focus: Field?
    enum Field { case name, email, password }

    var body: some View {
        NavigationStack {
            Form {
                if let n = session.notice { Section { Text(n).foregroundStyle(.secondary) } }
                Section {
                    if creating { TextField("First name (optional)", text: $name).textContentType(.givenName).focused($focus, equals: .name) }
                    TextField("Email", text: $email).textContentType(.username).keyboardType(.emailAddress)
                        .textInputAutocapitalization(.never).autocorrectionDisabled().focused($focus, equals: .email)
                    SecureField(creating ? "Password (12 or more characters)" : "Password", text: $password)
                        .textContentType(creating ? .newPassword : .password).focused($focus, equals: .password)
                }
                if creating {
                    Section {
                        Picker("Your age", selection: $band) {
                            Text("Choose").tag(AgeBand?.none)
                            ForEach(AgeBand.allCases) { Text($0.label).tag(AgeBand?.some($0)) }
                        }
                    } footer: { Text("OFTLY asks for an age range only, never a birth date. People under 13 can't create an account.") }
                }
                if let error { Section { Text(error).foregroundStyle(.red).accessibilityLabel("Error: \(error)") } }
                Section {
                    Button(action: submit) { HStack { Spacer(); if busy { ProgressView() } else { Text(creating ? "Create account" : "Sign in").bold() }; Spacer() } }
                        .disabled(busy || !valid)
                    Button(creating ? "I already have an account" : "Create an account") { creating.toggle(); error = nil }
                }
                if !creating {
                    Section { Link("Forgot your password?", destination: Legal.resetURL) }
                }
            }
            .navigationTitle("OFTLY")
            .scrollDismissesKeyboard(.interactively)
            .onSubmit { if valid { submit() } }
        }
    }

    private var valid: Bool { !email.isEmpty && !password.isEmpty && (!creating || (band != nil && band != .under13)) }

    private func submit() {
        focus = nil; busy = true; error = nil
        Task {
            defer { busy = false }
            do {
                if creating { try await session.register(email: email, password: password, name: name, band: band ?? .adult) }
                else { try await session.signIn(email: email, password: password) }
                password = ""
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
        NavigationStack {
            Form {
                Section { Picker("Your age", selection: $band) {
                    Text("Choose").tag(AgeBand?.none)
                    ForEach(AgeBand.allCases) { Text($0.label).tag(AgeBand?.some($0)) }
                } } footer: { Text("A range only, never a birth date. It can't be changed afterwards.") }
                if let error { Section { Text(error).foregroundStyle(.red) } }
                Section { Button("Continue") { Task { do { try await session.confirmAge(band ?? .adult) } catch { self.error = error.localizedDescription } } }.disabled(band == nil) }
                Section { Button("Sign out", role: .destructive) { Task { await session.signOut() } } }
            }.navigationTitle("One quick question")
        }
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
