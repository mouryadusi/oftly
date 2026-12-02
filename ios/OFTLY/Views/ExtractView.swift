import SwiftUI
import PhotosUI

/// Pull individual garments out of outfit photos. The server cuts each item out, removes the background and saves it to the closet.
/// Requires an operator-configured recognition model; without one this screen says so and does nothing.
struct ExtractView: View {
    @State private var status: ExtractStatus?
    @State private var picks: [PhotosPickerItem] = []
    @State private var images: [UIImage] = []
    @State private var jpegs: [Data] = []
    @State private var busy = false
    @State private var error: String?
    @State private var result: ExtractResult?
    @State private var removed = Set<Int>()
    @State private var editing: Garment?
    @State private var adding = false
    @State private var confirmUndo = false
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                MagHero(title: "Add from", emphasis: "photos", text: "Pick up to six outfit photos. OFTLY cuts out each garment and adds it to your closet.")
                if let s = status, !s.available {
                    VStack(alignment: .leading, spacing: 8) {
                        Text(s.reason ?? "Garment cut-outs are not available on this server.").foregroundStyle(Theme.danger)
                        Text("Nothing is added until a recognition model is set up on the server. You can still add items by hand or from a product link.").font(.footnote).foregroundStyle(Theme.mute)
                    }.oftlyCard()
                }
                if let error { Text(error).foregroundStyle(Theme.danger).accessibilityLabel("Error: \(error)") }
                if let r = result { results(r) } else { picker }
            }.padding(Theme.space)
        }
        .background(Theme.paper)
        .navigationTitle("Add from photos").navigationBarTitleDisplayMode(.inline)
        .task { status = try? await APIClient.shared.get("/api/extract/status") }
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
            Button { Task { await run() } } label: { Group { if busy { ProgressView().tint(Theme.onAccent) } else { Text("Cut out and add to closet") } }.frame(maxWidth: .infinity) }
                .buttonStyle(PrimaryButtonStyle()).disabled(jpegs.isEmpty || busy || !(status?.available ?? false))
            if busy { Text("Finding garments, removing backgrounds, checking for duplicates…").font(.footnote).foregroundStyle(Theme.mute) }
        }.oftlyCard()
    }

    @ViewBuilder private func results(_ r: ExtractResult) -> some View {
        let savedIds = r.photos.flatMap(\.items).filter { $0.status == "saved" }.compactMap(\.id).filter { !removed.contains($0) }
        VStack(alignment: .leading, spacing: 12) {
            Text(savedIds.isEmpty ? "No new items were added" : "We found these items in your outfit!").font(.oftlyHeading).foregroundStyle(Theme.ink)
            Text("\(savedIds.count) added · \(r.duplicates) already in your closet · \(r.failed) couldn’t be used").font(.footnote).foregroundStyle(Theme.mute)
            ForEach(r.photos) { p in
                VStack(alignment: .leading, spacing: 8) {
                    if r.photos.count > 1 { Text(p.filename.isEmpty ? "Photo" : p.filename).font(.footnote.weight(.semibold)).foregroundStyle(Theme.mute) }
                    if let m = p.message, !m.isEmpty { Text(m).font(.footnote).foregroundStyle(p.items.isEmpty ? Theme.danger : Theme.mute) }
                    ForEach(p.items.filter { it in it.id.map { !removed.contains($0) } ?? true }, id: \.uid) { it in
                        HStack(spacing: 12) {
                            RemoteImage(path: it.imageUrl, label: it.name).frame(width: 56, height: 72).background(Theme.sand).clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
                            VStack(alignment: .leading, spacing: 2) {
                                Text(it.name).foregroundStyle(Theme.ink)
                                Text(label(it)).font(.footnote).foregroundStyle(it.status == "failed" ? Theme.danger : Theme.mute)
                                if let u = it.uncertain, !u.isEmpty { Text("Please check: " + u.joined(separator: ", ")).font(.footnote).foregroundStyle(Theme.rose) }
                            }
                            Spacer(minLength: 4)
                            if it.status == "saved", let id = it.id {
                                Menu {
                                    Button { Task { await edit(id) } } label: { Label("Correct category or colour", systemImage: "pencil") }
                                    Button(role: .destructive) { Task { await remove(id) } } label: { Label("Not right, remove", systemImage: "trash") }
                                } label: { Image(systemName: "ellipsis.circle").frame(minWidth: Theme.minTap, minHeight: Theme.minTap) }
                                    .accessibilityLabel("Actions for \(it.name)")
                            }
                        }.accessibilityElement(children: .contain)
                    }
                }.oftlyCard()
            }
            if !savedIds.isEmpty {
                Text("Are these items correct?").font(.headline).foregroundStyle(Theme.ink).padding(.top, 4)
                Text("The items are already in your closet. Correct or remove anything the recognition got wrong. Nothing here is certain, and colours in particular can be off in poor light.").font(.footnote).foregroundStyle(Theme.mute)
                Button { dismiss() } label: { Text("Yes, all correct").frame(maxWidth: .infinity) }.buttonStyle(PrimaryButtonStyle())
            }
            Button { adding = true } label: { Label("Add a missing item", systemImage: "plus").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle())
            HStack {
                Button("Add more photos") { result = nil; images = []; jpegs = []; picks = []; removed = [] }.buttonStyle(GhostButtonStyle())
                Spacer()
                if !savedIds.isEmpty { Button("Undo all", role: .destructive) { confirmUndo = true }.buttonStyle(GhostButtonStyle()) }
            }
            if let error { Text(error).font(.footnote).foregroundStyle(Theme.danger) }
        }
        .sheet(item: $editing) { g in GarmentEditor(editing: g) { _ in } }
        .sheet(isPresented: $adding) { GarmentEditor { _ in } }
        .confirmationDialog("Remove all \(savedIds.count) items added from these photos?", isPresented: $confirmUndo, titleVisibility: .visible) {
            Button("Remove them", role: .destructive) { Task { for id in savedIds { await remove(id) } } }
        }
    }

    private func edit(_ id: Int) async {
        do { editing = try await APIClient.shared.get("/api/items/\(id)") } catch { self.error = error.localizedDescription }
    }
    private func remove(_ id: Int) async {
        do { try await APIClient.shared.send("DELETE", "/api/items/\(id)"); removed.insert(id); Haptics.warning() } catch { self.error = error.localizedDescription }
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
        do { result = try await APIClient.shared.uploadMany("/api/extract", jpegs: jpegs); Haptics.success() }
        catch { self.error = error.localizedDescription }
    }
}
