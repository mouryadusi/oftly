import SwiftUI

struct SettingsView: View {
    @EnvironmentObject var session: Session
    @State private var exportURL: URL?
    @State private var busy = false
    @State private var message: String?
    @State private var confirmWipe = false
    @State private var deleting = false
    @State private var deletingApple = false
    @State private var password = ""

    var body: some View {
        Group {
            Form {
                if case .signedIn(let u) = session.state { Section("Account") { LabeledContent("Email", value: u.email); if !u.displayName.isEmpty { LabeledContent("Name", value: u.displayName) }
                    if let b = u.ageBand, let band = AgeBand(rawValue: b) { LabeledContent("Age range", value: band.label) } } }
                Section("Your data") {
                    Button("Export my data (JSON)") { Task { await export("/api/export", "oftly-export.json") } }
                    Button("Back up with photos (ZIP)") { Task { await export("/api/export/backup", "oftly-backup.zip") } }
                    Button("Delete my wardrobe data", role: .destructive) { confirmWipe = true }
                }
                Section("Display") { NavigationLink("Accessibility & display") { AccessibilityView() } }
                Section("Support") { NavigationLink("Connection report") { ConnectionReportView() } }
                Section("About") {
                    Link("Privacy policy", destination: Legal.privacyURL); Link("Terms of service", destination: Legal.termsURL); Link("Support", destination: Legal.supportURL)
                }
                if let message { Section { Text(message).foregroundStyle(Theme.mute) } }
                Section {
                    Button("Sign out") { Task { await session.signOut() } }
                    Button("Delete my account", role: .destructive) { if session.user?.appleLinked == true { deletingApple = true } else { deleting = true } }
                } footer: { Text("Deleting your account removes your wardrobe, photos, outfits and sign-in from OFTLY straight away. It can't be undone.") }
            }
            .scrollContentBackground(.hidden).background(Theme.paper).tint(Theme.accent)
            .navigationTitle("Settings").navigationBarTitleDisplayMode(.inline)
            .sheet(item: Binding(get: { exportURL.map(ShareItem.init) }, set: { if $0 == nil { exportURL = nil } })) { ShareSheet(url: $0.url) }
            .confirmationDialog("Delete all garments, outfits, photos and history? Your account stays.", isPresented: $confirmWipe, titleVisibility: .visible) {
                Button("Delete wardrobe data", role: .destructive) { Task { do { try await APIClient.shared.send("DELETE", "/api/data", query: ["confirm": "true"]); message = "Wardrobe data deleted." } catch { message = error.localizedDescription } } }
            }
            .sheet(isPresented: $deletingApple) { AppleDeleteSheet(usePassword: { deleting = true }) }
            .alert("Delete your account", isPresented: $deleting) {
                SecureField("Your password", text: $password)
                Button("Delete forever", role: .destructive) { let p = password; password = ""; Task { do { try await session.deleteAccount(password: p) } catch { message = error.localizedDescription } } }
                Button("Cancel", role: .cancel) { password = "" }
            } message: { Text("Enter your password to confirm.") }
        }
    }

    private func export(_ path: String, _ name: String) async {
        do { exportURL = try await APIClient.shared.download(path, suggestedName: name); message = nil } catch { message = error.localizedDescription }
    }
}

struct ShareItem: Identifiable { let url: URL; var id: URL { url } }
struct ShareSheet: UIViewControllerRepresentable {
    let url: URL
    func makeUIViewController(context: Context) -> UIActivityViewController { UIActivityViewController(activityItems: [url], applicationActivities: nil) }
    func updateUIViewController(_ vc: UIActivityViewController, context: Context) {}
}


/// What the app recently had trouble reaching: endpoint, kind and status only. No tokens, passwords or personal data are ever recorded.
struct ConnectionReportView: View {
    @State private var text = Diagnostics.shared.report
    var body: some View {
        ScrollView {
            Text(text.isEmpty ? "No failed requests since the app opened." : text).font(.footnote.monospaced()).foregroundStyle(Theme.ink)
                .frame(maxWidth: .infinity, alignment: .leading).padding(Theme.space).textSelection(.enabled)
        }
        .background(Theme.paper).navigationTitle("Connection report").navigationBarTitleDisplayMode(.inline)
        .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Clear") { Diagnostics.shared.clear(); text = "" } } }
    }
}
