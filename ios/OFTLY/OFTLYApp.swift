import SwiftUI

@main
struct OFTLYApp: App {
    @StateObject private var session = Session()
    @Environment(\.scenePhase) private var phase

    var body: some Scene {
        WindowGroup {
            RootView()
                .environmentObject(session)
                .task { await session.bootstrap() }
                .onChange(of: phase) { _, new in
                    // Coming back to the foreground: confirm the session is still valid (it may have expired or been revoked).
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
        case .loading: ProgressView("Opening OFTLY").frame(maxWidth: .infinity, maxHeight: .infinity)
        case .signedOut: AuthView()
        case .needsAge: AgeView()
        case .signedIn: MainTabs()
        }
    }
}

struct MainTabs: View {
    @State private var tab = 0
    var body: some View {
        TabView(selection: $tab) {
            HomeView(open: { tab = $0 }).tabItem { Label("Home", systemImage: "house") }.tag(0)
            WardrobeView().tabItem { Label("Wardrobe", systemImage: "tshirt") }.tag(1)
            LooksView().tabItem { Label("Style me", systemImage: "sparkles") }.tag(2)
            DiaryView().tabItem { Label("Diary", systemImage: "calendar") }.tag(3)
            YouView().tabItem { Label("You", systemImage: "person") }.tag(4)
        }.tint(Theme.ink)
    }
}

/// Style memory and settings share one tab so the tab bar stays at five items.
struct YouView: View {
    @State private var page = 0
    var body: some View {
        VStack(spacing: 0) {
            Picker("Section", selection: $page) { Text("Style memory").tag(0); Text("Settings").tag(1) }
                .pickerStyle(.segmented).padding(.horizontal, Theme.space).padding(.top, 8)
            if page == 0 { MemoryView() } else { SettingsView() }
        }.background(Theme.paper)
    }
}
