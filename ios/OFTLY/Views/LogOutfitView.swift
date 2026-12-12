import SwiftUI
import PhotosUI

/// Log today's outfit from one photo. Everything shown is what the server returned; nothing is recorded until the server says so.
/// Needs the server's recognition model: when it is not configured the screen says so plainly and nothing can be logged.
struct LogOutfitView: View {
    @State private var status: ExtractStatus?
    @State private var picked: PhotosPickerItem?
    @State private var image: UIImage?
    @State private var jpeg: Data?
    @State private var camera = false
    @State private var date = Date()
    @State private var busy = false
    @State private var error: String?
    @State private var view: LogView?
    @State private var closet: [Garment] = []
    @State private var choices: [String: String] = [:]      // entry key -> "match:<id>" | "new" | "skip"
    @State private var extra: Set<Int> = []
    @State private var partial = false
    @State private var fixing = false
    @State private var confirmUndo = false

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                PageHeader(eyebrow: "Outfit log", title: "Log today’s", emphasis: "outfit", subtitle: "OFTLY finds each garment, matches it to your closet and records the outfit as worn.")
                StepIndicator(steps: ["Photo", "Review", "Recorded"], current: view == nil ? 0 : (view?.status == "logged" ? 2 : 1))
                if let error { PremiumError(message: error) }
                if let v = view { result(v) } else { capture }
            }.padding(Theme.space)
        }
        .background(Theme.paper)
        .navigationTitle("Log outfit").navigationBarTitleDisplayMode(.inline)
        .fullScreenCover(isPresented: $camera) { CameraPicker { setImage($0) }.ignoresSafeArea() }
        .onChange(of: picked) { _, item in Task { if let d = try? await item?.loadTransferable(type: Data.self), let img = UIImage(data: d) { setImage(img) } } }
        .confirmationDialog("Remove this log? Garments added only by this log are removed with it.", isPresented: $confirmUndo, titleVisibility: .visible) {
            Button("Undo this log", role: .destructive) { Task { await undo() } }
        }
        .sheet(isPresented: $fixing) { if let v = view { CorrectSheet(view: v, closet: closet) { nv in view = nv } } }
        .task { status = try? await APIClient.shared.get("/api/extract/status") }
    }

    @ViewBuilder private var capture: some View {
        if let s = status, !s.available {
            PremiumEmpty(icon: "camera.metering.unknown", title: "Photo logging is not available yet", message: (s.reason ?? "Outfit recognition is not available on this server.") + " You can still record a saved outfit as worn from Saved outfits.")
        }
        VStack(alignment: .leading, spacing: 12) {
            SectionHeader(title: "Your photo")
            if let image { Image(uiImage: image).resizable().scaledToFit().frame(maxHeight: 360).frame(maxWidth: .infinity).photoFrame().accessibilityLabel("Photo of your outfit, ready to log") }
            else { VStack(spacing: 8) { Image(systemName: "figure.stand").font(.system(size: 34, weight: .light)).foregroundStyle(Theme.mute); Text("Show the whole outfit").font(.footnote).foregroundStyle(Theme.mute) }.frame(maxWidth: .infinity, minHeight: 160).photoFrame().accessibilityHidden(true) }
            PhotosPicker(selection: $picked, matching: .images) { Label("Upload a photo", systemImage: "photo").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle())
            if UIImagePickerController.isSourceTypeAvailable(.camera) { Button { camera = true } label: { Label("Take a photo", systemImage: "camera").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle()) }
            DatePicker("Worn on", selection: $date, in: (Calendar.current.date(byAdding: .day, value: -60, to: Date()) ?? Date())...Date(), displayedComponents: .date).tint(Theme.accent)
            Text("Show the whole outfit, in good light. Your original photo stays private to your account; garments are cut out and saved individually.").font(.footnote).foregroundStyle(Theme.mute)
            Button { Task { await analyse() } } label: { Group { if busy { ProgressView().tint(Theme.onAccent) } else { Text("Analyse and log") } }.frame(maxWidth: .infinity) }
                .buttonStyle(PrimaryButtonStyle()).disabled(jpeg == nil || busy || !(status?.available ?? false))
            if busy { Text("Analysing outfit, identifying garments, matching your closet…").font(.footnote).foregroundStyle(Theme.mute) }
        }.softCard()
    }

    @ViewBuilder private func result(_ v: LogView) -> some View {
        if v.status == "logged" { done(v) } else if v.status == "pending" { review(v) }
        else { Text("This log was removed.").foregroundStyle(Theme.mute); Button("Log another") { reset() }.buttonStyle(QuietButtonStyle()) }
    }

    private func done(_ v: LogView) -> some View {
        let newIds = Set(v.newItemIds ?? [])
        return VStack(alignment: .leading, spacing: 14) {
            Text(v.duplicate == true ? "This photo was already logged." : "Recorded as worn.").font(.system(.title2, design: .serif).weight(.semibold)).foregroundStyle(Theme.ok)
            if let d = v.date { Text(d).foregroundStyle(Theme.mute) }
            if let p = v.photoUrl { RemoteImage(path: p, label: "Your logged outfit photo").frame(height: 280).photoFrame() }
            if let o = v.outfit {
                SectionHeader(title: "Garments")
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 10) {
                        ForEach(o.items) { i in
                            VStack(alignment: .leading, spacing: 4) {
                                RemoteImage(path: i.imageUrl, label: i.name).frame(width: 108, height: 140).photoFrame(radius: 12)
                                Text(i.name).font(.footnote.weight(.semibold)).foregroundStyle(Theme.ink).lineLimit(2).frame(width: 100, alignment: .leading)
                                Text(newIds.contains(i.id) ? "New in your closet" : "Already in your closet").font(.caption2).foregroundStyle(Theme.mute)
                            }
                        }
                    }
                }
            }
            ForEach(v.notices ?? [], id: \.self) { Text($0).font(.footnote).foregroundStyle(Theme.mute) }
            ForEach(v.entries.filter { $0.state == "unusable" }) { e in Text("Seen but not used: \(e.name). \(e.reason ?? "")").font(.footnote).foregroundStyle(Theme.mute) }
            Button { Task { closet = await loadCloset(); fixing = true } } label: { Text("Something wrong? Correct garments").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle())
            Button { confirmUndo = true } label: { Text("Undo this log").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle())
            Button { reset() } label: { Text("Log another").frame(maxWidth: .infinity) }.buttonStyle(PrimaryButtonStyle())
        }.softCard()
    }

    private func review(_ v: LogView) -> some View {
        VStack(alignment: .leading, spacing: 14) {
            Text(v.entries.isEmpty ? "No garments were recognised." : "A few things need your OK.").font(.system(.title2, design: .serif).weight(.semibold)).foregroundStyle(Theme.ink)
            Text(v.message ?? "Nothing has been saved yet. OFTLY only records what it is sure of, or what you confirm.").font(.footnote).foregroundStyle(Theme.mute)
            if let p = v.photoUrl { RemoteImage(path: p, label: "Your outfit photo").frame(height: 260).photoFrame() }
            ForEach(v.entries) { e in
                VStack(alignment: .leading, spacing: 8) {
                    HStack(alignment: .top, spacing: 12) {
                        if let cut = e.cutUrl { RemoteImage(path: cut, label: "Cut-out of the \(e.name.lowercased())").frame(width: 76, height: 96).photoFrame(radius: 10) }
                        VStack(alignment: .leading, spacing: 2) {
                            Text(e.name).font(.system(.headline, design: .serif)).foregroundStyle(Theme.ink)
                            Text(stateLabel(e) + (e.confidence.map { ", \(Int(($0 * 100).rounded()))% sure" } ?? "")).font(.footnote).foregroundStyle(Theme.mute)
                            if let m = e.match { Text("Matches \(m.name)").font(.footnote).foregroundStyle(Theme.ink) }
                            if let r = e.reason { Text(r).font(.footnote).foregroundStyle(Theme.mute) }
                        }
                    }
                    if e.state == "review" {
                        ForEach(e.candidates ?? []) { c in option("Same as \(c.name)", "match:\(c.id)", e.key) }
                        if e.cutUrl != nil { option("A new garment: add it to my closet", "new", e.key) }
                        option("Skip it, it is not part of the outfit", "skip", e.key)
                    }
                }.padding(.vertical, 4)
                Divider().overlay(Theme.line)
            }
            if !closet.isEmpty {
                Menu {
                    ForEach(closet.filter { $0.status != "retired" }) { g in
                        Button { if extra.contains(g.id) { extra.remove(g.id) } else { extra.insert(g.id) } } label: { Label(g.name, systemImage: extra.contains(g.id) ? "checkmark" : "plus") }
                    }
                } label: { Text(extra.isEmpty ? "Add a missing piece from your closet" : "\(extra.count) piece\(extra.count == 1 ? "" : "s") added from your closet") }
                    .foregroundStyle(Theme.accent)
            }
            Toggle("Save even if the outfit looks incomplete (for example no shoes)", isOn: $partial).tint(Theme.accent).font(.footnote)
            Button { Task { await confirm(v) } } label: { Group { if busy { ProgressView().tint(Theme.onAccent) } else { Text("Confirm and record as worn") } }.frame(maxWidth: .infinity) }
                .buttonStyle(PrimaryButtonStyle()).disabled(busy)
            Button { Task { await discard(v) } } label: { Text("Discard this photo").frame(maxWidth: .infinity) }.buttonStyle(QuietButtonStyle())
        }.softCard()
        .task { if closet.isEmpty { closet = await loadCloset() } }
    }

    private func option(_ title: String, _ value: String, _ key: String) -> some View {
        Button { choices[key] = value } label: {
            HStack { Image(systemName: choices[key] == value ? "largecircle.fill.circle" : "circle").foregroundStyle(Theme.accent); Text(title).foregroundStyle(Theme.ink).multilineTextAlignment(.leading); Spacer() }
                .frame(minHeight: 44)
        }.buttonStyle(.plain).accessibilityAddTraits(choices[key] == value ? [.isSelected] : [])
    }
    private func stateLabel(_ e: LogEntry) -> String {
        ["matched": "Matched to your closet", "new": "New garment, added to your closet", "review": "Needs your confirmation", "unusable": "Not used"][e.state] ?? e.state
    }

    // MARK: actions
    private func setImage(_ img: UIImage) {
        let maxSide: CGFloat = 1600, s = min(1, maxSide / max(img.size.width, img.size.height))
        let size = CGSize(width: img.size.width * s, height: img.size.height * s)
        let r = UIGraphicsImageRenderer(size: size).image { _ in img.draw(in: CGRect(origin: .zero, size: size)) }
        image = r; jpeg = r.jpegData(compressionQuality: 0.85); error = nil
    }
    private func reset() { view = nil; image = nil; jpeg = nil; picked = nil; choices = [:]; extra = []; partial = false; error = nil }
    private func loadCloset() async -> [Garment] {
        var all: [Garment] = []; var page = 1
        while page <= 5, let p: ItemPage = try? await APIClient.shared.get("/api/items", query: ["page": String(page), "page_size": "100"]) { all += p.items; if page >= p.pages { break }; page += 1 }
        return all
    }
    private func analyse() async {
        guard let jpeg else { return }
        busy = true; defer { busy = false }
        do { view = try await APIClient.shared.upload("/api/log-outfit", jpeg: jpeg, fields: ["worn_date": date.localISO]); error = nil; Haptics.success() }
        catch { self.error = error.localizedDescription }
    }
    private func confirm(_ v: LogView) async {
        var decisions: [String: LogDecisionBody] = [:]
        for e in v.entries where e.state == "review" {
            guard let c = choices[e.key] else { error = "Choose what to do with the \(e.name.lowercased())."; return }
            if c.hasPrefix("match:") { decisions[e.key] = LogDecisionBody(action: "match", itemId: Int(c.dropFirst(6))) } else { decisions[e.key] = LogDecisionBody(action: c, itemId: nil) }
        }
        busy = true; defer { busy = false }
        do { view = try await APIClient.shared.post("/api/log-outfit/\(v.id)/confirm", body: LogConfirmBody(decisions: decisions, addItemIds: Array(extra), allowPartial: partial)); error = nil; Haptics.success() }
        catch { self.error = error.localizedDescription }
    }
    private func discard(_ v: LogView) async { do { try await APIClient.shared.send("DELETE", "/api/log-outfit/\(v.id)"); reset() } catch { self.error = error.localizedDescription } }
    private func undo() async { guard let v = view else { return }; do { try await APIClient.shared.send("DELETE", "/api/log-outfit/\(v.id)"); Haptics.warning(); reset() } catch { self.error = error.localizedDescription } }
}

/// Correct which garments an already-recorded log contains.
private struct CorrectSheet: View {
    let view: LogView; let closet: [Garment]; var onSaved: (LogView) -> Void
    @Environment(\.dismiss) private var dismiss
    @State private var keep: Set<Int> = []
    @State private var add: Set<Int> = []
    @State private var error: String?
    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    PageHeader(eyebrow: "Outfit log", title: "Correct", emphasis: "garments", subtitle: "Keep or remove what was recognised, and add pieces from your closet. An outfit needs at least two.")
                    let have = Set((view.outfit?.items ?? []).map(\.id))
                    RowGroup(title: "In this outfit") {
                        let items = view.outfit?.items ?? []
                        ForEach(Array(items.enumerated()), id: \.element.id) { i, it in
                            toggle(it.name, keep.contains(it.id)) { flip(&keep, it.id) }
                            if i < items.count - 1 { Divider().overlay(Theme.line).padding(.leading, 16) }
                        }
                    }
                    let extras = closet.filter { !have.contains($0.id) && $0.status == "available" }
                    if !extras.isEmpty {
                        RowGroup(title: "Add from your closet") {
                            ForEach(Array(extras.enumerated()), id: \.element.id) { i, g in
                                toggle(g.name, add.contains(g.id)) { flip(&add, g.id) }
                                if i < extras.count - 1 { Divider().overlay(Theme.line).padding(.leading, 16) }
                            }
                        }
                    }
                    if let error { PremiumError(message: error) }
                }.padding(.horizontal, Atelier.gutter).padding(.vertical, Theme.space)
            }
            .background(Theme.paper).tint(Theme.accent)
            .navigationTitle("Correct garments").navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) { Button("Save") { Task { await save() } }.disabled(keep.count + add.count < 2) }
            }
            .onAppear { keep = Set((view.outfit?.items ?? []).map(\.id)) }
        }
    }
    private func flip(_ s: inout Set<Int>, _ id: Int) { if s.contains(id) { s.remove(id) } else { s.insert(id) } }
    private func toggle(_ t: String, _ on: Bool, _ a: @escaping () -> Void) -> some View {
        Button(action: a) { HStack { Text(t).font(.body.weight(.medium)).foregroundStyle(Theme.ink); Spacer(); Image(systemName: on ? "checkmark.circle.fill" : "circle").foregroundStyle(on ? Theme.accent : Theme.mute) }.padding(.horizontal, 16).frame(minHeight: 52).contentShape(Rectangle()) }.buttonStyle(.plain).accessibilityAddTraits(on ? [.isSelected] : [])
    }
    private func save() async {
        do { let v: LogView = try await APIClient.shared.patch("/api/log-outfit/\(view.id)", body: LogCorrectBody(itemIds: Array(keep.union(add)))); onSaved(v); dismiss() }
        catch { self.error = error.localizedDescription }
    }
}
