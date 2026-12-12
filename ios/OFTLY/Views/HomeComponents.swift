import SwiftUI

/// Home opening: today's date as a tracked eyebrow, the greeting in large serif type, one question, then a photographic band of the person's own
/// most recent garments (real images only; nothing is shown when the closet is empty).
struct HomeHero: View {
    let title: String
    var emphasis: String? = nil
    let question: String
    let recent: [Garment]

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            PageHeader(eyebrow: Date().formatted(.dateTime.weekday(.wide).day().month(.wide)), title: title, emphasis: emphasis, subtitle: question)
            if !recent.isEmpty { band }
        }
    }

    private var band: some View {
        let pics = Array(recent.prefix(4))
        return HStack(spacing: 6) {
            ForEach(pics) { g in
                RemoteImage(path: g.imagePath, label: g.name).frame(maxWidth: .infinity).frame(height: 132).background(Theme.sand).clipped()
            }
        }
        .clipShape(RoundedRectangle(cornerRadius: 22, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 22, style: .continuous).stroke(Theme.line, lineWidth: 1))
        .shadow(color: Atelier.shadow, radius: 14, y: 6)
        .accessibilityHidden(true)
    }
}

/// Three honest numbers from the server's insights, set as large serif numerals.
struct WardrobeSummary: View {
    let total: Int, worn30: Int, neverWorn: Int
    var body: some View {
        HStack(spacing: 0) {
            stat("\(total)", "pieces")
            Rectangle().fill(Theme.line).frame(width: 1, height: 40)
            stat("\(worn30)", "worn this month")
            Rectangle().fill(Theme.line).frame(width: 1, height: 40)
            stat("\(neverWorn)", "never worn")
        }
        .padding(.vertical, 18).softCard(padding: 0)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Your wardrobe: \(total) pieces, \(worn30) worn this month, \(neverWorn) never worn")
    }
    private func stat(_ n: String, _ label: String) -> some View {
        VStack(spacing: 4) {
            Text(n).font(.system(size: 30, weight: .medium, design: .serif)).foregroundStyle(Theme.ink).minimumScaleFactor(0.6).lineLimit(1)
            Text(label).font(.caption).foregroundStyle(Theme.mute).multilineTextAlignment(.center)
        }.frame(maxWidth: .infinity)
    }
}

/// Garment in a horizontal rail: the shared garment card at rail width.
struct GarmentTile: View {
    let garment: Garment
    var body: some View { GarmentCard(garment: garment, width: 150).accessibilityElement(children: .combine) }
}
