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
    @State private var reminder = DailyReminder.load()
    @State private var reminderNote: String?

    var body: some View {
        Group {
            ScrollView {
                VStack(alignment: .leading, spacing: Atelier.section) {
                    PageHeader(eyebrow: "Account", title: "Settings", subtitle: "Your data, privacy and sign-in.")
                    if case .signedIn(let u) = session.state {
                        HStack(spacing: 14) {
                            Avatar(name: u.displayName.isEmpty ? u.email : u.displayName, size: 52)
                            VStack(alignment: .leading, spacing: 2) {
                                if !u.displayName.isEmpty { Text(u.displayName).font(.headline).foregroundStyle(Theme.ink) }
                                Text(u.email).font(.subheadline).foregroundStyle(Theme.mute)
                                if let b = u.ageBand, let band = AgeBand(rawValue: b) { Text(band.label).font(.caption).foregroundStyle(Theme.mute) }
                            }
                            Spacer(minLength: 0)
                        }.softCard()
                    }
                    RowGroup(title: "Your data") {
                        action("square.and.arrow.up", "Export my data", "A JSON file of everything in your account") { Task { await export("/api/export", "oftly-export.json") } }; RowDivider()
                        action("externaldrive", "Back up with photos", "A ZIP with your photos and cut-outs") { Task { await export("/api/export/backup", "oftly-backup.zip") } }; RowDivider()
                        action("trash", "Delete my wardrobe data", "Keeps your account, removes garments, outfits and photos", tint: Theme.danger) { confirmWipe = true }
                    }
                    RowGroup(title: "Reminders") {
                        VStack(alignment: .leading, spacing: 10) {
                            Toggle(isOn: Binding(get: { reminder.enabled }, set: { setReminder(enabled: $0) })) {
                                VStack(alignment: .leading, spacing: 2) {
                                    Text("Daily outfit reminder").foregroundStyle(Theme.ink)
                                    Text("A notification on this device only. Nothing is sent to a server.").font(.caption).foregroundStyle(Theme.mute)
                                }
                            }.tint(Theme.accent)
                            if reminder.enabled {
                                DatePicker("Time", selection: Binding(get: { reminderDate }, set: { setReminderTime($0) }), displayedComponents: .hourAndMinute).foregroundStyle(Theme.ink)
                            }
                            if let reminderNote { Text(reminderNote).font(.footnote).foregroundStyle(Theme.mute) }
                        }.padding(.vertical, 6)
                    }
                    RowGroup(title: "Display and support") {
                        NavigationLink { AccessibilityView() } label: { IconRow(icon: "textformat.size", title: "Accessibility & display", detail: "Text size, contrast, motion") }.buttonStyle(.plain); RowDivider()
                        NavigationLink { ConnectionReportView() } label: { IconRow(icon: "waveform.path.ecg", title: "Diagnostics", detail: "Network problems and crash reports, without personal data") }.buttonStyle(.plain)
                    }
                    RowGroup(title: "About") {
                        linkRow("lock", "Privacy policy", Legal.privacyURL); RowDivider()
                        linkRow("doc.text", "Terms of service", Legal.termsURL); RowDivider()
                        linkRow("questionmark.circle", "Support", Legal.supportURL)
                    }
                    if let message { Text(message).font(.footnote).foregroundStyle(Theme.mute).padding(.horizontal, 4) }
                    RowGroup(title: "Session") {
                        action("rectangle.portrait.and.arrow.right", "Sign out", nil) { Task { await session.signOut() } }; RowDivider()
                        action("person.crop.circle.badge.xmark", "Delete my account", "Removes your wardrobe, photos, outfits and sign-in at once. This can't be undone.", tint: Theme.danger) {
                            if session.user?.appleLinked == true { deletingApple = true } else { deleting = true }
                        }
                    }
                }.padding(.horizontal, Atelier.gutter).padding(.vertical, Theme.space)
            }
            .background(Theme.paper)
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

    private func action(_ icon: String, _ title: String, _ detail: String?, tint: Color = Theme.ink, _ run: @escaping () -> Void) -> some View {
        Button(action: run) { IconRow(icon: icon, title: title, detail: detail, tint: tint) }.buttonStyle(.plain)
    }
    private var reminderDate: Date { Calendar.current.date(from: DateComponents(hour: reminder.hour, minute: reminder.minute)) ?? Date() }
    private func setReminderTime(_ d: Date) {
        let c = Calendar.current.dateComponents([.hour, .minute], from: d)
        reminder.hour = c.hour ?? 8; reminder.minute = c.minute ?? 0; DailyReminder.save(reminder)
        Task { _ = await DailyReminder.enable(hour: reminder.hour, minute: reminder.minute) }
    }
    private func setReminder(enabled: Bool) {
        reminderNote = nil
        guard enabled else { reminder.enabled = false; DailyReminder.save(reminder); DailyReminder.cancel(); return }
        Task {
            switch await DailyReminder.enable(hour: reminder.hour, minute: reminder.minute) {
            case .scheduled: reminder.enabled = true
            case .denied: reminder.enabled = false; reminderNote = "Notifications are turned off for OFTLY. You can allow them in the iPhone Settings app."
            case .failed: reminder.enabled = false; reminderNote = "The reminder could not be set. Please try again."
            }
            DailyReminder.save(reminder)
        }
    }
    private func linkRow(_ icon: String, _ title: String, _ url: URL) -> some View {
        Link(destination: url) { IconRow(icon: icon, title: title) }.buttonStyle(.plain)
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
    @State private var text = ConnectionReportView.combined()
    /// Network problems since launch, then the crash/hang/performance summaries iOS (MetricKit) delivered. Stays on the device unless the person shares it.
    static func combined() -> String { "Network\n" + Diagnostics.shared.report + "\n\nSystem (Apple MetricKit)\n" + SystemDiagnostics.shared.report }
    var body: some View {
        ScrollView {
            Text(text.isEmpty ? "Nothing to show." : text).font(.footnote.monospaced()).foregroundStyle(Theme.ink)
                .frame(maxWidth: .infinity, alignment: .leading).padding(Theme.space).textSelection(.enabled)
        }
        .background(Theme.paper).navigationTitle("Diagnostics").navigationBarTitleDisplayMode(.inline)
        .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Clear") { Diagnostics.shared.clear(); SystemDiagnostics.shared.clear(); text = ConnectionReportView.combined() } } }
    }
}
