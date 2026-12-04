import SwiftUI
import PhotosUI

/// Pull individual garments out of outfit photos. The server cuts each item out and removes the background as an UNSAVED draft;
/// the person reviews, corrects or switches off each one, and only the confirmed items are added to the closet.
/// Requires an operator-configured recognition model; without one this screen says so and does nothing.
struct ExtractView: View {
    @State private var status: ExtractStatus?
    @State private var picks: [PhotosPickerItem] = []
    @State private var images: [UIImage] = []
    @State private var jpegs: [Data] = []
    @State private var busy = false
    @State private var error: String?
    @State private var result: ExtractResult?
    @State private var drafts: [ExtractDraft] = []
    @State private var categories: [Category] = []
    @State private var confirmed: ConfirmResult?
    @State private var outfitSaved = false
    @State private var editingDraft: String?
    @State private var adding = false
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                MagHero(title: "Add from", emphasis: "photos", text: "Pick up to six outfit photos. OFTLY finds each garment, then you check them before anything is added to your closet.")
                if let s = status, !s.available {
                    VStack(alignment: .leading, spacing: 8) {
                        Text(s.reason ?? "Garment cut-outs are not available on this server.").foregroundStyle(Theme.danger)
                        Text("Nothing is added until a recognition model is set up on the server. You can still add items by hand or from a product link.").font(.footnote).foregroundStyle(Theme.mute)
                    }.oftlyCard()
                }
                if let s = status, s.available, !(s.evaluation?.claimsAllowed ?? false) {
                    Text("Garment recognition is experimental and has not been accuracy-tested yet. Check every item before it is added.").font(.footnote).foregroundStyle(Theme.mute).oftlyCard()
                }
                if let error { Text(error).foregroundStyle(Theme.danger).accessibilityLabel("Error: \(error)") }
                if let r = result { results(r) } else { picker }
            }.padding(Theme.space)
        }
        .background(Theme.paper)
        .navigationTitle("Add from photos").navigationBarTitleDisplayMode(.inline)
        .task {
            status = try? await APIClient.shared.get("/api/extract/status")
            categories = (try? await APIClient.shared.get("/api/categories")) ?? []
        }
        .onDisappear { let t = drafts.map(\.token); if !t.isEmpty { Task { try? await APIClient.shared.send("POST", "/api/extract/discard", body: DiscardBody(tokens: t)) } } }
        .onChange(of: picks) { _, items in Task { await load(items) } }
    }

    private var picker: some View {
        VStack(alignment: .leading, spacing: 12) {
            SectionTitle("Your photos")
            if !images.isEmpty {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack { ForEach(Array(images.enumerated()), id: \.offset) { i, im in
                        Image(uiImage: im).resizable().scaledToFill().frame(width: 84, height: 112).clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                            .accessibilityLabel("Photo \(i + 1) of \(images.count)")
                    } }
                }
            }
            PhotosPicker(selection: $picks, maxSelectionCount: 6, matching: .images) { Label(images.isEmpty ? "Choose photos" : "Change photos", systemImage: "photo.on.rectangle").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle())
            Text("JPEG or PNG, up to 8 MB each. Show the whole outfit in good light. Photos stay private to your account.").font(.footnote).foregroundStyle(Theme.mute)
            Button { Task { await run() } } label: { Group { if busy { ProgressView().tint(Theme.onAccent) } else { Text("Find garments") } }.frame(maxWidth: .infinity) }
                .buttonStyle(PrimaryButtonStyle()).disabled(jpegs.isEmpty || busy || !(status?.available ?? false))
            if busy { Text("Finding garments and removing backgrounds…").font(.footnote).foregroundStyle(Theme.mute) }
        }.oftlyCard()
    }

    @ViewBuilder private func results(_ r: ExtractResult) -> some View {
        let chosen = drafts.filter(\.included)
        VStack(alignment: .leading, spacing: 12) {
            if let done = confirmed {
                Text(done.saved > 0 ? "Added \(done.saved) item\(done.saved == 1 ? "" : "s") to your closet" : "Nothing was added").font(.oftlyHeading).foregroundStyle(Theme.ink)
                if done.failed > 0 {
                    Text(done.results.filter { $0.status != "saved" }.compactMap(\.reason).joined(separator: " ")).font(.footnote).foregroundStyle(Theme.danger)
                }
                if done.savedIds.count >= 2 {
                    // The garments stay separate closet items; this also records that they were worn together, as a saved outfit that points at them.
                    Button { Task { await saveOutfit(done.savedIds) } } label: { Text(outfitSaved ? "Outfit saved" : "Also save these as one outfit").frame(maxWidth: .infinity) }
                        .buttonStyle(QuietButtonStyle()).disabled(outfitSaved || busy)
                }
                Button { dismiss() } label: { Text("Done").frame(maxWidth: .infinity) }.buttonStyle(PrimaryButtonStyle())
            } else {
                Text(drafts.isEmpty ? "No items to add" : "We found these items in your outfit!").font(.oftlyHeading).foregroundStyle(Theme.ink)
                Text("Nothing is in your closet yet. \(drafts.count) found · \(r.duplicates) already in your closet · \(r.failed) couldn’t be used").font(.footnote).foregroundStyle(Theme.mute)
                ForEach(r.photos) { p in
                    if let m = p.message, !m.isEmpty, drafts.isEmpty || !p.items.contains(where: { $0.status == "staged" }) {
                        Text(m).font(.footnote).foregroundStyle(Theme.danger)
                    }
                    ForEach(p.items.filter { $0.status != "staged" }, id: \.uid) { it in
                        HStack(spacing: 12) {
                            RemoteImage(path: it.imageUrl, label: it.name).frame(width: 40, height: 52).background(Theme.sand).clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
                            VStack(alignment: .leading, spacing: 2) {
                                Text(it.name).foregroundStyle(Theme.ink)
                                Text(label(it)).font(.footnote).foregroundStyle(it.status == "failed" ? Theme.danger : Theme.mute)
                            }
                        }.oftlyCard()
                    }
                }
                ForEach($drafts) { $d in
                    HStack(spacing: 12) {
                        Toggle("", isOn: $d.included).labelsHidden().accessibilityLabel("Add \(d.name) to my closet")
                        RemoteImage(path: d.imageUrl, label: d.name).frame(width: 56, height: 72).background(Theme.sand).clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
                        VStack(alignment: .leading, spacing: 2) {
                            Text(d.name).foregroundStyle(d.included ? Theme.ink : Theme.mute)
                            Text(categoryLabel(d.category) + (d.colour.isEmpty ? "" : " · " + d.colour)).font(.footnote).foregroundStyle(Theme.mute)
                            if !d.uncertain.isEmpty { Text("Please check: " + d.uncertain.joined(separator: ", ")).font(.footnote).foregroundStyle(Theme.rose) }
                        }
                        Spacer(minLength: 4)
                        Button { editingDraft = d.token } label: { Image(systemName: "pencil").frame(minWidth: Theme.minTap, minHeight: Theme.minTap) }
                            .accessibilityLabel("Correct \(d.name)")
                    }.oftlyCard().opacity(d.included ? 1 : 0.55)
                }
                if !drafts.isEmpty {
                    Text("Are these items correct?").font(.headline).foregroundStyle(Theme.ink).padding(.top, 4)
                    Text("Switch off anything that is wrong, or tap the pencil to fix its name, category or colour. Recognition is never certain, and colours in particular can be off in poor light.").font(.footnote).foregroundStyle(Theme.mute)
                    Button { Task { await confirm() } } label: { Group { if busy { ProgressView().tint(Theme.onAccent) } else { Text(chosen.count == drafts.count ? "Yes, add all \(chosen.count)" : "Add \(chosen.count) selected") } }.frame(maxWidth: .infinity) }
                        .buttonStyle(PrimaryButtonStyle()).disabled(chosen.isEmpty || busy)
                }
                Button { adding = true } label: { Label("Add a missing item by hand", systemImage: "plus").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle())
                HStack {
                    Button("Start over") { Task { await discardAll(); result = nil; images = []; jpegs = []; picks = [] } }.buttonStyle(GhostButtonStyle())
                    Spacer()
                    if !drafts.isEmpty { Button("Discard all", role: .destructive) { Task { await discardAll(); dismiss() } }.buttonStyle(GhostButtonStyle()) }
                }
            }
            if let error { Text(error).font(.footnote).foregroundStyle(Theme.danger) }
        }
        .sheet(isPresented: $adding) { GarmentEditor { _ in } }
        .sheet(isPresented: Binding(get: { editingDraft != nil }, set: { if !$0 { editingDraft = nil } })) {
            if let t = editingDraft, let i = drafts.firstIndex(where: { $0.token == t }) {
                DraftEditor(draft: $drafts[i], categories: categories)
            }
        }
    }

    private func categoryLabel(_ id: String) -> String { categories.first { $0.id == id }?.label ?? id.replacingOccurrences(of: "_", with: " ").capitalized }

    private func confirm() async {
        busy = true; error = nil; defer { busy = false }
        let body = ConfirmBody(items: drafts.filter(\.included).map { ConfirmEntry(token: $0.token, name: $0.name, category: $0.category, primaryColor: $0.colour) })
        do {
            let rest = drafts.filter { !$0.included }.map(\.token)
            let out: ConfirmResult = try await APIClient.shared.post("/api/extract/confirm", body: body)
            if !rest.isEmpty { try? await APIClient.shared.send("POST", "/api/extract/discard", body: DiscardBody(tokens: rest)) }
            drafts = []; confirmed = out; Haptics.success()
        } catch { self.error = error.localizedDescription }
    }

    private func saveOutfit(_ ids: [Int]) async {
        busy = true; error = nil; defer { busy = false }
        do {
            let _: SavedOutfit = try await APIClient.shared.post("/api/outfits", body: OutfitSave(name: "From my outfit photo", itemIds: ids, reason: "Worn together in one photo."), idempotent: true)
            outfitSaved = true; Haptics.success()
        } catch { self.error = error.localizedDescription }
    }

    /// Unconfirmed drafts never reach the closet; this also frees their temporary files straight away (the server removes stragglers after a day).
    private func discardAll() async {
        let tokens = drafts.map(\.token); drafts = []
        if !tokens.isEmpty { try? await APIClient.shared.send("POST", "/api/extract/discard", body: DiscardBody(tokens: tokens)) }
    }

    private func label(_ it: ExtractItem) -> String {
        switch it.status {
        case "saved": return "Added to your closet" + (it.groupLabel.map { " · \($0)" } ?? "")
        case "duplicate": return it.reason?.isEmpty == false ? it.reason! : "Already in your closet"
        default: return it.reason?.isEmpty == false ? it.reason! : "Could not be added"
        }
    }

    private func load(_ items: [PhotosPickerItem]) async {
        var ims: [UIImage] = [], js: [Data] = []
        for it in items {
            guard let d = try? await it.loadTransferable(type: Data.self), let img = UIImage(data: d) else { continue }
            let maxSide: CGFloat = 2048, s = min(1, maxSide / max(img.size.width, img.size.height))
            let size = CGSize(width: img.size.width * s, height: img.size.height * s)
            let r = UIGraphicsImageRenderer(size: size).image { _ in img.draw(in: CGRect(origin: .zero, size: size)) }
            if let j = r.jpegData(compressionQuality: 0.85), j.count <= 8_000_000 { ims.append(r); js.append(j) }
        }
        images = ims; jpegs = js; error = items.count != ims.count ? "Some photos could not be read and were skipped." : nil
    }

    private func run() async {
        busy = true; error = nil; defer { busy = false }
        do { result = try await APIClient.shared.uploadMany("/api/extract", query: ["stage": "true"], jpegs: jpegs)
            drafts = result?.photos.flatMap(\.items).compactMap(ExtractDraft.init) ?? []; confirmed = nil; Haptics.success() }
        catch { self.error = error.localizedDescription }
    }
}


/// Fix a detected item before it is added: name, category and colour.
struct DraftEditor: View {
    @Binding var draft: ExtractDraft
    let categories: [Category]
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        NavigationStack {
            Form {
                Section("Name") { TextField("Name", text: $draft.name) }
                Section("Category") {
                    Picker("Category", selection: $draft.category) { ForEach(categories) { Text($0.label).tag($0.id) } }
                }
                Section("Colour") { TextField("e.g. navy, camel, charcoal", text: $draft.colour).textInputAutocapitalization(.never) }
            }
            .navigationTitle("Correct item").navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() }.disabled(draft.name.trimmingCharacters(in: .whitespaces).isEmpty) } }
        }
    }
}
