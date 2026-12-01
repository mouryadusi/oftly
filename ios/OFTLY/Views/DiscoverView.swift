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

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                MagHero(title: "Ideas worth", emphasis: "wearing", text: "Looks to borrow from. Open one to see how much of it your own wardrobe can already make.")
                HStack(spacing: 8) {
                    TextField("Try “old money aesthetic”", text: $term).submitLabel(.search).onSubmit { Task { await load() } }
                        .padding(.horizontal, 14).frame(minHeight: Theme.minTap)
                        .background(RoundedRectangle(cornerRadius: Theme.buttonRadius, style: .continuous).fill(Theme.panel))
                        .overlay(RoundedRectangle(cornerRadius: Theme.buttonRadius, style: .continuous).stroke(Theme.line, lineWidth: 1))
                    Button("Search") { Task { await load() } }.buttonStyle(QuietButtonStyle())
                }
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 8) {
                        Chip(title: "All", selected: group.isEmpty && searched.isEmpty) { group = ""; term = ""; Task { await load() } }
                        ForEach(groups, id: \.self) { g in Chip(title: g, selected: group == g) { group = g; term = ""; Task { await load() } } }
                    }
                }
                if !searched.isEmpty { Text("\(looks.count) look\(looks.count == 1 ? "" : "s") for “\(searched)”. Search matches the words in looks; it does not read pictures.").font(.footnote).foregroundStyle(Theme.mute) }
                if let error { Text(error).foregroundStyle(Theme.danger) }
                if loading && looks.isEmpty { ProgressView().frame(maxWidth: .infinity, minHeight: 160) }
                else if looks.isEmpty {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("No looks match that yet").font(.oftlySubheading)
                        Text("Try a different word, or ask the stylist to build something from your wardrobe.").foregroundStyle(Theme.mute)
                    }.oftlyCard()
                }
                LazyVGrid(columns: [GridItem(.flexible(), spacing: 12), GridItem(.flexible(), spacing: 12)], spacing: 12) {
                    ForEach(looks) { l in
                        NavigationLink { LookDetailView(look: l) } label: { LookTile(look: l) }.buttonStyle(.plain)
                            .overlay(alignment: .topTrailing) {
                                Button { saving = l } label: {
                                    Image(systemName: (l.savedIn ?? []).isEmpty ? "heart" : "heart.fill").foregroundStyle(Theme.rose).frame(width: 44, height: 44)
                                }.accessibilityLabel((l.savedIn ?? []).isEmpty ? "Save \(l.title)" : "Saved. Change collections for \(l.title)")
                            }
                    }
                }
            }.padding(Theme.space)
        }
        .background(Theme.paper)
        .navigationTitle("Discover").navigationBarTitleDisplayMode(.inline)
        .sheet(item: $saving) { l in SaveToCollectionSheet(look: l) { Task { await load() } } }
        .refreshable { await load() }
        .task { await load() }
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
            HStack(spacing: 0) {
                ForEach(Array(look.palette.enumerated()), id: \.offset) { _, c in Rectangle().fill(ColourName.color(c)) }
            }.frame(height: 110).clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous).stroke(Theme.line, lineWidth: 1))
                .accessibilityHidden(true)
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
                LookTile(look: look)
                Text(look.title).font(.oftlyTitle).foregroundStyle(Theme.ink).accessibilityAddTraits(.isHeader)
                Text(look.about).font(.oftlyTagline).foregroundStyle(Theme.mute)
                if let error { Text(error).foregroundStyle(Theme.danger) }
                if let m = match {
                    Text(m.summary).font(.body.weight(.semibold)).foregroundStyle(m.complete ? Theme.ok : Theme.ink)
                    VStack(spacing: 10) {
                        ForEach(m.pieces) { p in
                            HStack(spacing: 12) {
                                if let id = p.itemId, let it = m.items.first(where: { $0.id == id }) {
                                    RemoteImage(path: it.imageUrl, label: it.name).frame(width: 56, height: 72).background(Theme.sand).clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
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
                    }.oftlyCard()
                    ForEach(m.notes ?? [], id: \.self) { Text($0).font(.footnote).foregroundStyle(Theme.mute) }
                    if m.complete {
                        Button { Task { await saveOutfit(m) } } label: { Text(savedOutfit ? "Saved to your outfits" : "Save this as an outfit").frame(maxWidth: .infinity) }
                            .buttonStyle(PrimaryButtonStyle()).disabled(savedOutfit)
                    }
                } else if error == nil { ProgressView() }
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
            List {
                Section("Collections") {
                    ForEach(cols) { c in
                        Button { Task { await toggle(c) } } label: {
                            HStack { Text(c.name).foregroundStyle(Theme.ink); Spacer(); if inCols.contains(c.id) { Image(systemName: "checkmark").foregroundStyle(Theme.accent) } }
                        }.accessibilityAddTraits(inCols.contains(c.id) ? [.isSelected] : [])
                    }
                }
                Section("New collection") {
                    TextField("Name", text: $newName)
                    Button("Create and save") { Task { await create() } }.disabled(newName.trimmingCharacters(in: .whitespaces).isEmpty)
                }
                if let error { Section { Text(error).foregroundStyle(Theme.danger) } }
            }
            .scrollContentBackground(.hidden).background(Theme.paper).tint(Theme.accent)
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
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                Text("Collections").font(.oftlyTitle).foregroundStyle(Theme.ink).accessibilityAddTraits(.isHeader)
                Text("Looks you saved from Discover.").foregroundStyle(Theme.mute)
                if let error { Text(error).foregroundStyle(Theme.danger) }
                if loaded && cols.isEmpty { Text("Nothing here yet. Save a look from Discover and it appears in a collection.").foregroundStyle(Theme.mute) }
                MenuGroup {
                    ForEach(Array(cols.enumerated()), id: \.element.id) { i, c in
                        NavigationLink { CollectionDetailView(id: c.id) } label: { MenuRow(title: c.name, detail: "\(c.looks ?? 0) look\((c.looks ?? 0) == 1 ? "" : "s")") }.buttonStyle(.plain)
                        if i < cols.count - 1 { Divider().overlay(Theme.line) }
                    }
                }
            }.padding(Theme.space)
        }
        .background(Theme.paper).navigationTitle("Collections").navigationBarTitleDisplayMode(.inline)
        .refreshable { await load() }.task { await load() }
    }
    private func load() async {
        do { cols = try await APIClient.shared.get("/api/collections"); error = nil } catch { self.error = error.localizedDescription }
        loaded = true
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
                if let error { Text(error).foregroundStyle(Theme.danger) }
                if let c = col {
                    Text(c.name).font(.oftlyTitle).foregroundStyle(Theme.ink).accessibilityAddTraits(.isHeader)
                    if c.looks.isEmpty { Text("Empty for now. Save a look from Discover and it will appear here.").foregroundStyle(Theme.mute) }
                    ForEach(c.looks) { l in
                        VStack(alignment: .leading, spacing: 6) {
                            NavigationLink { LookDetailView(look: l) } label: { LookTile(look: l) }.buttonStyle(.plain)
                            HStack {
                                Button(c.cover == l.id ? "Cover ✓" : "Make cover") { Task { await cover(l) } }.buttonStyle(GhostButtonStyle())
                                Menu("Move") { ForEach(others.filter { $0.id != id }) { o in Button(o.name) { Task { await move(l, o) } } } }.font(.subheadline.weight(.medium)).foregroundStyle(Theme.accent)
                                Button("Remove") { Task { await remove(l) } }.buttonStyle(GhostButtonStyle()).foregroundStyle(Theme.danger)
                            }
                        }.oftlyCard()
                    }
                } else if error == nil { ProgressView() }
            }.padding(Theme.space)
        }
        .background(Theme.paper).navigationTitle(col?.name ?? "LookCollection").navigationBarTitleDisplayMode(.inline)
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
