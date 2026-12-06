import SwiftUI

/// Style guides: short, practical reading, identical to the website's /learn pages (content is generated from frontend/guides.js).
struct StyleGuidesView: View {
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                Text("Style guides").font(.oftlyTitle).foregroundStyle(Theme.ink).accessibilityAddTraits(.isHeader)
                Text("Short, practical reading. General guidance, not drawn from your wardrobe.").foregroundStyle(Theme.mute)
                ForEach(StyleGuides.all) { g in
                    NavigationLink { GuideDetail(guide: g) } label: {
                        VStack(alignment: .leading, spacing: 4) {
                            Text(g.title).font(.oftlySubheading).foregroundStyle(Theme.ink).multilineTextAlignment(.leading)
                            Text(g.blurb).font(.subheadline).foregroundStyle(Theme.mute).multilineTextAlignment(.leading)
                        }.oftlyCard()
                    }.buttonStyle(.plain)
                }
            }.padding(Theme.space)
        }
        .background(Theme.paper).navigationTitle("Style guides").navigationBarTitleDisplayMode(.inline)
    }
}

struct GuideDetail: View {
    let guide: StyleGuide
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                Text(guide.title).font(.oftlyTitle).foregroundStyle(Theme.ink).accessibilityAddTraits(.isHeader)
                Text(guide.lede).font(.oftlyTagline).foregroundStyle(Theme.mute)
                ForEach(Array(guide.sections.enumerated()), id: \.offset) { _, s in
                    VStack(alignment: .leading, spacing: 4) {
                        Text(s.0).font(.oftlySubheading).foregroundStyle(Theme.ink).accessibilityAddTraits(.isHeader)
                        Text(s.1).foregroundStyle(Theme.ink)
                    }
                }
            }.padding(Theme.space).frame(maxWidth: .infinity, alignment: .leading)
        }
        .background(Theme.paper).navigationTitle(guide.title).navigationBarTitleDisplayMode(.inline)
    }
}
