import SwiftUI

/// Style guides: short, practical reading, identical to the website's /learn pages (content is generated from frontend/guides.js).
struct StyleGuidesView: View {
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                PageHeader(eyebrow: "Learn", title: "Style", emphasis: "guides", subtitle: "Short, practical reading. General guidance, not drawn from your wardrobe.")
                ForEach(Array(StyleGuides.all.enumerated()), id: \.element.id) { i, g in
                    NavigationLink { GuideDetail(guide: g) } label: {
                        HStack(alignment: .top, spacing: 14) {
                            Text(String(format: "%02d", i + 1)).font(.system(size: 22, weight: .light, design: .serif)).foregroundStyle(Theme.mute).frame(width: 34, alignment: .leading).accessibilityHidden(true)
                            VStack(alignment: .leading, spacing: 6) {
                                Text(g.title).font(.system(.headline, design: .serif)).foregroundStyle(Theme.ink).multilineTextAlignment(.leading)
                                Text(g.blurb).font(.subheadline).foregroundStyle(Theme.mute).multilineTextAlignment(.leading)
                            }
                            Spacer(minLength: 0)
                            Image(systemName: "chevron.right").font(.footnote.weight(.semibold)).foregroundStyle(Theme.mute).accessibilityHidden(true)
                        }.softCard()
                    }.buttonStyle(.plain)
                }
            }.padding(.horizontal, Atelier.gutter).padding(.vertical, Theme.space)
        }
        .background(Theme.paper).navigationTitle("Style guides").navigationBarTitleDisplayMode(.inline)
    }
}

struct GuideDetail: View {
    let guide: StyleGuide
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                PageHeader(eyebrow: "Style guide", title: guide.title, subtitle: guide.lede)
                ForEach(Array(guide.sections.enumerated()), id: \.offset) { _, s in
                    VStack(alignment: .leading, spacing: 6) {
                        Text(s.0).font(.system(.title3, design: .serif).weight(.medium)).foregroundStyle(Theme.ink).accessibilityAddTraits(.isHeader)
                        Text(s.1).font(.body).foregroundStyle(Theme.ink).fixedSize(horizontal: false, vertical: true)
                    }
                    Divider().overlay(Theme.line)
                }
            }.padding(.horizontal, Atelier.gutter).padding(.vertical, Theme.space).frame(maxWidth: .infinity, alignment: .leading)
        }
        .background(Theme.paper).navigationTitle(guide.title).navigationBarTitleDisplayMode(.inline)
    }
}
