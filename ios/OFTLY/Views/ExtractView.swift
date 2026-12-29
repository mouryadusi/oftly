import SwiftUI
import PhotosUI

/// Batch "Add garments from photos". Pick or take several outfit photos, they are analysed together as ONE background job on the server, the garments are shown
/// grouped by photo and outfit, and nothing enters the closet until the person confirms. "ADD ALL TO CLOSET" saves every confirmed garment in one request.
/// Requires an operator-configured recognition model; without one this screen says so and does nothing.
struct PickedPhoto: Identifiable { let id = UUID(); let image: UIImage; let jpeg: Data }

@MainActor
final class BatchModel: ObservableObject {
    enum Stage { case select, processing, review, done }
    static let maxPhotos = 20
    static let maxTotalBytes = 58_000_000          // the server refuses more than 60 MB per job

    @Published var stage = Stage.select
    @Published var photos: [PickedPhoto] = []
    @Published var job: BatchJob?
    @Published var drafts: [ExtractDraft] = []
    @Published var groupName: [String: String] = [:]          // draft token -> "Photo 2 · Outfit 1"
    @Published var autoOutfits: [AutoOutfit] = []              // outfits OFTLY created from the photos by itself
    @Published var outcome: [String: ConfirmOutcome] = [:]    // draft token -> how it was saved
    @Published var busy = false
    @Published var error: String?
    @Published var skipped = 0
    private var polling: Task<Void, Never>?

    var included: [ExtractDraft] { drafts.filter { $0.included && !$0.needsCheck && !isSettled($0.token) } }
    /// Drafts whose category is uncertain: they wait for the person (never added silently).
    var needCheck: [ExtractDraft] { drafts.filter { $0.needsCheck && !isSettled($0.token) } }
    func confirmCategory(token: String, as category: String? = nil) {
        guard let i = drafts.firstIndex(where: { $0.token == token }) else { return }
        if let c = category { drafts[i].category = c }
        drafts[i].needsCheck = false
    }
    func isSettled(_ token: String) -> Bool { ["saved", "already_saved"].contains(outcome[token]?.status ?? "") }
    var failedTokens: [String] { drafts.filter { outcome[$0.token]?.status == "failed" }.map(\.token) }
    var savedItems: [Garment] { outcome.values.filter { $0.status == "saved" || $0.status == "already_saved" }.compactMap(\.item) }

    // MARK: choosing photos

    /// Shrinks to at most 2048 px and 8 MB, drops what cannot be read, and enforces the per-job limits before anything is uploaded.
    func prepare(_ img: UIImage) -> PickedPhoto? {
        let s = min(1, 2048 / max(img.size.width, img.size.height))
        let size = CGSize(width: img.size.width * s, height: img.size.height * s)
        let r = UIGraphicsImageRenderer(size: size).image { _ in img.draw(in: CGRect(origin: .zero, size: size)) }
        guard let j = r.jpegData(compressionQuality: 0.85), j.count <= 8_000_000 else { return nil }
        return PickedPhoto(image: r, jpeg: j)
    }
    func add(_ img: UIImage) {
        guard photos.count < Self.maxPhotos else { error = "You can analyse up to \(Self.maxPhotos) photos at a time."; return }
        guard let p = prepare(img) else { skipped += 1; return }
        guard photos.reduce(0, { $0 + $1.jpeg.count }) + p.jpeg.count <= Self.maxTotalBytes else { error = "That is too much to upload at once. Remove a few photos or analyse in two rounds."; return }
        photos.append(p); error = nil
    }
    func add(picked items: [PhotosPickerItem]) async {
        skipped = 0
        for it in items {
            guard photos.count < Self.maxPhotos else { break }
            if let d = try? await it.loadTransferable(type: Data.self), let img = UIImage(data: d) { add(img) } else { skipped += 1 }
        }
        if skipped > 0 { error = "\(skipped) photo\(skipped == 1 ? " was" : "s were") skipped because they could not be read or were over 8 MB." }
    }
    func remove(_ p: PickedPhoto) { photos.removeAll { $0.id == p.id } }

    /// Turns a selected photo a quarter turn clockwise before upload (the server also corrects EXIF orientation).
    func rotate(_ p: PickedPhoto) {
        guard let i = photos.firstIndex(where: { $0.id == p.id }) else { return }
        let src = p.image, size = CGSize(width: src.size.height, height: src.size.width)
        let r = UIGraphicsImageRenderer(size: size, format: { let f = UIGraphicsImageRendererFormat(); f.scale = src.scale; return f }())
        let turned = r.image { ctx in
            ctx.cgContext.translateBy(x: size.width / 2, y: size.height / 2); ctx.cgContext.rotate(by: .pi / 2)
            src.draw(in: CGRect(x: -src.size.width / 2, y: -src.size.height / 2, width: src.size.width, height: src.size.height))
        }
        guard let data = turned.jpegData(compressionQuality: 0.85) else { return }
        photos[i] = PickedPhoto(image: turned, jpeg: data)
    }

    /// Everything this run put into the closet, automatically or by the person (to offer Undo).
    @Published var undoneCount: Int?
    var addedIDs: [Int] { Array(Set(savedItems.map(\.id) + (job?.autoAdded ?? []))).sorted() }
    func undoAdditions() async {
        guard !busy else { return }
        busy = true; defer { busy = false }
        var gone = 0
        for id in addedIDs { do { try await APIClient.shared.send("DELETE", "/api/items/\(id)"); gone += 1 } catch { } }
        undoneCount = gone
    }

    // MARK: the job

    /// Uploads every photo in ONE request. The server answers at once with a job id and keeps working in the background.
    func start() async {
        guard !busy, !photos.isEmpty else { return }
        busy = true; error = nil; defer { busy = false }
        do {
            let j: BatchJob = try await APIClient.shared.uploadMany("/api/extract/jobs", jpegs: photos.map(\.jpeg))
            job = j; stage = .processing; Haptics.success()
            watch(j.jobId)
        } catch { self.error = error.localizedDescription }
    }

    /// Polls until the job is finished. A brief connection problem does not abandon the job: it keeps trying, then offers "Check again".
    func watch(_ id: String) {
        polling?.cancel()
        polling = Task { [weak self] in
            var misses = 0
            while !Task.isCancelled {
                guard let self else { return }
                do {
                    let j: BatchJob = try await APIClient.shared.get("/api/extract/jobs/\(id)")
                    misses = 0
                    self.job = j
                    if j.finished { self.loadDrafts(j); self.stage = .review; return }
                } catch {
                    if SectionFailure.isCancellation(error) { return }
                    if case APIError.server(let status, _)? = error as? APIError, status == 404 { self.error = "This batch has expired. Please choose your photos again."; self.reset(); return }
                    misses += 1
                    if misses >= 6 { self.error = "Lost contact with the server while analysing. Your photos may still be processing. " + error.localizedDescription; return }
                }
                try? await Task.sleep(nanoseconds: UInt64(1_200_000_000 + min(misses, 4) * 800_000_000))
            }
        }
    }
    func checkAgain() { if let id = job?.jobId { error = nil; watch(id) } }
    func stopWatching() { polling?.cancel() }

    private func loadDrafts(_ j: BatchJob) {
        var keep: [String: ExtractDraft] = Dictionary(drafts.map { ($0.token, $0) }, uniquingKeysWith: { first, _ in first })     // corrections survive a refresh
        var out: [ExtractDraft] = []
        for p in j.photos {
            let outfitOf: [Int: Int] = Dictionary((p.outfits ?? []).flatMap { o in o.items.map { ($0, o.index) } }, uniquingKeysWith: { first, _ in first })
            for (n, it) in p.items.enumerated() {
                guard var d = ExtractDraft(it) else { continue }
                if let old = keep.removeValue(forKey: d.token) { d = old }
                out.append(d)
                let multi = (p.outfits?.count ?? 1) > 1
                groupName[d.token] = "Photo \(p.index + 1)" + (multi ? " · Outfit \((outfitOf[n] ?? 0) + 1)" : "")
            }
        }
        drafts = out
    }

    func cancelJob() async {
        stopWatching()
        if let id = job?.jobId { try? await APIClient.shared.send("DELETE", "/api/extract/jobs/\(id)") }
        reset()
    }
    func reset() { stopWatching(); stage = .select; job = nil; drafts = []; groupName = [:]; outcome = [:]; photos = [] }

    // MARK: review

    func setAll(_ on: Bool) { for i in drafts.indices where !isSettled(drafts[i].token) { drafts[i].included = on } }
    func remove(token: String) { drafts.removeAll { $0.token == token } }

    /// ADD ALL TO CLOSET. One request carries every confirmed garment with the person's corrections. Safe to repeat: the server never creates an item twice.
    func addAll(only tokens: [String]? = nil, allowDuplicates: Bool = false) async {
        guard !busy, let id = job?.jobId else { return }
        let chosen = tokens.map { t in drafts.filter { t.contains($0.token) } } ?? included
        guard !chosen.isEmpty else { return }
        busy = true; error = nil; defer { busy = false }
        let body = BatchConfirmBody(items: chosen.map { ConfirmEntry(token: $0.token, name: $0.name, category: $0.category, primaryColor: $0.colour) }, allowDuplicates: allowDuplicates)
        do {
            let r: BatchConfirmResult = try await APIClient.shared.post("/api/extract/jobs/\(id)/confirm", body: body)
            for o in r.results { outcome[o.token] = o }
            for o in r.outfits ?? [] where !autoOutfits.contains(o) { autoOutfits.append(o) }
            stage = .done
            if r.failed == 0 { Haptics.success() }
        } catch { self.error = error.localizedDescription }        // nothing is lost: the drafts and the person's corrections stay, and the same button retries safely
    }
}

struct ExtractView: View {
    @StateObject private var model = BatchModel()
    @State private var status: ExtractStatus?
    @State private var picks: [PhotosPickerItem] = []
    @State private var categories: [Category] = []
    @State private var editingDraft: String?
    @State private var adding = false
    @State private var camera = false
    @State private var outfitSaved: Set<String> = []
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                PageHeader(eyebrow: "Photo recognition", title: "Add from", emphasis: "photos", subtitle: "Choose several outfit photos at once. OFTLY finds every garment, you check them, and one tap adds them all to your closet.")
                StepIndicator(steps: ["Choose", "Analyse", "Review", "Done"], current: { switch model.stage { case .select: return 0; case .processing: return 1; case .review: return 2; case .done: return 3 } }())
                notices
                if let e = model.error {
if model.stage == .processing { PremiumError(message: e) { model.checkAgain() }.accessibilityLabel("Error: \(e)") }
                    else { PremiumError(message: e).accessibilityLabel("Error: \(e)") }
                }
                switch model.stage {
                case .select: selectStage
                case .processing: processingStage
                case .review: reviewStage
                case .done: doneStage
                }
            }.padding(Theme.space)
        }
        .background(Theme.paper)
        .safeAreaInset(edge: .bottom) { if model.stage == .review, !model.drafts.isEmpty { addBar } }
        .navigationTitle("Add from photos").navigationBarTitleDisplayMode(.inline)
        .task {
            status = try? await APIClient.shared.get("/api/extract/status")
            categories = (try? await APIClient.shared.get("/api/categories")) ?? []
        }
        .onChange(of: picks) { _, items in Task { await model.add(picked: items); picks = [] } }
        .onDisappear { model.stopWatching(); if model.stage != .done, model.job != nil { Task { await model.cancelJob() } } }     // unconfirmed drafts never linger
        .fullScreenCover(isPresented: $camera) { CameraPicker { img in model.add(img) }.ignoresSafeArea() }
        .sheet(isPresented: $adding) { GarmentEditor { _ in } }
        .sheet(isPresented: Binding(get: { editingDraft != nil }, set: { if !$0 { editingDraft = nil } })) {
            if let t = editingDraft, let i = model.drafts.firstIndex(where: { $0.token == t }) { DraftEditor(draft: $model.drafts[i], categories: categories) }
        }
    }

    // MARK: notices

    @ViewBuilder private var notices: some View {
        if let s = status, !s.available {
PremiumEmpty(icon: "wand.and.stars", title: "Recognition is not available yet", message: (s.reason ?? "Garment cut-outs are not available on this server.") + " Nothing is added until a recognition model is set up. You can still add items by hand or from a product link.")
        } else if let s = status, !(s.evaluation?.claimsAllowed ?? false) {
            Label("Recognition is experimental and has not been accuracy-tested yet. Check every item before it is added.", systemImage: "info.circle").font(.footnote).foregroundStyle(Theme.mute).softCard(padding: 14)
        }
    }

    // MARK: 1. choose

    private var selectStage: some View {
        VStack(alignment: .leading, spacing: 16) {
            if model.photos.isEmpty {
                PhotosPicker(selection: $picks, maxSelectionCount: BatchModel.maxPhotos - model.photos.count, matching: .images) {
                    VStack(spacing: 14) {
                        Image(systemName: "photo.on.rectangle.angled").font(.system(size: 34, weight: .light)).foregroundStyle(Theme.ink)
                        Text("Choose photos").font(.system(.title3, design: .serif).weight(.medium)).foregroundStyle(Theme.ink)
                        Text("Up to \(BatchModel.maxPhotos) at once. Whole outfits are fine.").font(.footnote).foregroundStyle(Theme.mute)
                    }
                    .frame(maxWidth: .infinity, minHeight: 200)
                    .background(RoundedRectangle(cornerRadius: 24, style: .continuous).fill(Theme.paper2))
                    .overlay(RoundedRectangle(cornerRadius: 24, style: .continuous).strokeBorder(Theme.line, style: StrokeStyle(lineWidth: 1.5, dash: [6, 6])))
                }.buttonStyle(.plain).accessibilityLabel("Upload multiple photos")
            } else {
                HStack {
                    SectionHeader(title: "\(model.photos.count) photo\(model.photos.count == 1 ? "" : "s") selected")
                    PhotosPicker(selection: $picks, maxSelectionCount: BatchModel.maxPhotos - model.photos.count, matching: .images) { Label("Add more", systemImage: "plus").font(.subheadline.weight(.semibold)).foregroundStyle(Theme.ink).frame(minHeight: 44) }
                        .disabled(model.photos.count >= BatchModel.maxPhotos)
                }
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 104), spacing: 10)], spacing: 10) {
                    ForEach(Array(model.photos.enumerated()), id: \.element.id) { i, p in
                        Image(uiImage: p.image).resizable().scaledToFill().frame(height: 150).frame(maxWidth: .infinity).clipped().photoFrame(radius: 16)
                            .overlay(alignment: .topTrailing) {
                                VStack(spacing: 0) {
                                    Button { model.remove(p) } label: { Image(systemName: "xmark.circle.fill").font(.title3).symbolRenderingMode(.palette).foregroundStyle(.white, .black.opacity(0.6)).frame(minWidth: Theme.minTap, minHeight: Theme.minTap) }
                                        .accessibilityLabel("Remove photo \(i + 1)")
                                    Button { model.rotate(p) } label: { Image(systemName: "rotate.right").font(.callout).symbolRenderingMode(.palette).foregroundStyle(.white, .black.opacity(0.6)).frame(minWidth: Theme.minTap, minHeight: Theme.minTap) }
                                        .accessibilityLabel("Rotate photo \(i + 1)")
                                }
                            }
                            .accessibilityLabel("Photo \(i + 1) of \(model.photos.count)")
                    }
                }
                Button { Task { await model.start() } } label: {
                    Group { if model.busy { ProgressView().tint(Theme.onAccent) } else { Text("Analyse \(model.photos.count) photo\(model.photos.count == 1 ? "" : "s")") } }.frame(maxWidth: .infinity)
                }.buttonStyle(PrimaryButtonStyle()).disabled(model.busy || !(status?.available ?? false))
            }
            if UIImagePickerController.isSourceTypeAvailable(.camera) {
                Button { camera = true } label: { Label("Take a photograph", systemImage: "camera").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle())
            }
            Label("JPEG or PNG. Show the whole outfit in good light; several people or outfits in one photo are fine. Photos stay private to your account and the originals are deleted once they have been analysed.", systemImage: "lock")
                .font(.footnote).foregroundStyle(Theme.mute)
            Button { adding = true } label: { Label("Add an item by hand instead", systemImage: "plus").frame(maxWidth: .infinity) }.buttonStyle(GhostButtonStyle())
        }
    }

    // MARK: 2. progress

    private var processingStage: some View {
        let j = model.job
        let done = j?.done ?? 0, total = max(1, j?.total ?? 1), found = j?.garments ?? 0
        return VStack(alignment: .leading, spacing: 18) {
            PageHeader(eyebrow: "Step 2 of 4", title: "Reading your", emphasis: "photos", subtitle: "Finding each garment and accessory, cutting it out and measuring its colour.")
            // Placeholder garments pulse while the server works; they are decoration only and are read out as one "Analysing" status below.
            HStack(spacing: 10) { ForEach(0..<3, id: \.self) { _ in Skeleton(height: 148, radius: Atelier.imageRadius) } }.accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 8) {
                ProgressView(value: Double(done), total: Double(total)).tint(Theme.accent)
                HStack {
                    Text("Photo \(min(done + 1, total)) of \(total)").font(.subheadline.weight(.semibold)).foregroundStyle(Theme.ink)
                    Spacer()
                    Text("\(found) garment\(found == 1 ? "" : "s") so far").font(.subheadline).foregroundStyle(Theme.mute)
                }
            }
            .accessibilityElement(children: .ignore)
            .accessibilityLabel("Analysing. Photo \(min(done + 1, total)) of \(total). \(found) garments found so far.")
            Label("Nothing is added to your closet until you confirm it.", systemImage: "checkmark.shield").font(.footnote).foregroundStyle(Theme.mute)
            Button("Cancel", role: .destructive) { Task { await model.cancelJob() } }.buttonStyle(GhostButtonStyle())
        }.softCard(padding: 20)
    }

    // MARK: 3. review

    private var reviewStage: some View {
        let j = model.job
        return VStack(alignment: .leading, spacing: 14) {
            Text(model.drafts.isEmpty ? "Nothing to add" : "We found \(model.drafts.count) garment\(model.drafts.count == 1 ? "" : "s")").font(.system(.title2, design: .serif).weight(.semibold)).foregroundStyle(Theme.ink)
            Text("\(j?.outfits ?? 0) outfit\(j?.outfits == 1 ? "" : "s") in \(j?.total ?? 0) photo\(j?.total == 1 ? "" : "s"). Nothing is in your closet yet.").font(.footnote).foregroundStyle(Theme.mute)
            if !model.drafts.isEmpty {
                HStack {
                    Button("Select all") { model.setAll(true) }.buttonStyle(QuietButtonStyle())
                    Button("Deselect all") { model.setAll(false) }.buttonStyle(QuietButtonStyle())
                }
            }
            ForEach(j?.photos ?? []) { p in photoSection(p) }
            HStack {
                Button("Start over", role: .destructive) { Task { await model.cancelJob() } }.buttonStyle(GhostButtonStyle())
                Spacer()
                Button { adding = true } label: { Label("Add a missing item by hand", systemImage: "plus") }.buttonStyle(GhostButtonStyle())
            }
        }
    }

    @ViewBuilder private func photoSection(_ p: BatchPhoto) -> some View {
        let mine = model.drafts.filter { model.groupName[$0.token]?.hasPrefix("Photo \(p.index + 1)") == true }
        let others = p.items.filter { $0.status != "staged" }
        if !mine.isEmpty || !others.isEmpty || (p.message?.isEmpty == false) {
            VStack(alignment: .leading, spacing: 10) {
                let names = Array(NSOrderedSet(array: mine.compactMap { model.groupName[$0.token] })) as? [String] ?? []
                ForEach(names.isEmpty ? ["Photo \(p.index + 1)"] : names, id: \.self) { title in
                    let rows = mine.filter { model.groupName[$0.token] == title }
                    SectionHeader(title: title)
                    LazyVGrid(columns: [GridItem(.flexible(), spacing: 12), GridItem(.flexible(), spacing: 12)], spacing: 12) {
                        ForEach(rows) { d in card(d) }
                    }
                }
                if let read = p.outfit?.value, !mine.isEmpty { outfitRead(read) }
                if mine.isEmpty, let m = p.message, !m.isEmpty { Text(m).font(.footnote).foregroundStyle(Theme.danger) }
                ForEach(others, id: \.uid) { it in
                    Text("\(it.name.isEmpty ? "An item" : it.name): \(it.reason?.isEmpty == false ? it.reason! : label(it.status))").font(.footnote).foregroundStyle(Theme.mute)
                }
            }
        }
    }

    /// The stylist's read of the whole photographed outfit. Every line comes from the server; uncertainty and what is not visible are stated, never hidden.
    /// "smart casual" becomes "Smart casual", with ", layered" appended when the photo shows layers. Split into steps so the type checker stays fast.
    static func headline(_ label: String, layered: Bool) -> String {
        let first: String = String(label.prefix(1)).uppercased()
        let rest: String = String(label.dropFirst())
        return first + rest + (layered ? ", layered" : "")
    }

    private func outfitRead(_ r: OutfitRead) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("THE READ").font(.caption2.weight(.semibold)).tracking(1.6).foregroundStyle(Theme.mute)
            if let f = r.formality?.label {
                Text(Self.headline(f, layered: r.layering?.hasPrefix("layered") == true)).font(.fraunces(22, relativeTo: .title3)).foregroundStyle(Theme.ink)
            }
            if let o = r.occasion?.label { Text("Reads as suited to \(o).").font(.subheadline).foregroundStyle(Theme.ink).fixedSize(horizontal: false, vertical: true) }
            if let w = r.weather?.label { Text("Likely suits \(w). \(r.weather?.basis ?? "")").font(.subheadline).foregroundStyle(Theme.ink).fixedSize(horizontal: false, vertical: true) }
            if let s = r.palette?.story, !s.isEmpty { Text(s).font(.subheadline).foregroundStyle(Theme.ink).fixedSize(horizontal: false, vertical: true) }
            ForEach(r.mismatches ?? [], id: \.detail) { m in
                Label(m.detail ?? "", systemImage: "exclamationmark.circle").font(.footnote).foregroundStyle(Theme.ink)
            }
            ForEach(r.notes ?? [], id: \.self) { n in
                Text(n).font(.footnote).foregroundStyle(Theme.mute).fixedSize(horizontal: false, vertical: true)
            }
            if let b = r.basis { Text(b).font(.caption2).foregroundStyle(Theme.mute) }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .softCard(padding: 16)
        .accessibilityElement(children: .combine)
    }

    private func label(_ status: String) -> String { status == "duplicate" ? "already in your closet" : "could not be used" }

    private func card(_ d: ExtractDraft) -> some View {
        let low = !d.uncertain.isEmpty || (d.confidence ?? 1) < 0.6
        return VStack(alignment: .leading, spacing: 8) {
            RemoteImage(path: d.imageUrl, label: d.name).aspectRatio(3.0 / 4.0, contentMode: .fit)
                .background(LinearGradient(colors: [Theme.paper2, Theme.sand], startPoint: .top, endPoint: .bottom))
                .clipShape(RoundedRectangle(cornerRadius: 20, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 20, style: .continuous).stroke(d.needsCheck ? Theme.rose : (d.included ? Theme.accent : Theme.line), lineWidth: d.included || d.needsCheck ? 2 : 1))
                .shadow(color: Atelier.shadow, radius: 10, y: 5)
                .overlay(alignment: .topLeading) {
                    Button { if let i = model.drafts.firstIndex(where: { $0.token == d.token }) { model.drafts[i].included.toggle() } } label: {
                        Image(systemName: d.included ? "checkmark.circle.fill" : "circle").font(.title3).foregroundStyle(d.included ? Theme.accent : Theme.mute)
                            .frame(width: 34, height: 34).background(Circle().fill(Theme.paper.opacity(0.94))).frame(minWidth: Theme.minTap, minHeight: Theme.minTap)
                    }.accessibilityLabel("Add \(d.name) to my closet").accessibilityValue(d.included ? "selected" : "not selected")
                }
                .overlay(alignment: .topTrailing) {
                    HStack(spacing: 0) {
                        Button { editingDraft = d.token } label: { Image(systemName: "pencil").frame(minWidth: Theme.minTap, minHeight: Theme.minTap) }.accessibilityLabel("Correct \(d.name)")
                        Button { model.remove(token: d.token) } label: { Image(systemName: "trash").frame(minWidth: Theme.minTap, minHeight: Theme.minTap) }.accessibilityLabel("Remove \(d.name) from this list")
                    }.font(.footnote).foregroundStyle(Theme.ink)
                }
            Text(d.name).font(.system(.subheadline, design: .serif).weight(.semibold)).foregroundStyle(d.included ? Theme.ink : Theme.mute).lineLimit(2)
            HStack(spacing: 6) {
                if !d.colour.isEmpty { Circle().fill(ColourName.color(d.colour)).frame(width: 9, height: 9).overlay(Circle().stroke(Theme.line, lineWidth: 1)).accessibilityHidden(true) }
                Text(categoryLabel(d.category) + (d.colour.isEmpty ? "" : " · " + d.colour.capitalized) + (d.pattern.isEmpty ? "" : " · " + d.pattern.capitalized)).font(.caption).foregroundStyle(Theme.mute).lineLimit(1)
            }
            if let c = d.confidence {
                HStack(spacing: 8) {
                    ProgressView(value: min(max(c, 0), 1)).tint(low ? Theme.rose : Theme.accent).frame(width: 54)
                    Text("\(Int((c * 100).rounded()))% model score").font(.caption2).foregroundStyle(low ? Theme.rose : Theme.mute)
                }.accessibilityElement(children: .combine)
            }
            if low && !d.needsCheck { Text("Please check").font(.caption2.weight(.semibold)).foregroundStyle(Theme.rose) }
            if !d.uncertain.isEmpty { Text(d.uncertain.joined(separator: ", ")).font(.caption2).foregroundStyle(Theme.mute).lineLimit(2) }
            if d.needsCheck { categoryCheck(d) }
        }
        .opacity(d.included ? 1 : 0.6)
        .accessibilityElement(children: .contain)
    }

    /// An uncertain category: say why, offer the alternatives, and let the person keep or change it. Nothing is added until they do.
    private func categoryCheck(_ d: ExtractDraft) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(d.confirmReason.isEmpty ? "Is this \(categoryLabel(d.category).lowercased())?" : d.confirmReason).font(.caption2).foregroundStyle(Theme.ink).fixedSize(horizontal: false, vertical: true)
            FlowRow() {
                Button("Yes, \(categoryLabel(d.category))") { model.confirmCategory(token: d.token) }.buttonStyle(GhostButtonStyle())
                ForEach(d.alternatives, id: \.category) { a in
                    Button(categoryLabel(a.category)) { model.confirmCategory(token: d.token, as: a.category) }.buttonStyle(GhostButtonStyle())
                }
                Button("Other…") { editingDraft = d.token }.buttonStyle(GhostButtonStyle())
            }
        }
        .accessibilityElement(children: .contain)
    }

    /// The prominent bar: a preview strip of what will be added, and the button.
    private var addBar: some View {
        let chosen = model.included
        return VStack(spacing: 8) {
            if !chosen.isEmpty {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 6) { ForEach(chosen) { d in RemoteImage(path: d.imageUrl, label: d.name).frame(width: 36, height: 46).photoFrame(radius: 8) } }
                }.frame(height: 44).accessibilityLabel("Preview of \(chosen.count) garments to add")
            }
            if let n = model.job?.autoAdded?.count, n > 0, model.undoneCount == nil {
                HStack { Text("\(n) confident item\(n == 1 ? " was" : "s were") added automatically.").font(.caption).foregroundStyle(Theme.ink); Spacer()
                    Button("Undo") { Task { await model.undoAdditions() } }.font(.caption.weight(.semibold)) }
            }
            if !model.needCheck.isEmpty {
                Text("\(model.needCheck.count) item\(model.needCheck.count == 1 ? "" : "s") need a category check before they can be added.").font(.caption).foregroundStyle(Theme.rose)
            }
            Button { Task { await model.addAll() } } label: {
                Group { if model.busy { HStack { ProgressView().tint(Theme.onAccent); Text("Adding…") } } else { Text(chosen.isEmpty ? "Select garments to add" : "Add \(chosen.count) to my closet") } }.frame(maxWidth: .infinity)
            }.buttonStyle(PrimaryButtonStyle()).disabled(chosen.isEmpty || model.busy)
        }
        .padding(.horizontal, Atelier.gutter).padding(.top, 10).padding(.bottom, 8).background(.bar)
    }

    // MARK: 4. result

    private var doneStage: some View {
        let saved = model.savedItems.count
        let failed = model.failedTokens
        let dups = model.drafts.filter { model.outcome[$0.token]?.status == "duplicate" }
        return VStack(alignment: .leading, spacing: 12) {
            Text(saved > 0 ? "Added \(saved) item\(saved == 1 ? "" : "s") to your closet" : "Nothing was added").font(.system(.title2, design: .serif).weight(.semibold)).foregroundStyle(Theme.ink)
            if let n = model.undoneCount {
                Text("Removed \(n) of \(model.addedIDs.count) item\(model.addedIDs.count == 1 ? "" : "s") you just added.").font(.footnote).foregroundStyle(Theme.mute)
            } else if !model.addedIDs.isEmpty {
                Button { Task { await model.undoAdditions() } } label: { Label("Undo these additions", systemImage: "arrow.uturn.backward") }
                    .buttonStyle(GhostButtonStyle()).disabled(model.busy).accessibilityHint("Removes the items that were just added to your closet")
            }
            ForEach(model.autoOutfits, id: \.outfitId) { o in
                Label(o.wearLogged ? "\(o.name) — saved as an outfit and logged as worn today" : "\(o.name) — saved as an outfit", systemImage: "sparkles")
                    .font(.subheadline).foregroundStyle(Theme.ink).fixedSize(horizontal: false, vertical: true)
            }
            ForEach(model.drafts.filter { model.isSettled($0.token) }) { d in
                Label(d.name, systemImage: "checkmark.circle.fill").font(.subheadline).foregroundStyle(Theme.ink)
            }
            if !dups.isEmpty {
                Text("\(dups.count) already in your closet and were not added twice.").font(.footnote).foregroundStyle(Theme.mute)
                Button("Add those anyway") { Task { await model.addAll(only: dups.map(\.token), allowDuplicates: true) } }.buttonStyle(GhostButtonStyle()).disabled(model.busy)
            }
            if !failed.isEmpty {
                VStack(alignment: .leading, spacing: 6) {
                    Text("\(failed.count) could not be added").font(.subheadline.weight(.semibold)).foregroundStyle(Theme.danger)
                    ForEach(model.drafts.filter { failed.contains($0.token) }) { d in
                        Text("\(d.name): \(model.outcome[d.token]?.reason ?? "Please try again.")").font(.footnote).foregroundStyle(Theme.mute)
                    }
                    Button { Task { await model.addAll(only: failed) } } label: { Text("Retry the \(failed.count) that failed").frame(maxWidth: .infinity) }.buttonStyle(PrimaryButtonStyle()).disabled(model.busy)
                }.softCard()
            }
            outfitButtons
            Button { dismiss() } label: { Text("Done").frame(maxWidth: .infinity) }.buttonStyle(PrimaryButtonStyle()).padding(.top, 4)
        }
    }

    /// One saved outfit per photo/outfit group of two or more garments that were added together. The garments stay separate closet items; the outfit only points at them.
    @ViewBuilder private var outfitButtons: some View {
        let groups = Dictionary(grouping: model.drafts.filter { model.isSettled($0.token) }, by: { model.groupName[$0.token] ?? "" })
        ForEach(groups.keys.sorted(), id: \.self) { key in
            let ids = (groups[key] ?? []).compactMap { model.outcome[$0.token]?.item?.id }
            if ids.count >= 2 {
                Button { Task { await saveOutfit(key, ids) } } label: { Text(outfitSaved.contains(key) ? "\(key) saved as an outfit" : "Also save \(key) as one outfit").frame(maxWidth: .infinity) }
                    .buttonStyle(QuietButtonStyle()).disabled(outfitSaved.contains(key) || model.busy)
            }
        }
    }

    private func saveOutfit(_ key: String, _ ids: [Int]) async {
        model.busy = true; defer { model.busy = false }
        do {
            let _: SavedOutfit = try await APIClient.shared.post("/api/outfits", body: OutfitSave(name: "From my outfit photo", itemIds: ids, reason: "Worn together in one photo."), idempotent: true)
            outfitSaved.insert(key); Haptics.success()
        } catch { model.error = error.localizedDescription }
    }

    private func categoryLabel(_ id: String) -> String { categories.first { $0.id == id }?.label ?? id.replacingOccurrences(of: "_", with: " ").capitalized }
}

/// Fix a detected item before it is added: name, category and colour.
struct DraftEditor: View {
    @Binding var draft: ExtractDraft
    let categories: [Category]
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    PageHeader(eyebrow: "Correct item", title: "Fix the", emphasis: "details", subtitle: "Change anything the recognition got wrong. Nothing is added until you confirm.")
                    RemoteImage(path: draft.imageUrl, label: draft.name).frame(maxWidth: .infinity).frame(height: 220).photoFrame(radius: 20)
                    VStack(alignment: .leading, spacing: 16) {
                        LabeledField(title: "Name", text: $draft.name)
                        VStack(alignment: .leading, spacing: 6) {
                            Eyebrow("Category")
                            Picker("Category", selection: $draft.category) { ForEach(categories) { Text($0.label).tag($0.id) } }
                                .pickerStyle(.menu).tint(Theme.ink).frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, 10).frame(minHeight: 48)
                                .background(RoundedRectangle(cornerRadius: 14, style: .continuous).fill(Theme.paper2))
                                .overlay(RoundedRectangle(cornerRadius: 14, style: .continuous).stroke(Theme.line, lineWidth: 1))
                        }
                        LabeledField(title: "Colour", text: $draft.colour, prompt: "navy, camel, charcoal", lowercase: true)
                    }.softCard()
                }.padding(.horizontal, Atelier.gutter).padding(.vertical, Theme.space)
            }
            .background(Theme.paper)
            .safeAreaInset(edge: .bottom) {
                Button { draft.needsCheck = false; dismiss() } label: { Text("Done").frame(maxWidth: .infinity) }.buttonStyle(PrimaryButtonStyle())
                    .disabled(draft.name.trimmingCharacters(in: .whitespaces).isEmpty).padding(.horizontal, Atelier.gutter).padding(.vertical, 10).background(.bar)
            }
            .navigationTitle("Correct item").navigationBarTitleDisplayMode(.inline)
        }
    }
}

/// Wraps its children onto new lines when they do not fit (used for the category choices).
struct FlowRow: Layout {
    var spacing: CGFloat = 6
    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let w = proposal.width ?? .infinity
        var x: CGFloat = 0, y: CGFloat = 0, rowH: CGFloat = 0, maxX: CGFloat = 0
        for v in subviews {
            let s = v.sizeThatFits(.unspecified)
            if x > 0 && x + s.width > w { x = 0; y += rowH + spacing; rowH = 0 }
            x += s.width + spacing; rowH = max(rowH, s.height); maxX = max(maxX, x - spacing)
        }
        return CGSize(width: proposal.width ?? maxX, height: y + rowH)
    }
    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        var x = bounds.minX, y = bounds.minY, rowH: CGFloat = 0
        for v in subviews {
            let s = v.sizeThatFits(.unspecified)
            if x > bounds.minX && x + s.width > bounds.maxX { x = bounds.minX; y += rowH + spacing; rowH = 0 }
            v.place(at: CGPoint(x: x, y: y), proposal: ProposedViewSize(s)); x += s.width + spacing; rowH = max(rowH, s.height)
        }
    }
}
