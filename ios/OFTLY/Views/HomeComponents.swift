import SwiftUI

/// Home hero: the greeting in editorial type beside a collage of the person's own most recent garments (real images only; no collage when the closet is empty).
struct HomeHero: View {
    let title: String
    var emphasis: String? = nil
    let question: String
    let recent: [Garment]

    var body: some View {
        HStack(alignment: .center, spacing: 14) {
            MagHero(title: title, emphasis: emphasis, text: question)
            if !recent.isEmpty { collage.frame(width: 118).accessibilityHidden(true) }
        }
        .padding(Theme.space + 4)
        .background(RoundedRectangle(cornerRadius: Theme.radius + 4, style: .continuous).fill(Theme.paper2))
        .overlay(RoundedRectangle(cornerRadius: Theme.radius + 4, style: .continuous).stroke(Theme.line, lineWidth: 1))
        .accessibilityElement(children: .combine)
    }

    private var collage: some View {
        let pics = Array(recent.prefix(3))
        return ZStack {
            ForEach(Array(pics.enumerated()), id: \.element.id) { i, g in
                RemoteImage(path: g.imagePath, label: g.name)
                    .frame(width: 70, height: 92).background(Theme.sand)
                    .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                    .overlay(RoundedRectangle(cornerRadius: 10, style: .continuous).stroke(Theme.paper, lineWidth: 2))
                    .shadow(color: .black.opacity(0.08), radius: 6, y: 3)
                    .rotationEffect(.degrees(Double(i - 1) * 7))
                    .offset(x: CGFloat(i - 1) * 22, y: CGFloat(abs(i - 1)) * 4)
            }
        }.frame(height: 110)
    }
}

/// Three honest numbers from the server's insights: how many pieces, how many were worn in 30 days, how many have never been worn.
struct WardrobeSummary: View {
    let total: Int, worn30: Int, neverWorn: Int
    var body: some View {
        HStack(spacing: 0) {
            stat("\(total)", "pieces")
            Divider().overlay(Theme.line).frame(height: 36)
            stat("\(worn30)", "worn this month")
            Divider().overlay(Theme.line).frame(height: 36)
            stat("\(neverWorn)", "never worn")
        }
        .padding(.vertical, 14)
        .background(RoundedRectangle(cornerRadius: Theme.radius, style: .continuous).fill(Theme.panel))
        .overlay(RoundedRectangle(cornerRadius: Theme.radius, style: .continuous).stroke(Theme.line, lineWidth: 1))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Your wardrobe: \(total) pieces, \(worn30) worn this month, \(neverWorn) never worn")
    }
    private func stat(_ n: String, _ label: String) -> some View {
        VStack(spacing: 2) {
            Text(n).font(.oftlyTitle).foregroundStyle(Theme.ink).minimumScaleFactor(0.6).lineLimit(1)
            Text(label).font(.caption).foregroundStyle(Theme.mute).multilineTextAlignment(.center)
        }.frame(maxWidth: .infinity)
    }
}

/// Large image-first card for a garment rail.
struct GarmentTile: View {
    let garment: Garment
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            RemoteImage(path: garment.imagePath, label: garment.name)
                .frame(width: 156, height: 208).background(Theme.sand)
                .clipShape(RoundedRectangle(cornerRadius: Theme.radius, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: Theme.radius, style: .continuous).stroke(Theme.line, lineWidth: 1))
            Text(garment.name).font(.subheadline.weight(.semibold)).foregroundStyle(Theme.ink).lineLimit(1).frame(width: 156, alignment: .leading)
            Text(garment.categoryLabel ?? "").font(.caption).foregroundStyle(Theme.mute).lineLimit(1).frame(width: 156, alignment: .leading)
        }
        .accessibilityElement(children: .combine)
    }
}
