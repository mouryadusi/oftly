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
        VStack(alignment: .leading, spacing: 12) {
            Text("\(r.saved) added · \(r.duplicates) already in your closet · \(r.failed) couldn’t be used").font(.oftlyHeading).foregroundStyle(Theme.ink)
            ForEach(r.photos) { p in
                VStack(alignment: .leading, spacing: 8) {
                    Text(p.filename.isEmpty ? "Photo" : p.filename).font(.footnote.weight(.semibold)).foregroundStyle(Theme.mute)
                    if let m = p.message, !m.isEmpty { Text(m).font(.footnote).foregroundStyle(p.items.isEmpty ? Theme.danger : Theme.mute) }
                    ForEach(p.items, id: \.uid) { it in
                        HStack(spacing: 12) {
                            RemoteImage(path: it.imageUrl, label: it.name).frame(width: 56, height: 72).background(Theme.sand).clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
                            VStack(alignment: .leading, spacing: 2) {
                                Text(it.name).foregroundStyle(Theme.ink)
                                Text(label(it)).font(.footnote).foregroundStyle(it.status == "failed" ? Theme.danger : Theme.mute)
                                if let u = it.uncertain, !u.isEmpty { Text("Check: " + u.joined(separator: ", ")).font(.footnote).foregroundStyle(Theme.mute) }
                            }
                        }.accessibilityElement(children: .combine)
                    }
                }.oftlyCard()
            }
            if r.saved > 0 { Text("Review the new items in your closet and correct anything the recognition got wrong.").font(.footnote).foregroundStyle(Theme.mute) }
            Button("Add more photos") { result = nil; images = []; jpegs = []; picks = [] }.buttonStyle(QuietButtonStyle()).frame(maxWidth: .infinity)
        }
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
