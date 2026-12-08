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
    @State private var extracting = false
    @EnvironmentObject private var session: Session
    @State private var showWelcome = false
    @State private var adding = false
    @State private var addHub = false
    @State private var pendingAdd: AddChoice?
    @State private var justAdded: String?
    @State private var categoryFilter = ""
    @State private var selecting = false
    @State private var selected: Set<Int> = []
    @State private var confirmBulkDelete = false
    @State private var bulkBusy = false

    private var shown: [Garment] { items.filter { (status.isEmpty || $0.status == status) && (categoryFilter.isEmpty || $0.category == categoryFilter) } }
    /// Categories present in this section, for the filter row (derived from the person's own items).
    private var categoriesHere: [(id: String, label: String)] {
        var seen = Set<String>(); var out: [(String, String)] = []
        for g in items where seen.insert(g.category).inserted { out.append((g.category, g.categoryLabel ?? g.category.capitalized)) }
        return out.sorted { $0.1 < $1.1 }
    }

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                PageHeader(eyebrow: "Closet", title: "Your", emphasis: "closet", subtitle: items.isEmpty ? "Everything you own, in one place." : "\(items.count) piece\(items.count == 1 ? "" : "s") in your \(section.title.lowercased()).")
                    .frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, Theme.space).padding(.top, 4)
                HStack(spacing: 8) {
                    ForEach(WardrobeSection.allCases) { sec in Chip(title: sec.tab, selected: section == sec) { section = sec } }
                    Spacer(minLength: 0)
                }.padding(.horizontal, Theme.space).padding(.vertical, 10)
                if categoriesHere.count > 1 {
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 8) {
                            Chip(title: "All", selected: categoryFilter.isEmpty) { categoryFilter = "" }
                            ForEach(categoriesHere, id: \.id) { c in Chip(title: c.label, selected: categoryFilter == c.id) { categoryFilter = c.id } }
                        }.padding(.horizontal, Theme.space)
                    }.padding(.bottom, 8)
                }
                if let justAdded { Text(justAdded).font(.subheadline).padding(10).frame(maxWidth: .infinity).background(Theme.sand) }
                content
            }
            .background(Theme.paper)
            .oftlyChrome(onAdd: { addHub = true })
            .navigationDestination(for: Garment.self) { GarmentDetail(garment: $0, onChange: { Task { await load() } }) }
            .searchable(text: $query, prompt: "Search this section")
            .onSubmit(of: .search) { Task { await load() } }
            .onChange(of: query) { _, v in if v.isEmpty { Task { await load() } } }
            .onChange(of: section) { _, _ in items = []; loading = true; categoryFilter = ""; selecting = false; selected = []; Task { await load() } }
            .onChange(of: sort) { _, _ in Task { await load() } }
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Button(selecting ? "Cancel" : "Select") { selecting.toggle(); selected = [] }.disabled(shown.isEmpty).accessibilityHint("Choose several garments to change at once")
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Menu {
                        Button { extracting = true } label: { Label("Add from photos", systemImage: "scissors") }
                        Picker("Sort", selection: $sort) { Text("Newest").tag("recent"); Text("Name").tag("name"); Text("Most worn").tag("most_worn"); Text("Least worn").tag("least_worn") }
                        Picker("Status", selection: $status) { Text("Any status").tag(""); Text("Available").tag("available"); Text("In laundry").tag("laundry"); Text("Retired").tag("retired") }
                    } label: { Label("Sort and filter", systemImage: "line.3.horizontal.decrease").foregroundStyle(Theme.accent) }
                }
            }
            .sheet(isPresented: $addHub, onDismiss: {
                switch pendingAdd { case .photos: extracting = true; case .manual: adding = true; case nil: break }
                pendingAdd = nil
            }) {
                AddClothesHub { pendingAdd = $0; addHub = false }.presentationDetents([.medium, .large]).presentationDragIndicator(.visible)
            }
            .sheet(isPresented: $adding) { GarmentEditor(defaultSection: section) { saved in
                if let saved { section = saved.wardrobeSection; justAdded = "Added \(saved.name) to the \(saved.wardrobeSection.title.lowercased())."; Haptics.success() }
                Task { await load() } } }
            .sheet(isPresented: $showWelcome, onDismiss: { if let uid = session.user?.id { UserDefaults.standard.set(true, forKey: "welcomeShown.\(uid)") } }) {
                WelcomeSheet(addClothes: { showWelcome = false; extracting = true }, later: { showWelcome = false })
                    .presentationDetents([.medium]).presentationDragIndicator(.visible)
            }
            .sheet(isPresented: $extracting, onDismiss: { Task { await load() } }) { NavigationStack { ExtractView().toolbar { ToolbarItem(placement: .confirmationAction) { Button("Done") { extracting = false } } } } }
            .refreshable { await load() }
            .task { section = startSection; await load() }
        }
    }

    @ViewBuilder private var content: some View {
        if loading && items.isEmpty { ClosetSkeleton() }
        else if let error, items.isEmpty { PremiumError(message: error) { Task { await load() } }.padding(Theme.space) }
        else if shown.isEmpty {
            PremiumEmpty(icon: "hanger", title: query.isEmpty && status.isEmpty ? "Nothing on the \(section.title.lowercased()) yet" : "Nothing matches",
                         message: query.isEmpty && status.isEmpty ? "Add a photo and OFTLY will place it here once you confirm what it is." : "Clear the search or the status filter to see everything.",
                         action: query.isEmpty && status.isEmpty ? "Add clothes" : nil) { addHub = true }
            Spacer(minLength: 0)
        } else {
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 20, pinnedViews: [.sectionHeaders]) {
                    ForEach(section.grouped(shown), id: \.0) { group in
                        Section {
                            GarmentGrid(items: group.1, selection: selecting ? $selected : nil)
                        } header: {
                            Text("\(group.0) · \(group.1.count)").font(.system(.headline, design: .serif)).foregroundStyle(Theme.ink)
                                .frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, Theme.space).padding(.vertical, 6).background(Theme.paper)
                                .accessibilityAddTraits(.isHeader)
                        }
                    }
                }.padding(.bottom, 24)
            }
            .safeAreaInset(edge: .bottom) { if selecting { bulkBar } }
        }
    }

    /// Bulk actions on the selected garments. Each runs per item, so one failure never blocks the others; the result says how many worked.
    private var bulkBar: some View {
        VStack(spacing: 8) {
            HStack {
                Text(selected.isEmpty ? "Select garments" : "\(selected.count) selected").font(.subheadline.weight(.semibold)).foregroundStyle(Theme.ink)
                Spacer()
                Button(selected.count == shown.count ? "Select none" : "Select all") { selected = selected.count == shown.count ? [] : Set(shown.map(\.id)) }.font(.subheadline)
            }
            HStack(spacing: 8) {
                Button { Task { await bulk(GarmentPatch(favorite: true)) } } label: { Label("Favourite", systemImage: "heart").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle())
                Button { Task { await bulk(GarmentPatch(status: "laundry")) } } label: { Label("Laundry", systemImage: "tshirt").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle())
                Button(role: .destructive) { confirmBulkDelete = true } label: { Label("Delete", systemImage: "trash").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle())
            }.disabled(selected.isEmpty || bulkBusy)
        }
        .padding(.horizontal, Theme.space).padding(.vertical, 10).background(.bar)
        .confirmationDialog("Delete \(selected.count) garment\(selected.count == 1 ? "" : "s")?", isPresented: $confirmBulkDelete, titleVisibility: .visible) {
            Button("Delete", role: .destructive) { Task { await bulkDelete() } }
        } message: { Text("This removes them from your closet and from outfits that use them.") }
    }

    private func bulk(_ patch: GarmentPatch) async {
        guard !bulkBusy else { return }
        bulkBusy = true; defer { bulkBusy = false }
        var failed = 0
        for id in selected {
            do { let _: Garment = try await APIClient.shared.patch("/api/items/\(id)", body: patch) } catch { failed += 1 }
        }
        justAdded = failed == 0 ? "Updated \(selected.count) garment\(selected.count == 1 ? "" : "s")." : "Updated \(selected.count - failed); \(failed) could not be changed. Try those again."
        if failed == 0 { selecting = false; selected = [] }
        await load()
    }

    private func bulkDelete() async {
        guard !bulkBusy else { return }
        bulkBusy = true; defer { bulkBusy = false }
        var failed: Set<Int> = []
        for id in selected {
            do { try await APIClient.shared.send("DELETE", "/api/items/\(id)") } catch { failed.insert(id) }
        }
        justAdded = failed.isEmpty ? "Deleted \(selected.count) garment\(selected.count == 1 ? "" : "s")." : "\(failed.count) could not be deleted. They are still selected: try again."
        selected = failed; if failed.isEmpty { selecting = false }
        await load()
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
            // First run: an empty closet and no earlier welcome for this account -> invite them to build it (once; never a walkthrough).
            if all.isEmpty, query.isEmpty, section == .clothes, let uid = session.user?.id, !UserDefaults.standard.bool(forKey: "welcomeShown.\(uid)") {
                showWelcome = true
            }
        } catch { self.error = error.localizedDescription }
        loading = false
    }
}

/// Editorial closet grid: two columns of portrait cards, each with its name and category underneath, a heart for favourites and a badge when a piece
/// is not available. Cards fade in with a short stagger (fade only when motion is reduced). Everything a card shows is also in its VoiceOver label.
struct GarmentGrid: View {
    let items: [Garment]
    /// When set, tapping a card selects it instead of opening it (closet multi-select).
    var selection: Binding<Set<Int>>? = nil
    private let cols = Array(repeating: GridItem(.flexible(), spacing: 14), count: 2)
    var body: some View {
        LazyVGrid(columns: cols, spacing: 18) {
            ForEach(Array(items.enumerated()), id: \.element.id) { index, g in
                Group {
                    if let sel = selection {
                        Button { if sel.wrappedValue.contains(g.id) { sel.wrappedValue.remove(g.id) } else { sel.wrappedValue.insert(g.id) } } label: { card(g).overlay(alignment: .topLeading) {
                            Image(systemName: sel.wrappedValue.contains(g.id) ? "checkmark.circle.fill" : "circle").font(.title3).foregroundStyle(sel.wrappedValue.contains(g.id) ? Theme.accent : Theme.mute).padding(8).background(Circle().fill(Theme.paper.opacity(0.9)).padding(5)) } }
                    } else { NavigationLink(value: g) { card(g) } }
                }
                    .buttonStyle(.plain)
                    .accessibilityValue(selection.map { $0.wrappedValue.contains(g.id) ? "selected" : "not selected" } ?? "")
                    .oftlyAppear(delay: Double(index % 8) * 0.04)
                    .accessibilityElement(children: .ignore)
                    .accessibilityLabel("\(g.name)\(g.categoryLabel.map { ", \($0)" } ?? "")\(g.favorite ? ", favourite" : "")\(g.status != "available" ? ", \(g.status)" : "")")
                    .accessibilityAddTraits(.isButton)
            }
        }.padding(.horizontal, Theme.space)
    }

    private func card(_ g: Garment) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            RemoteImage(path: g.imagePath, label: "").aspectRatio(3.0 / 4.0, contentMode: .fit)
                .background(Theme.sand)
                .clipShape(RoundedRectangle(cornerRadius: Theme.radius, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: Theme.radius, style: .continuous).stroke(Theme.line, lineWidth: 1))
                                .overlay(alignment: .topTrailing) {
                    if g.favorite { Image(systemName: "heart.fill").font(.caption).foregroundStyle(Theme.rose).padding(8) }
                }
                .overlay(alignment: .bottomTrailing) {
                    if (A11yGlobal.s["cvd"] ?? "off") != "off", !g.primaryColor.isEmpty {
                        Text(g.primaryColor.capitalized).font(.caption2.weight(.semibold)).foregroundStyle(Theme.ink)
                            .padding(.horizontal, 7).padding(.vertical, 3).background(Capsule().fill(Theme.paper.opacity(0.92))).padding(6)
                    }
                }
                .overlay(alignment: .bottomLeading) {
                    if g.status != "available" {
                        Text(g.status.capitalized).font(.caption2.weight(.semibold)).foregroundStyle(Theme.onAccent)
                            .padding(.horizontal, 7).padding(.vertical, 3).background(Capsule().fill(Theme.accent)).padding(6)
                    }
                }
            VStack(alignment: .leading, spacing: 2) {
                Text(g.name).font(.subheadline.weight(.semibold)).foregroundStyle(Theme.ink).lineLimit(1)
                Text(g.categoryLabel ?? g.category.capitalized).font(.caption).foregroundStyle(Theme.mute).lineLimit(1)
            }.padding(.horizontal, 2)
        }
    }
}

/// Placeholder cards while the closet loads.
struct ClosetSkeleton: View {
    var body: some View {
        LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 14), count: 2), spacing: 18) {
            ForEach(0..<6, id: \.self) { _ in Skeleton(height: 220, radius: 14) }
        }.padding(Theme.space)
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
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                RemoteImage(path: garment.imagePath, label: "Photo of \(garment.name)").frame(maxWidth: .infinity).frame(height: 420)
                    .photoFrame(radius: 22)
                PageHeader(eyebrow: garment.categoryLabel ?? garment.category, title: garment.name)
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 8) {
                        ForEach([garment.primaryColor, garment.pattern, garment.brand, garment.status.capitalized].compactMap { $0 }.filter { !$0.isEmpty }, id: \.self) { t in
                            Text(t).font(.footnote.weight(.medium)).foregroundStyle(Theme.ink).padding(.horizontal, 12).frame(minHeight: 32)
                                .background(Capsule().fill(Theme.paper2)).overlay(Capsule().stroke(Theme.line, lineWidth: 1))
                        }
                    }
                }
                VStack(alignment: .leading, spacing: 10) {
                    SectionHeader(title: "Details")
                    row("Section", garment.wardrobeSection.title); row("Category", garment.categoryLabel ?? garment.category); row("Colour", garment.primaryColor)
                    row("Pattern", garment.pattern); row("Brand", garment.brand); row("Fabric", garment.material); row("Status", garment.status.capitalized); row("Notes", garment.notes)
                    if let d = garment.createdAt { row("Added", String(d.prefix(10))) }
                    if let n = garment.wearCount { row("Worn", n == 1 ? "1 time" : "\(n) times") }
                    if let p = garment.price, p > 0, let n = garment.wearCount, n > 0 { row("Cost per wear", String(format: "%.2f (%.0f over %d %@)", p / Double(n), p, n, n == 1 ? "wear" : "wears")) }
                }.oftlyCard()
                VStack(alignment: .leading, spacing: 8) {
                    SectionHeader(title: "Wear history")
                    if let u = usage {
                        if u.wears.isEmpty { Text("Not worn yet. Wearing is recorded when you log an outfit.").foregroundStyle(Theme.mute) }
                        ForEach(u.wears) { Text($0.date).foregroundStyle(Theme.ink) }
                    } else { ProgressView() }
                }.oftlyCard()
                VStack(alignment: .leading, spacing: 8) {
                    SectionHeader(title: "In saved outfits")
                    if let u = usage {
                        if u.outfits.isEmpty { Text("Not part of a saved outfit.").foregroundStyle(Theme.mute) }
                        ForEach(u.outfits) { Text($0.name.isEmpty ? "Outfit \($0.id)" : $0.name).foregroundStyle(Theme.ink) }
                    } else { ProgressView() }
                }.oftlyCard()
                if let error { Text(error).foregroundStyle(Theme.danger) }
                VStack(spacing: 10) {
                    if garment.status == "available", ["top", "outer", "bottom", "dress", "shoes", "bag", "accessory"].contains(garment.slot ?? "") {
                        NavigationLink { LooksView(anchor: garment) } label: { Text("Style around this").frame(maxWidth: .infinity) }.buttonStyle(PrimaryButtonStyle())
                    } else { Text("Style Me does not combine this kind of piece yet.").font(.footnote).foregroundStyle(Theme.mute) }
                    HStack(spacing: 10) {
                        Button { Task { await patch(GarmentPatch(favorite: !garment.favorite)) } } label: { Text(garment.favorite ? "Unfavourite" : "Favourite").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle())
                        Button { editing = true } label: { Text("Edit").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle())
                    }
                    Button("Delete garment", role: .destructive) { confirm = true }.buttonStyle(GhostButtonStyle()).foregroundStyle(Theme.danger)
                }
            }.padding(Theme.space)
        }
        .background(Theme.paper)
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
    @ViewBuilder private func row(_ k: String, _ v: String) -> some View {
        if !v.isEmpty { HStack(alignment: .firstTextBaseline) { Text(k).foregroundStyle(Theme.mute); Spacer(minLength: 12); Text(v).foregroundStyle(Theme.ink).multilineTextAlignment(.trailing) }.font(.subheadline) }
    }
}

/// Add or edit a garment. Recognition is only shown when the server reports a real model; otherwise the person classifies it.
/// Whatever the suggestion is, the person confirms or corrects the category before anything is saved.
struct GarmentEditor: View {
    var defaultSection: WardrobeSection = .clothes
    var editing: Garment? = nil
    let onSaved: (Garment?) -> Void
    @Environment(\.dismiss) private var dismiss
    @State private var cats: [Category] = []
    @State private var colourNote: String?
    @State private var colourChoices: [String] = []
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
    @State private var link = ""
    @State private var importing = false
    @State private var importNote: String?

    var body: some View {
        NavigationStack {
            Form {
                Section(editing == nil ? "Photo (optional)" : "Replace photo (optional)") {
                    if preview == nil, editing == nil, let im = g.image { RemoteImage(path: "/media/\(im)", label: "Imported photo").frame(height: 160) }
                    if let preview { Image(uiImage: preview).resizable().scaledToFit().frame(maxHeight: 220).accessibilityLabel("Selected photo") }
                    PhotosPicker(selection: $picked, matching: .images) { Label("Choose from your photos", systemImage: "photo").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle())
                    if UIImagePickerController.isSourceTypeAvailable(.camera) { Button { camera = true } label: { Label("Take a photo", systemImage: "camera").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle()) }
                    if recognising { ProgressView("Checking the photo") }
                }
                if editing == nil {
                    Section {
                        TextField("https://shop.example/product", text: $link).keyboardType(.URL).textInputAutocapitalization(.never).autocorrectionDisabled()
                        Button(importing ? "Reading the page" : "Fetch details") { Task { await importLink() } }
                            .disabled(importing || link.trimmingCharacters(in: .whitespaces).isEmpty)
                    } header: { Text("Add from a product link (optional)") } footer: {
                        Text(importNote ?? "OFTLY reads the public product page and fills what it finds. You check every field before saving. Nothing is saved until you tap Save.")
                    }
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
                    if let note = colourNote {
                        Text(note).font(.footnote).foregroundStyle(Theme.rose)
                        ScrollView(.horizontal, showsIndicators: false) {
                            HStack { ForEach(colourChoices, id: \.self) { c in
                                Button(c.capitalized) { g.primaryColor = c; colourNote = nil }.buttonStyle(QuietButtonStyle()).accessibilityLabel("Set colour to \(c)")
                            } }
                        }
                    }
                    TextField("Brand (optional)", text: $g.brand)
                    TextField("Fabric (optional)", text: $g.material)
                    Stepper("Formality: \(g.formality) of 5", value: $g.formality, in: 1...5)
                } footer: {
                    Text(recognitionNote ?? "You choose the category yourself. OFTLY does not guess fabric, fit or style from photos.")
                }
                if let error { Section { Text(error).foregroundStyle(Theme.danger) } }
            }
            .scrollContentBackground(.hidden).background(Theme.paper).tint(Theme.accent)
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
            if let c = up.colour, c.uncertain {
                colourChoices = ([c.name] + (c.alternatives ?? []).map(\.name)).filter { !$0.isEmpty }
                colourNote = "We’re not sure about the colour" + ((c.reason ?? "").isEmpty ? "." : " (\(c.reason!)). Please check it.")
            } else { colourChoices = []; colourNote = nil }
            if let r = up.recognition, r.available {
                suggestion = r.suggestion
                recognitionNote = r.suggestion == nil ? "The recognition model could not tell what this is. Choose the category yourself." : "The category above is only a suggestion. You confirm it."
            } else { recognitionNote = "Automatic recognition is not available on this server. Choose the category yourself." }
        } catch { self.error = error.localizedDescription }
    }

    /// Fills only fields that are still empty, so nothing the person typed is overwritten. The category is only set if the server's value is one of the person's categories.
    private func importLink() async {
        importing = true; defer { importing = false }
        do {
            let r: ImportResult = try await APIClient.shared.post("/api/import-url", body: ImportBody(url: link.trimmingCharacters(in: .whitespaces)))
            guard r.ok else { importNote = (r.error ?? "The import did not work.") + " Nothing was changed. You can still add this item manually."; return }
            var filled: [String] = []
            func take(_ key: String, _ label: String, _ cur: String, _ set: (String) -> Void) {
                if cur.trimmingCharacters(in: .whitespaces).isEmpty, let v = r.fields?[key]?.value, !v.isEmpty { set(v); filled.append(label) }
            }
            take("name", "name", g.name) { g.name = String($0.prefix(120)) }
            take("brand", "brand", g.brand) { g.brand = $0 }
            take("material", "fabric", g.material) { g.material = $0 }
            take("primary_color", "colour", g.primaryColor) { g.primaryColor = $0 }
            if g.category.isEmpty, let c = r.fields?["category"]?.value, cats.contains(where: { $0.id == c }) { g.category = c; filled.append("category") }
            if let img = r.image { g.image = img; filled.append("photo") }
            importNote = (filled.isEmpty ? "Nothing could be read from that page." : "Filled in: " + filled.joined(separator: ", ") + ".") + " Please check each field before saving."
        } catch { importNote = error.localizedDescription }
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
            Text(title).font(.oftlyHeading).foregroundStyle(Theme.ink).multilineTextAlignment(.center)
            Text(text).foregroundStyle(Theme.mute).multilineTextAlignment(.center)
            if let action, let run { Button(action, action: run).buttonStyle(PrimaryButtonStyle()) }
        }.padding(32).frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}

struct ErrorState: View {
    let message: String; let retry: () -> Void
    var body: some View {
        VStack(spacing: 12) {
            Text("That didn't load").font(.oftlyHeading).foregroundStyle(Theme.ink)
            Text(message).foregroundStyle(Theme.mute).multilineTextAlignment(.center)
            Button("Try again", action: retry).buttonStyle(PrimaryButtonStyle())
        }.padding(32).frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}


/// Shown once to a new account with an empty closet. Two clear choices; no walkthrough.
struct WelcomeSheet: View {
    let addClothes: () -> Void; let later: () -> Void
    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("Let's build your wardrobe.").font(.oftlyTitle).foregroundStyle(Theme.ink).accessibilityAddTraits(.isHeader)
            Text("Upload photos of your clothes. OFTLY's AI will identify and organise them into your digital wardrobe. You review everything before it is saved.").font(.body).foregroundStyle(Theme.mute).fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: 4)
            Button(action: addClothes) { Text("Add My Clothes").frame(maxWidth: .infinity) }.buttonStyle(PrimaryButtonStyle())
            Button(action: later) { Text("Do This Later").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle())
        }
        .padding(Theme.space * 1.5).background(Theme.paper)
    }
}


enum AddChoice { case photos, manual }

/// One front door for adding clothes: photos (AI does the work), a product link, or one item by hand.
struct AddClothesHub: View {
    let choose: (AddChoice) -> Void
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                Text("Add clothes").font(.oftlyTitle).foregroundStyle(Theme.ink).accessibilityAddTraits(.isHeader)
                Text("The quickest way is photos. OFTLY finds each garment, cuts it out and sorts it; you check the result.").font(.subheadline).foregroundStyle(Theme.mute)
                    .fixedSize(horizontal: false, vertical: true)
                row("photo.on.rectangle.angled", "Photos of your clothes", "Pick several photos at once, or take one. Outfit photos are split into separate items.", .photos, primary: true)
                row("link", "Paste a product link", "Fills in the name, brand and photo when the shop allows it. You check the details.", .manual)
                row("square.and.pencil", "Add one item by hand", "Enter the details yourself.", .manual)
            }.padding(Theme.space * 1.25)
        }.background(Theme.paper)
    }
    private func row(_ icon: String, _ title: String, _ detail: String, _ c: AddChoice, primary: Bool = false) -> some View {
        Button { choose(c) } label: {
            HStack(alignment: .center, spacing: 14) {
                Image(systemName: icon).font(.title3).foregroundStyle(primary ? Theme.onAccent : Theme.ink)
                    .frame(width: 44, height: 44).background(Circle().fill(primary ? Theme.accent : Theme.sand))
                VStack(alignment: .leading, spacing: 3) {
                    Text(title).font(.headline).foregroundStyle(Theme.ink)
                    Text(detail).font(.footnote).foregroundStyle(Theme.mute).multilineTextAlignment(.leading).fixedSize(horizontal: false, vertical: true)
                }
                Spacer(minLength: 0)
                Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(Theme.mute).accessibilityHidden(true)
            }
            .padding(14).frame(maxWidth: .infinity, minHeight: Theme.minTap)
            .background(RoundedRectangle(cornerRadius: Theme.radius, style: .continuous).fill(Theme.panel))
            .overlay(RoundedRectangle(cornerRadius: Theme.radius, style: .continuous).stroke(primary ? Theme.accent : Theme.line, lineWidth: primary ? 1.5 : 1))
        }.buttonStyle(.plain).accessibilityElement(children: .combine)
    }
}
