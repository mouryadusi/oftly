import SwiftUI

struct DiaryView: View {
    @State private var month = Calendar.current.dateComponents([.year, .month], from: Date())
    @State private var diary: Diary?
    @State private var error: String?
    @State private var selected: String?
    @State private var removing: DiaryEntry?

    private var monthKey: String { String(format: "%04d-%02d", month.year ?? 2026, month.month ?? 1) }
    private var title: String {
        let d = Calendar.current.date(from: month) ?? Date(); return d.formatted(.dateTime.month(.wide).year())
    }

    var body: some View {
        Group {
            ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    PageHeader(eyebrow: "Planner & diary", title: title, subtitle: "What you wore and what you planned. Tap a day to see it.")
                    if let error { PremiumError(message: error) { Task { await load() } } }
                    if let dy = diary {
                        let cols = Array(repeating: GridItem(.flexible(), spacing: 6), count: 7)
                        LazyVGrid(columns: cols, spacing: 6) {
                            ForEach(["M", "T", "W", "T", "F", "S", "S"].indices, id: \.self) { Eyebrow(["M", "T", "W", "T", "F", "S", "S"][$0]) }
                            ForEach(0..<max(0, dy.weekdayOfFirst), id: \.self) { _ in Color.clear.frame(height: 58) }
                            ForEach(dy.days) { day in
                                Button { selected = day.date } label: {
                                    VStack(spacing: 3) {
                                        Text(String(Int(day.date.suffix(2)) ?? 0)).font(.caption.weight(day.date == dy.today ? .bold : .regular)).foregroundStyle(selected == day.date ? Theme.onAccent : Theme.ink)
                                        if let g = day.entries.first?.items.first { RemoteImage(path: g.imageUrl, label: "").frame(width: 30, height: 30).clipShape(Circle()) }
                                        else { Spacer(minLength: 0) }
                                    }.frame(maxWidth: .infinity, minHeight: 58)
                                    .background(RoundedRectangle(cornerRadius: 14, style: .continuous).fill(selected == day.date ? Theme.accent : (day.entries.isEmpty ? Color.clear : Theme.paper2)))
                                    .overlay(RoundedRectangle(cornerRadius: 14, style: .continuous).stroke(day.date == dy.today ? Theme.ink : Theme.line, lineWidth: day.date == dy.today ? 1.5 : 1))
                                }.buttonStyle(.plain)
                                .accessibilityLabel("\(Self.pretty(day.date)), \(day.entries.isEmpty ? "nothing recorded" : "\(day.entries.count) outfit\(day.entries.count == 1 ? "" : "s")")")
                            }
                        }
                        if let sel = dy.days.first(where: { $0.date == selected }) {
                            SectionHeader(title: Self.pretty(sel.date))
                            if sel.entries.isEmpty { PremiumEmpty(icon: "calendar", title: "Nothing recorded", message: "Record what you wore, or plan an outfit, from Style me.").softCard(padding: 0) }
                            ForEach(sel.entries) { e in
                                VStack(alignment: .leading, spacing: 10) {
                                    OutfitStrip(entry: e)
                                    HStack {
                                        Text(e.worn ? (e.fromPhoto ? "Worn, from a photo" : "Worn") : "Planned").font(.footnote.weight(.medium)).foregroundStyle(Theme.mute)
                                        Spacer()
                                        Button("Remove", role: .destructive) { removing = e }.font(.footnote.weight(.semibold)).frame(minHeight: 44)
                                    }
                                }.softCard()
                            }
                        } else { Text("Choose a day to see what was recorded.").font(.subheadline).foregroundStyle(Theme.mute) }
                    } else if error == nil { Skeleton(height: 320) }
                }.padding(.horizontal, Atelier.gutter).padding(.vertical, Theme.space)
            }
            .background(Theme.paper)
            .confirmationDialog("Remove this diary entry? Your garments and saved outfits are not deleted.", isPresented: Binding(get: { removing != nil }, set: { if !$0 { removing = nil } }), titleVisibility: .visible) {
                Button("Remove entry", role: .destructive) { if let e = removing { Task { await remove(e) } } }
            }
            .navigationTitle("Planner").navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) { Button { shift(-1) } label: { Label("Previous month", systemImage: "chevron.left") } }
                ToolbarItem(placement: .topBarTrailing) { Button { shift(1) } label: { Label("Next month", systemImage: "chevron.right") } }
            }
            .task(id: monthKey) { await load() }
            .refreshable { await load() }
        }
    }

    private func shift(_ n: Int) {
        if let d = Calendar.current.date(from: month), let s = Calendar.current.date(byAdding: .month, value: n, to: d) {
            month = Calendar.current.dateComponents([.year, .month], from: s)
        }
    }

    private func load() async {
        do {
            let d: Diary = try await APIClient.shared.get("/api/diary", query: ["month": monthKey]); diary = d; error = nil
            if selected == nil || !(d.days.contains { $0.date == selected }) { selected = d.days.contains { $0.date == d.today } ? d.today : d.days.first?.date }
        } catch { self.error = error.localizedDescription }
    }

    private func remove(_ e: DiaryEntry) async {
        do { try await APIClient.shared.send("DELETE", "/api/calendar/\(e.calendarId)"); Haptics.warning(); removing = nil; await load() } catch { self.error = error.localizedDescription }
    }

    private static func pretty(_ iso: String) -> String {
        let f = DateFormatter(); f.dateFormat = "yyyy-MM-dd"; f.locale = Locale(identifier: "en_US_POSIX")
        return f.date(from: iso)?.formatted(.dateTime.weekday(.wide).day().month(.wide)) ?? iso
    }
}

/// One diary entry: the pieces as small photos with the outfit's name.
struct OutfitStrip: View {
    let entry: DiaryEntry
    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 6) {
                    ForEach(entry.items) { g in
                        RemoteImage(path: g.imageUrl, label: g.name).frame(width: 76, height: 98).photoFrame(radius: 12)
                    }
                }
            }
            Text(entry.name).font(.system(.subheadline, design: .serif).weight(.semibold)).foregroundStyle(Theme.ink)
        }.accessibilityElement(children: .combine)
    }
}
