import SwiftUI

/// Discover: written looks to borrow from. Search matches the words in a look (occasion, colours, pieces); it does not read pictures.
struct DiscoverView: View {
    @State private var groups: [String] = []
    @State private var looks: [InspoLook] = []
    @State private var group = ""
    @State private var term = ""
    @State private var searched = ""
    @State private var loading = true
    @State private var error: String?
    @State private var saving: InspoLook?

    private var columns: ([InspoLook], [InspoLook]) {
        var l: [InspoLook] = [], r: [InspoLook] = []
        for (i, x) in looks.enumerated() { if i % 2 == 0 { l.append(x) } else { r.append(x) } }
        return (l, r)
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                PageHeader(eyebrow: "Discover", title: "Ideas worth", emphasis: "wearing", subtitle: "Looks to borrow from. Open one to see how much of it your own wardrobe can already make.")
                SearchField(text: $term, prompt: "Try “old money aesthetic”") { Task { await load() } }
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 8) {
                        Chip(title: "All", selected: group.isEmpty && searched.isEmpty) { group = ""; term = ""; Task { await load() } }
                        ForEach(groups, id: \.self) { g in Chip(title: g, selected: group == g) { group = g; term = ""; Task { await load() } } }
                    }.padding(.vertical, 2)
                }
                if !searched.isEmpty { Text("\(looks.count) look\(looks.count == 1 ? "" : "s") for “\(searched)”. Search matches the words in looks; it does not read pictures.").font(.footnote).foregroundStyle(Theme.mute) }
                if let error { PremiumError(message: error) { Task { await load() } } }
                if loading && looks.isEmpty {
                    HStack(alignment: .top, spacing: 12) { VStack(spacing: 12) { Skeleton(height: 200); Skeleton(height: 150) }; VStack(spacing: 12) { Skeleton(height: 150); Skeleton(height: 200) } }
                } else if looks.isEmpty && error == nil {
                    PremiumEmpty(icon: "magnifyingglass", title: "No looks match that yet", message: "Try a different word, or ask the stylist to build something from your wardrobe.")
                }
                HStack(alignment: .top, spacing: 12) {
                    LazyVStack(spacing: 18) { ForEach(Array(columns.0.enumerated()), id: \.element.id) { i, l in card(l, tall: i % 2 == 0) } }
                    LazyVStack(spacing: 18) { ForEach(Array(columns.1.enumerated()), id: \.element.id) { i, l in card(l, tall: i % 2 == 1) } }
                }
            }.padding(.horizontal, Atelier.gutter).padding(.vertical, Theme.space)
        }
        .background(Theme.paper)
        .navigationTitle("Discover").navigationBarTitleDisplayMode(.inline)
        .toolbar { ToolbarItem(placement: .topBarTrailing) { NavigationLink { CollectionsView() } label: { Image(systemName: "rectangle.stack") }.accessibilityLabel("Collections") } }
        .sheet(item: $saving) { l in SaveToCollectionSheet(look: l) { Task { await load() } } }
        .refreshable { await load() }
        .task { await load() }
    }

    /// Image-first card: the look's palette as a cover, a save heart on it, title and group beneath.
    private func card(_ l: InspoLook, tall: Bool) -> some View {
        NavigationLink { LookDetailView(look: l) } label: {
            VStack(alignment: .leading, spacing: 8) {
                PaletteCover(colours: l.palette, title: nil, height: tall ? 230 : 160)
                    .overlay(alignment: .topTrailing) {
                        Button { saving = l; Haptics.tap() } label: {
                            Image(systemName: (l.savedIn ?? []).isEmpty ? "heart" : "heart.fill").font(.system(size: 15, weight: .semibold)).foregroundStyle((l.savedIn ?? []).isEmpty ? Theme.ink : Theme.rose)
                                .frame(width: 36, height: 36).background(Circle().fill(Theme.paper.opacity(0.92)))
                                .frame(width: 44, height: 44)
                        }.accessibilityLabel((l.savedIn ?? []).isEmpty ? "Save \(l.title)" : "Saved. Change collections for \(l.title)")
                    }
                Text(l.title).font(.subheadline.weight(.semibold)).foregroundStyle(Theme.ink).multilineTextAlignment(.leading).lineLimit(2)
                Text(l.group).font(.caption).foregroundStyle(Theme.mute)
            }
        }.buttonStyle(.plain)
    }

    private func load() async {
        loading = true; defer { loading = false }
        let q = term.trimmingCharacters(in: .whitespaces)
        do {
            if q.isEmpty {
                let r: InspoList = try await APIClient.shared.get("/api/inspiration", query: group.isEmpty ? [:] : ["group": group])
                looks = r.looks; searched = ""
                if groups.isEmpty { groups = r.groups ?? [] }
            } else {
                let r: InspoList = try await APIClient.shared.get("/api/inspiration/search", query: ["q": q])
                looks = r.looks; searched = q; group = ""
            }
            error = nil
            if groups.isEmpty, let all: InspoList = try? await APIClient.shared.get("/api/inspiration") { groups = all.groups ?? [] }
        } catch { self.error = error.localizedDescription }
    }
}

/// A look drawn from its own palette (the written looks have no photographs).
struct LookTile: View {
    let look: InspoLook
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            PaletteCover(colours: look.palette, title: nil, height: 110)
            Text(look.title).font(.subheadline.weight(.semibold)).foregroundStyle(Theme.ink).multilineTextAlignment(.leading).lineLimit(2)
            Text(look.group).font(.caption).foregroundStyle(Theme.mute)
        }.frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct LookDetailView: View {
    let look: InspoLook
    @State private var match: LookMatch?
    @State private var error: String?
    @State private var notice: String?
    @State private var saving = false
    @State private var savedOutfit = false

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                PaletteCover(colours: look.palette, title: nil, height: 220)
                PageHeader(eyebrow: look.group, title: look.title, subtitle: look.about)
                if let error { Text(error).foregroundStyle(Theme.danger) }
                if let m = match {
                    Text(m.summary).font(.body.weight(.semibold)).foregroundStyle(m.complete ? Theme.ok : Theme.ink)
                    VStack(spacing: 10) {
                        ForEach(m.pieces) { p in
                            HStack(spacing: 12) {
                                if let id = p.itemId, let it = m.items.first(where: { $0.id == id }) {
                                    RemoteImage(path: it.imageUrl, label: it.name).frame(width: 56, height: 72).photoFrame(radius: 10)
                                    VStack(alignment: .leading, spacing: 2) {
                                        Text(it.name).font(.body.weight(.semibold)).foregroundStyle(Theme.ink)
                                        Text("\(p.match == "exact" ? "Exact match" : p.match == "close" ? "Close match" : "Stand-in") for \(p.want)").font(.footnote).foregroundStyle(Theme.mute)
                                    }
                                } else {
                                    Image(systemName: "questionmark").frame(width: 56, height: 72).background(Theme.sand).clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous)).foregroundStyle(Theme.mute)
                                    VStack(alignment: .leading, spacing: 2) {
                                        Text(p.want.prefix(1).uppercased() + p.want.dropFirst()).font(.body.weight(.semibold)).foregroundStyle(Theme.ink)
                                        Text(p.required ? "You do not own this yet." : "Optional. Not in your wardrobe.").font(.footnote).foregroundStyle(Theme.mute)
                                    }
                                }
                                Spacer(minLength: 0)
                            }
                        }
                    }.softCard()
                    ForEach(m.notes ?? [], id: \.self) { Text($0).font(.footnote).foregroundStyle(Theme.mute) }
                    if m.complete {
                        Button { Task { await saveOutfit(m) } } label: { Text(savedOutfit ? "Saved to your outfits" : "Save this as an outfit").frame(maxWidth: .infinity) }
                            .buttonStyle(PrimaryButtonStyle()).disabled(savedOutfit)
                    }
                } else if error == nil { Skeleton(height: 200) }
                if let notice { Text(notice).font(.footnote).foregroundStyle(Theme.mute) }
                HStack(spacing: 10) {
                    Button { saving = true } label: { Text("Save to a collection").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle())
                    ShareLink(item: Legal.pageURL("look/\(look.id)"), subject: Text(look.title)) { Text("Share").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle())
                }
            }.padding(Theme.space)
        }
        .background(Theme.paper)
        .navigationTitle(look.title).navigationBarTitleDisplayMode(.inline)
        .sheet(isPresented: $saving) { SaveToCollectionSheet(look: look) { } }
        .task { await load() }
    }

    private func load() async {
        do { match = try await APIClient.shared.get("/api/inspiration/\(look.id)/match"); error = nil } catch { self.error = error.localizedDescription }
    }
    private func saveOutfit(_ m: LookMatch) async {
        do {
            let _: SavedOutfit = try await APIClient.shared.post("/api/outfits", body: OutfitSave(name: look.title, itemIds: m.itemIds, reason: look.about), idempotent: true)
            savedOutfit = true; notice = "Saved to your outfits."; Haptics.success()
        } catch { notice = error.localizedDescription }
    }
}

/// Save a look to one or more collections; creates a first collection if there is none.
struct SaveToCollectionSheet: View {
    let look: InspoLook
    var onDone: () -> Void
    @Environment(\.dismiss) private var dismiss
    @State private var cols: [LookCollection] = []
    @State private var inCols: Set<Int> = []
    @State private var newName = ""
    @State private var error: String?

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    PageHeader(eyebrow: "Save look", title: look.title, subtitle: "Choose where to keep it.")
                    if let error { PremiumError(message: error) }
                    RowGroup(title: "Collections") {
                        ForEach(Array(cols.enumerated()), id: \.element.id) { i, c in
                            Button { Task { await toggle(c) } } label: {
                                HStack { Text(c.name).font(.body.weight(.medium)).foregroundStyle(Theme.ink); Spacer(); Image(systemName: inCols.contains(c.id) ? "checkmark.circle.fill" : "circle").foregroundStyle(inCols.contains(c.id) ? Theme.accent : Theme.mute) }
                                    .padding(.horizontal, 16).frame(minHeight: 52).contentShape(Rectangle())
                            }.buttonStyle(.plain).accessibilityAddTraits(inCols.contains(c.id) ? [.isSelected] : [])
                            if i < cols.count - 1 { Divider().overlay(Theme.line).padding(.leading, 16) }
                        }
                    }
                    VStack(alignment: .leading, spacing: 10) {
                        LabeledField(title: "New collection", text: $newName, prompt: "Name")
                        Button("Create and save") { Task { await create() } }.buttonStyle(QuietButtonStyle()).disabled(newName.trimmingCharacters(in: .whitespaces).isEmpty)
                    }.softCard()
                }.padding(.horizontal, Atelier.gutter).padding(.vertical, Theme.space)
            }
            .background(Theme.paper).tint(Theme.accent)
            .navigationTitle("Save look").navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Done") { onDone(); dismiss() } } }
            .task { await load() }
        }.presentationDetents([.medium, .large])
    }

    private func load() async {
        do {
            cols = try await APIClient.shared.get("/api/collections")
            inCols = Set(look.savedIn ?? [])
            // The look's saved_in can be stale; ask each collection.
            var s = Set<Int>()
            for c in cols { let d: CollectionDetail = try await APIClient.shared.get("/api/collections/\(c.id)"); if d.looks.contains(where: { $0.id == look.id }) { s.insert(c.id) } }
            inCols = s
            if cols.isEmpty { try await createNamed("Favourites") }
        } catch { self.error = error.localizedDescription }
    }
    private func toggle(_ c: LookCollection) async {
        do {
            if inCols.contains(c.id) { try await APIClient.shared.send("DELETE", "/api/collections/\(c.id)/looks/\(look.id)"); inCols.remove(c.id) }
            else { try await APIClient.shared.send("PUT", "/api/collections/\(c.id)/looks/\(look.id)"); inCols.insert(c.id); Haptics.success() }
            error = nil
        } catch { self.error = error.localizedDescription }
    }
    private func createNamed(_ n: String) async throws {
        let c: LookCollection = try await APIClient.shared.post("/api/collections", body: CollectionName(name: n))
        cols.append(c)
    }
    private func create() async {
        do { try await createNamed(newName.trimmingCharacters(in: .whitespaces)); if let c = cols.last { await toggle(c) }; newName = "" } catch { self.error = error.localizedDescription }
    }
}

struct CollectionsView: View {
    @State private var cols: [LookCollection] = []
    @State private var error: String?
    @State private var loaded = false
    @State private var creating = false
    @State private var newName = ""
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                PageHeader(eyebrow: "Collections", title: "Your", emphasis: "collections", subtitle: "Looks you saved from Discover, organised your way.")
                if let error { PremiumError(message: error) { Task { await load() } } }
                if !loaded { HStack(spacing: 12) { Skeleton(height: 170); Skeleton(height: 170) } }
                else if cols.isEmpty && error == nil {
                    PremiumEmpty(icon: "rectangle.stack", title: "No collections yet", message: "Save a look from Discover, or start an empty collection now.", action: "New collection") { newName = ""; creating = true }
                }
                LazyVGrid(columns: [GridItem(.flexible(), spacing: 14), GridItem(.flexible(), spacing: 14)], spacing: 18) {
                    ForEach(cols) { c in
                        NavigationLink { CollectionDetailView(id: c.id) } label: { CollectionCard(col: c) }.buttonStyle(.plain)
                    }
                }
            }.padding(.horizontal, Atelier.gutter).padding(.vertical, Theme.space)
        }
        .background(Theme.paper).navigationTitle("Collections").navigationBarTitleDisplayMode(.inline)
        .toolbar { ToolbarItem(placement: .topBarTrailing) { Button { newName = ""; creating = true } label: { Image(systemName: "plus") }.accessibilityLabel("New collection") } }
        .alert("New collection", isPresented: $creating) {
            TextField("Name", text: $newName)
            Button("Create") { Task { await create() } }
            Button("Cancel", role: .cancel) {}
        }
        .refreshable { await load() }.task { await load() }
    }
    private func load() async {
        do { cols = try await APIClient.shared.get("/api/collections"); error = nil } catch { self.error = error.localizedDescription }
        loaded = true
    }
    private func create() async {
        let n = newName.trimmingCharacters(in: .whitespaces); guard !n.isEmpty else { return }
        do { let _: LookCollection = try await APIClient.shared.post("/api/collections", body: CollectionName(name: n)); Haptics.success(); await load() } catch { self.error = error.localizedDescription }
    }
}

/// A collection as a 2 x 2 mosaic of its own looks' palettes (read from the collection itself), with its name and count.
struct CollectionCard: View {
    let col: LookCollection
    @State private var looks: [InspoLook] = []
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            ZStack {
                if looks.isEmpty {
                    Image(systemName: "rectangle.stack").font(.system(size: 28, weight: .light)).foregroundStyle(Theme.mute)
                } else {
                    let tiles = Array(looks.prefix(4))
                    VStack(spacing: 2) {
                        HStack(spacing: 2) { mosaic(tiles, 0); mosaic(tiles, 1) }
                        HStack(spacing: 2) { mosaic(tiles, 2); mosaic(tiles, 3) }
                    }
                }
            }
            .frame(height: 170).frame(maxWidth: .infinity).photoFrame()
            Text(col.name).font(.subheadline.weight(.semibold)).foregroundStyle(Theme.ink).lineLimit(1)
            Text("\(col.looks ?? 0) look\((col.looks ?? 0) == 1 ? "" : "s")").font(.caption).foregroundStyle(Theme.mute)
        }
        .accessibilityElement(children: .combine)
        .task { if let d: CollectionDetail = try? await APIClient.shared.get("/api/collections/\(col.id)") { looks = d.looks } }
    }
    @ViewBuilder private func mosaic(_ t: [InspoLook], _ i: Int) -> some View {
        if i < t.count { HStack(spacing: 0) { ForEach(Array(t[i].palette.enumerated()), id: \.offset) { _, c in Rectangle().fill(ColourName.color(c)) } } }
        else { Rectangle().fill(Theme.sand) }
    }
}

struct CollectionDetailView: View {
    let id: Int
    @Environment(\.dismiss) private var dismiss
    @State private var col: CollectionDetail?
    @State private var others: [LookCollection] = []
    @State private var error: String?
    @State private var renaming = false
    @State private var newName = ""
    @State private var confirmDelete = false

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                if let error { PremiumError(message: error) { Task { await load() } } }
                if let c = col {
                    PageHeader(eyebrow: "Collection", title: c.name, subtitle: "\(c.looks.count) look\(c.looks.count == 1 ? "" : "s")")
                    if c.looks.isEmpty { PremiumEmpty(icon: "rectangle.stack", title: "Empty for now", message: "Save a look from Discover and it will appear here.") }
                    ForEach(c.looks) { l in
                        VStack(alignment: .leading, spacing: 6) {
                            NavigationLink { LookDetailView(look: l) } label: { LookTile(look: l) }.buttonStyle(.plain)
                            HStack {
                                Button(c.cover == l.id ? "Cover ✓" : "Make cover") { Task { await cover(l) } }.buttonStyle(GhostButtonStyle())
                                Menu("Move") { ForEach(others.filter { $0.id != id }) { o in Button(o.name) { Task { await move(l, o) } } } }.font(.subheadline.weight(.medium)).foregroundStyle(Theme.accent)
                                Button("Remove") { Task { await remove(l) } }.buttonStyle(GhostButtonStyle()).foregroundStyle(Theme.danger)
                            }
                        }.softCard()
                    }
                } else if error == nil { Skeleton(height: 200) }
            }.padding(Theme.space)
        }
        .background(Theme.paper).navigationTitle(col?.name ?? "Collection").navigationBarTitleDisplayMode(.inline)
        .toolbar { ToolbarItem(placement: .topBarTrailing) { Menu { Button("Rename") { newName = col?.name ?? ""; renaming = true }; Button("Delete", role: .destructive) { confirmDelete = true } } label: { Image(systemName: "ellipsis.circle") } } }
        .alert("Rename collection", isPresented: $renaming) {
            TextField("Name", text: $newName); Button("Save") { Task { await rename() } }; Button("Cancel", role: .cancel) {}
        }
        .confirmationDialog("Delete this collection? The looks themselves are not affected.", isPresented: $confirmDelete, titleVisibility: .visible) {
            Button("Delete", role: .destructive) { Task { do { try await APIClient.shared.send("DELETE", "/api/collections/\(id)"); dismiss() } catch { self.error = error.localizedDescription } } }
        }
        .task { await load() }
    }
    private func load() async {
        do { col = try await APIClient.shared.get("/api/collections/\(id)"); others = (try? await APIClient.shared.get("/api/collections")) ?? []; error = nil } catch { self.error = error.localizedDescription }
    }
    private func rename() async {
        do { let _: EmptyResponse = try await APIClient.shared.patch("/api/collections/\(id)", body: CollectionName(name: newName)); await load() } catch { self.error = error.localizedDescription }
    }
    private func cover(_ l: InspoLook) async {
        do { let _: EmptyResponse = try await APIClient.shared.patch("/api/collections/\(id)", body: CollectionCover(cover: l.id)); await load() } catch { self.error = error.localizedDescription }
    }
    private func move(_ l: InspoLook, _ to: LookCollection) async {
        do { try await APIClient.shared.send("POST", "/api/collections/\(id)/looks/\(l.id)/move", body: MoveBody(to: to.id)); await load() } catch { self.error = error.localizedDescription }
    }
    private func remove(_ l: InspoLook) async {
        do { try await APIClient.shared.send("DELETE", "/api/collections/\(id)/looks/\(l.id)"); await load() } catch { self.error = error.localizedDescription }
    }
}
