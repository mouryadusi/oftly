import SwiftUI

/// Outfits the person saved. They can record one as worn on any date up to tomorrow (the server enforces the same limit) or delete it.
struct SavedOutfitsView: View {
    @State private var outfits: [OutfitRecord] = []
    @State private var loaded = false
    @State private var message: String?
    @State private var wearing: OutfitRecord?
    @State private var date = Date()
    @State private var toDelete: OutfitRecord?
    @State private var planning: OutfitRecord?
    @State private var planDate = Date()

    var body: some View {
        List {
            if let message { Text(message).foregroundStyle(Theme.mute) }
            ForEach(outfits) { o in
                VStack(alignment: .leading, spacing: 8) {
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack { ForEach(o.items) { g in RemoteImage(path: g.imagePath, label: g.name).frame(width: 90, height: 110).clipShape(RoundedRectangle(cornerRadius: 8)) } }
                    }
                    Text((o.name ?? "").isEmpty ? "Outfit \(o.id)" : o.name!).font(.oftlySubheading)
                    Text(o.items.map(\.name).joined(separator: ", ")).font(.footnote).foregroundStyle(Theme.mute)
                    if !o.allAvailable { Text("Includes a piece marked laundry or retired.").font(.footnote) }
                    HStack {
                        Button("Wear on a date") { date = Date(); wearing = o }.buttonStyle(.bordered).disabled(!o.allAvailable)
                        Button("Plan") { planDate = Date(); planning = o }.buttonStyle(.bordered)
                        Button("Delete", role: .destructive) { toDelete = o }.buttonStyle(.bordered)
                    }
                }.padding(.vertical, 4)
            }
            if loaded && outfits.isEmpty { Text("No saved outfits yet. Save one from Style me.").foregroundStyle(Theme.mute) }
        }
        .scrollContentBackground(.hidden).background(Theme.paper).tint(Theme.accent)
        .navigationTitle("Saved outfits").navigationBarTitleDisplayMode(.inline)
        .sheet(item: $planning) { o in
            NavigationStack {
                Form { DatePicker("Plan for", selection: $planDate, in: Date()..., displayedComponents: .date).datePickerStyle(.graphical) }
                    .scrollContentBackground(.hidden).background(Theme.paper).tint(Theme.accent)
                    .navigationTitle("Plan this outfit").navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) { Button("Cancel") { planning = nil } }
                        ToolbarItem(placement: .confirmationAction) { Button("Plan") { Task { await plan(o) } } }
                    }
            }.presentationDetents([.large])
        }
        .sheet(item: $wearing) { o in
            NavigationStack {
                Form { DatePicker("Date worn", selection: $date, in: ...Date().addingTimeInterval(86_400), displayedComponents: .date).datePickerStyle(.graphical) }
                    .navigationTitle("Record as worn").navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) { Button("Cancel") { wearing = nil } }
                        ToolbarItem(placement: .confirmationAction) { Button("Save") { Task { await wear(o) } } }
                    }
            }.presentationDetents([.large])
        }
        .confirmationDialog("Delete this saved outfit? Your garments stay.", isPresented: Binding(get: { toDelete != nil }, set: { if !$0 { toDelete = nil } }), titleVisibility: .visible) {
            Button("Delete", role: .destructive) { if let o = toDelete { Task { await remove(o) } } }
        }
        .task { await load() }
        .refreshable { await load() }
    }

    private func load() async {
        do { outfits = try await APIClient.shared.get("/api/outfits"); message = nil } catch { message = error.localizedDescription }
        loaded = true
    }

    private func wear(_ o: OutfitRecord) async {
        do {
            let _: EmptyResponse = try await APIClient.shared.post("/api/outfits/\(o.id)/wear", body: WearBody(date: date.localISO), idempotent: true)
            wearing = nil; message = "Recorded in your diary."
        } catch { message = error.localizedDescription }
    }

    private func plan(_ o: OutfitRecord) async {
        do {
            let _: EmptyResponse = try await APIClient.shared.post("/api/calendar", body: PlanBody(date: planDate.localISO, outfitId: o.id, worn: false), idempotent: true)
            planning = nil; message = "Planned for \(planDate.formatted(.dateTime.day().month(.wide))). It shows in your diary."; Haptics.success()
        } catch { message = error.localizedDescription }
    }

    private func remove(_ o: OutfitRecord) async {
        do { try await APIClient.shared.send("DELETE", "/api/outfits/\(o.id)"); toDelete = nil; await load() } catch { message = error.localizedDescription }
    }
}

extension OutfitRecord: Hashable { static func == (a: OutfitRecord, b: OutfitRecord) -> Bool { a.id == b.id }; func hash(into h: inout Hasher) { h.combine(id) } }
