import SwiftUI

@main
struct OFTLYApp: App {
    @StateObject private var session = Session()
    @ObservedObject private var a11y = A11yStore.shared
    @Environment(\.scenePhase) private var phase
    init() { Appearance.apply() }

    var body: some Scene {
        WindowGroup {
            RootView()
                .environmentObject(session)
                .tint(Theme.accent)
                .a11yApplied(a11y)
                .id(a11y.appliedRevision)
                .task { await session.bootstrap() }
                .onChange(of: phase) { _, new in
                    // Coming back to the foreground: confirm the session is still valid (it may have expired or been revoked).
                    if new == .active { a11y.expireIfNeeded() }
                    if new == .active, case .signedIn = session.state { Task { await session.bootstrap() } }
                    // Going to the background: nothing sensitive is written to disk, and in-memory photos are dropped.
                    if new == .background { ImageCache.shared.removeAll() }
                }
        }
    }
}

struct RootView: View {
    @EnvironmentObject var session: Session
    var body: some View {
        switch session.state {
        case .loading: ProgressView("Opening OFTLY").frame(maxWidth: .infinity, maxHeight: .infinity).background(Theme.paper)
        case .signedOut: AuthView()
        case .needsAge: AgeView()
        case .signedIn: MainTabs()
        }
    }
}

/// The same five destinations as the website's navigation: Style Me, Closet, Face-Off, Refresh, You.
struct MainTabs: View {
    @State private var tab = 0
    @State private var adding = false
    @State private var refreshToken = 0

    var body: some View {
        TabView(selection: $tab) {
            NavigationStack { TodayView(onAdd: { adding = true }).id(refreshToken) }
                .tabItem { Label("Style Me", systemImage: "sparkles") }.tag(0)
            WardrobeView().tabItem { Label("Closet", systemImage: "tshirt") }.tag(1)
            NavigationStack { FaceOffView() }.tabItem { Label("Face-Off", systemImage: "arrow.left.arrow.right") }.tag(2)
            NavigationStack { RefreshView() }.tabItem { Label("Refresh", systemImage: "arrow.triangle.2.circlepath") }.tag(3)
            NavigationStack { ProfileView() }.tabItem { Label("You", systemImage: "person") }.tag(4)
        }
        .tint(Theme.accent)
        .sheet(isPresented: $adding) { GarmentEditor { _ in refreshToken += 1 } }
    }
}
