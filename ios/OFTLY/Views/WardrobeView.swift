import SwiftUI
import PhotosUI

/// Wardrobe: three places, as in a real one. Clothes hang on a stand, shoes sit on a rack, accessories are kept apart.
/// The server decides which section an item belongs to (category slot), so a shoe can never appear on a hanger.
struct WardrobeView: View {
    var startSection: WardrobeSection = .clothes
    @State private var section: WardrobeSection = .clothes
    @State private var items: [Garment] = []
    @State private var query = ""
    @State private var sort = "recent"
    @State private var status = ""
    @State private var loading = true
    @State private var error: String?
    @State private var adding = false
    @State private var justAdded: String?

    private var shown: [Garment] { status.isEmpty ? items : items.filter { $0.status == status } }

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                Picker("Section", selection: $section) { ForEach(WardrobeSection.allCases) { Text($0.tab).tag($0) } }
                    .pickerStyle(.segmented).padding(.horizontal, Theme.space).padding(.vertical, 8)
                if let justAdded { Text(justAdded).font(.subheadline).padding(10).frame(maxWidth: .infinity).background(Theme.panel).accessibilityAddTraits(.isStaticText) }
                content
            }
            .background(Theme.paper)
            .navigationTitle(section.title)
            .navigationDestination(for: Garment.self) { GarmentDetail(garment: $0, onChange: { Task { await load() } }) }
            .searchable(text: $query, prompt: "Search this section")
            .onSubmit(of: .search) { Task { await load() } }
            .onChange(of: query) { _, v in if v.isEmpty { Task { await load() } } }
            .onChange(of: section) { _, _ in items = []; loading = true; Task { await load() } }
            .onChange(of: sort) { _, _ in Task { await load() } }
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Menu {
                        Picker("Sort", selection: $sort) { Text("Newest").tag("recent"); Text("Name").tag("name"); Text("Most worn").tag("most_worn"); Text("Least worn").tag("least_worn") }
                        Picker("Status", selection: $status) { Text("Any status").tag(""); Text("Available").tag("available"); Text("In laundry").tag("laundry"); Text("Retired").tag("retired") }
                    } label: { Label("Sort and filter", systemImage: "line.3.horizontal.decrease") }
                }
                ToolbarItem(placement: .primaryAction) { Button { adding = true } label: { Label("Add a garment", systemImage: "plus") } }
            }
            .sheet(isPresented: $adding) { GarmentEditor(defaultSection: section) { saved in
                if let saved { section = saved.wardrobeSection; justAdded = "Added \(saved.name) to the \(saved.wardrobeSection.title.lowercased())."; Haptics.success() }
                Task { await load() } } }
            .refreshable { await load() }
            .task { section = startSection; await load() }
        }
    }

    @ViewBuilder private var content: some View {
        if loading && items.isEmpty { ProgressView().frame(maxWidth: .infinity, maxHeight: .infinity) }
        else if let error, items.isEmpty { ErrorState(message: error, retry: { Task { await load() } }) }
        else if shown.isEmpty {
            EmptyState(title: query.isEmpty && status.isEmpty ? "Nothing on the \(section.title.lowercased()) yet" : "Nothing matches",
                       text: query.isEmpty && status.isEmpty ? "Add a photo and OFTLY will place it here once you confirm what it is." : "Clear the search or the status filter to see everything.",
                       action: query.isEmpty && status.isEmpty ? "Add a garment" : nil) { adding = true }
        } else {
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 20, pinnedViews: [.sectionHeaders]) {
                    ForEach(section.grouped(shown), id: \.0) { group in
                        Section {
                            switch section {
                            case .clothes: HangerRail(items: group.1)
                            case .shoes: ShoeShelf(items: group.1)
                            case .accessories: AccessoryGrid(items: group.1)
                            }
                        } header: {
                            Text("\(group.0) · \(group.1.count)").font(.oftlySubheading).foregroundStyle(Theme.ink)
                                .frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, Theme.space).padding(.vertical, 6).background(Theme.paper)
                                .accessibilityAddTraits(.isHeader)
                        }
                    }
                }.padding(.bottom, 24)
            }
        }
    }

    private func load() async {
        do {
            var q = ["section": section.rawValue, "page_size": "100", "sort": sort]
            if !query.isEmpty { q["q"] = query }
            var all: [Garment] = []; var page = 1
            while true {
                q["page"] = String(page)
                let p: ItemPage = try await APIClient.shared.get("/api/items", query: q)
                all += p.items
                if page >= p.pages { break }
                page += 1
            }
            items = all; error = nil
        } catch { self.error = error.localizedDescription }
        loading = false
    }
}

/// A rod with garments hanging from it, scrolling sideways.
struct HangerRail: View {
    let items: [Garment]
    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            VStack(alignment: .leading, spacing: 0) {
                Rectangle().fill(Theme.ink).frame(height: 3).accessibilityHidden(true)
                HStack(alignment: .top, spacing: 14) {
                    ForEach(items) { g in
                        NavigationLink(value: g) {
                            VStack(spacing: 4) {
                                HangerShape().stroke(Theme.mute, lineWidth: 1.5).frame(width: 56, height: 24).accessibilityHidden(true)
                                RemoteImage(path: g.imagePath, label: "Photo of \(g.name)").frame(width: 120, height: 150).clipShape(RoundedRectangle(cornerRadius: 6))
                                Text(g.name).font(.footnote.weight(.semibold)).lineLimit(2).frame(width: 120)
                                Text(g.primaryColor).font(.caption).foregroundStyle(Theme.mute).lineLimit(1)
                            }
                        }.buttonStyle(.plain).accessibilityElement(children: .combine)
                    }
                }.padding(.top, 2)
            }.padding(.horizontal, Theme.space)
        }
    }
}

/// Shoes sit on a shelf board, never on hangers.
struct ShoeShelf: View {
    let items: [Garment]
    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            VStack(alignment: .leading, spacing: 0) {
                HStack(alignment: .bottom, spacing: 14) {
                    ForEach(items) { g in
                        NavigationLink(value: g) {
                            VStack(spacing: 4) {
                                RemoteImage(path: g.imagePath, label: "Photo of \(g.name)").frame(width: 130, height: 100).clipShape(RoundedRectangle(cornerRadius: 6))
                                Text(g.name).font(.footnote.weight(.semibold)).lineLimit(2).frame(width: 130)
                            }
                        }.buttonStyle(.plain).accessibilityElement(children: .combine)
                    }
                }
                Rectangle().fill(Theme.ink).frame(height: 6).accessibilityHidden(true)
            }.padding(.horizontal, Theme.space)
        }
    }
}

struct AccessoryGrid: View {
    let items: [Garment]
    private let cols = [GridItem(.adaptive(minimum: 100), spacing: 12)]
    var body: some View {
        LazyVGrid(columns: cols, spacing: 12) {
            ForEach(items) { g in
                NavigationLink(value: g) {
                    VStack(alignment: .leading, spacing: 4) {
                        RemoteImage(path: g.imagePath, label: "Photo of \(g.name)").frame(height: 100).clipShape(RoundedRectangle(cornerRadius: 6))
                        Text(g.name).font(.footnote.weight(.semibold)).lineLimit(2)
                    }
                }.buttonStyle(.plain).accessibilityElement(children: .combine)
            }
        }.padding(.horizontal, Theme.space)
    }
}

/// Hanger view: the garment large, its facts, when it was worn and which saved outfits contain it.
struct GarmentDetail: View {
    @State var garment: Garment
    let onChange: () -> Void
    @Environment(\.dismiss) private var dismiss
    @State private var confirm = false
    @State private var editing = false
    @State private var usage: Usage?
    @State private var error: String?

    private var doomed: [UsageOutfit] { (usage?.outfits ?? []).filter { $0.pieces <= 2 } }

    var body: some View {
        List {
            RemoteImage(path: garment.imagePath, label: "Photo of \(garment.name)").frame(height: 340).listRowInsets(EdgeInsets())
            Section("Details") {
                row("Section", garment.wardrobeSection.title); row("Category", garment.categoryLabel ?? garment.category); row("Colour", garment.primaryColor)
                row("Pattern", garment.pattern); row("Brand", garment.brand); row("Fabric", garment.material); row("Status", garment.status.capitalized); row("Notes", garment.notes)
                if let d = garment.createdAt { row("Added", String(d.prefix(10))) }
                if let n = garment.wearCount { row("Worn", n == 1 ? "1 time" : "\(n) times") }
                if let p = garment.price, p > 0, let n = garment.wearCount, n > 0 { row("Cost per wear", String(format: "%.2f (%.0f over %d %@)", p / Double(n), p, n, n == 1 ? "wear" : "wears")) }
            }
            Section("Wear history") {
                if let u = usage {
                    if u.wears.isEmpty { Text("Not worn yet. Wearing is recorded when you log an outfit.").foregroundStyle(.secondary) }
                    ForEach(u.wears) { Text($0.date) }
                } else { ProgressView() }
            }
            Section("In saved outfits") {
                if let u = usage {
                    if u.outfits.isEmpty { Text("Not part of a saved outfit.").foregroundStyle(.secondary) }
                    ForEach(u.outfits) { Text($0.name.isEmpty ? "Outfit \($0.id)" : $0.name) }
                }
            }
            if let error { Text(error).foregroundStyle(Theme.danger) }
            Section {
                Button(garment.favorite ? "Remove from favourites" : "Mark as favourite") { Task { await patch(GarmentPatch(favorite: !garment.favorite)) } }
                Button("Edit") { editing = true }
                if garment.status == "available", ["top", "outer", "bottom", "dress", "shoes", "bag", "accessory"].contains(garment.slot ?? "") {
                    NavigationLink("Style around this") { LooksView(anchor: garment) }
                } else { Text("Style Me does not combine this kind of piece yet.").font(.footnote).foregroundStyle(.secondary) }
                Button("Delete garment", role: .destructive) { confirm = true }
            }
        }
        .navigationTitle(garment.name).navigationBarTitleDisplayMode(.inline)
        .confirmationDialog(deleteText, isPresented: $confirm, titleVisibility: .visible) {
            Button("Delete", role: .destructive) { Task { do { try await APIClient.shared.send("DELETE", "/api/items/\(garment.id)"); Haptics.warning(); onChange(); dismiss() } catch { self.error = error.localizedDescription } } }
        }
        .sheet(isPresented: $editing) { GarmentEditor(editing: garment) { g in if let g { garment = g }; onChange(); Task { await loadUsage() } } }
        .task { await loadUsage() }
    }

    /// Mirrors the server rule: an outfit left with fewer than two pieces is removed, together with its diary entries.
    private var deleteText: String {
        if doomed.isEmpty { return "Delete this garment? Saved outfits that include it keep their other pieces." }
        return "Deleting this also removes \(doomed.count) saved outfit\(doomed.count == 1 ? "" : "s") that would be left with fewer than two pieces, and their diary entries."
    }
    private func loadUsage() async { usage = try? await APIClient.shared.get("/api/items/\(garment.id)/usage") }
    private func patch(_ p: GarmentPatch) async {
        do { garment = try await APIClient.shared.patch("/api/items/\(garment.id)", body: p); error = nil; onChange() } catch { self.error = error.localizedDescription }
    }
    @ViewBuilder private func row(_ k: String, _ v: String) -> some View { if !v.isEmpty { LabeledContent(k, value: v) } }
}

/// Add or edit a garment. Recognition is only shown when the server reports a real model; otherwise the person classifies it.
/// Whatever the suggestion is, the person confirms or corrects the category before anything is saved.
struct GarmentEditor: View {
    var defaultSection: WardrobeSection = .clothes
    var editing: Garment? = nil
    let onSaved: (Garment?) -> Void
    @Environment(\.dismiss) private var dismiss
    @State private var cats: [Category] = []
    @State private var g = NewGarment(name: "", category: "")
    @State private var picked: PhotosPickerItem?
    @State private var preview: UIImage?
    @State private var jpeg: Data?
    @State private var camera = false
    @State private var busy = false
    @State private var error: String?
    @State private var recognising = false
    @State private var suggestion: Suggestion?
    @State private var recognitionNote: String?

    var body: some View {
        NavigationStack {
            Form {
                Section(editing == nil ? "Photo (optional)" : "Replace photo (optional)") {
                    if let preview { Image(uiImage: preview).resizable().scaledToFit().frame(maxHeight: 220).accessibilityLabel("Selected photo") }
                    PhotosPicker(selection: $picked, matching: .images) { Label("Choose from your photos", systemImage: "photo") }
                    if UIImagePickerController.isSourceTypeAvailable(.camera) { Button { camera = true } label: { Label("Take a photo", systemImage: "camera") } }
                    if recognising { ProgressView("Checking the photo") }
                }
                Section {
                    TextField("Name, for example White linen shirt", text: $g.name)
                    Picker("Category", selection: $g.category) {
                        Text("Choose").tag("")
                        ForEach(WardrobeSection.allCases) { sec in
                            let list = cats.filter { $0.section == sec }
                            if !list.isEmpty { Section(sec.title) { ForEach(list) { Text($0.label).tag($0.id) } } }
                        }
                    }
                    if let suggestion, suggestion.category != g.category, let c = cats.first(where: { $0.id == suggestion.category }) {
                        Button("Suggested by the recognition model: \(c.label). Use it") { g.category = c.id }
                    }
                    TextField("Main colour", text: $g.primaryColor).textInputAutocapitalization(.never)
                    TextField("Brand (optional)", text: $g.brand)
                    TextField("Fabric (optional)", text: $g.material)
                    Stepper("Formality: \(g.formality) of 5", value: $g.formality, in: 1...5)
                } footer: {
                    Text(recognitionNote ?? "You choose the category yourself. OFTLY does not guess fabric, fit or style from photos.")
                }
                if let error { Section { Text(error).foregroundStyle(Theme.danger) } }
            }
            .navigationTitle(editing == nil ? "Add a garment" : "Edit garment").navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) { Button(busy ? "Saving" : "Save") { Task { await save() } }.disabled(busy || recognising || g.name.isEmpty || g.category.isEmpty) }
            }
            .fullScreenCover(isPresented: $camera) { CameraPicker { img in setImage(img) }.ignoresSafeArea() }
            .onChange(of: picked) { _, item in Task { if let d = try? await item?.loadTransferable(type: Data.self), let img = UIImage(data: d) { setImage(img) } } }
            .task {
                cats = (try? await APIClient.shared.get("/api/categories")) ?? []
                if let e = editing { g = NewGarment(name: e.name, category: e.category, primaryColor: e.primaryColor, pattern: e.pattern, brand: e.brand, material: e.material, notes: e.notes, formality: e.formality, image: e.image) }
            }
        }
    }

    /// Down-scales before upload so large libraries and cellular connections stay fast. The server re-encodes and strips metadata again.
    /// The photograph on the phone is never modified.
    private func setImage(_ img: UIImage) {
        let maxSide: CGFloat = 1600, s = min(1, maxSide / max(img.size.width, img.size.height))
        let size = CGSize(width: img.size.width * s, height: img.size.height * s)
        let r = UIGraphicsImageRenderer(size: size).image { _ in img.draw(in: CGRect(origin: .zero, size: size)) }
        preview = r; jpeg = r.jpegData(compressionQuality: 0.85)
        suggestion = nil; recognitionNote = nil
        Task { await upload() }
    }

    /// Upload happens as soon as a photo is chosen so that, if the server has a real recognition model, its suggestion can be shown
    /// before the person picks a category. If there is no model the note says so; nothing is invented.
    private func upload() async {
        guard let jpeg else { return }
        recognising = true; defer { recognising = false }
        do {
            let up: UploadResult = try await APIClient.shared.upload("/api/uploads", jpeg: jpeg)
            g.image = up.image
            if g.primaryColor.isEmpty, let c = up.suggestedColor { g.primaryColor = c }
            if let r = up.recognition, r.available {
                suggestion = r.suggestion
                recognitionNote = r.suggestion == nil ? "The recognition model could not tell what this is. Choose the category yourself." : "The category above is only a suggestion. You confirm it."
            } else { recognitionNote = "Automatic recognition is not available on this server. Choose the category yourself." }
        } catch { self.error = error.localizedDescription }
    }

    private func save() async {
        busy = true; defer { busy = false }
        do {
            let saved: Garment
            if let e = editing { saved = try await APIClient.shared.patch("/api/items/\(e.id)", body: g.patch) }
            else { saved = try await APIClient.shared.post("/api/items", body: g, idempotent: true) }
            Haptics.success(); onSaved(saved); dismiss()
        } catch { self.error = error.localizedDescription }
    }
}

struct CameraPicker: UIViewControllerRepresentable {
    let onImage: (UIImage) -> Void
    @Environment(\.dismiss) private var dismiss
    func makeUIViewController(context: Context) -> UIImagePickerController {
        let p = UIImagePickerController(); p.sourceType = .camera; p.delegate = context.coordinator; return p
    }
    func updateUIViewController(_ vc: UIImagePickerController, context: Context) {}
    func makeCoordinator() -> Coordinator { Coordinator(self) }
    final class Coordinator: NSObject, UIImagePickerControllerDelegate, UINavigationControllerDelegate {
        let parent: CameraPicker
        init(_ p: CameraPicker) { parent = p }
        func imagePickerController(_ picker: UIImagePickerController, didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey: Any]) {
            if let img = info[.originalImage] as? UIImage { parent.onImage(img) }
            parent.dismiss()
        }
        func imagePickerControllerDidCancel(_ picker: UIImagePickerController) { parent.dismiss() }
    }
}

struct EmptyState: View {
    let title: String; let text: String; var action: String? = nil; var run: (() -> Void)? = nil
    var body: some View {
        VStack(spacing: 12) {
            Text(title).font(.title3.weight(.semibold)); Text(text).foregroundStyle(.secondary).multilineTextAlignment(.center)
            if let action, let run { Button(action, action: run).buttonStyle(.borderedProminent) }
        }.padding(32).frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}

struct ErrorState: View {
    let message: String; let retry: () -> Void
    var body: some View {
        VStack(spacing: 12) { Text("That didn't load").font(.title3.weight(.semibold)); Text(message).foregroundStyle(.secondary).multilineTextAlignment(.center)
            Button("Try again", action: retry).buttonStyle(.borderedProminent) }.padding(32).frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}
