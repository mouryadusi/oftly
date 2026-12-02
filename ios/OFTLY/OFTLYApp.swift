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
                    if new == .active { switch session.state { case .signedIn, .unreachable: Task { await session.bootstrap() }; default: break } }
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
        case .loading: OpeningView()
        case .unreachable(let why): UnreachableView(message: why) { Task { await session.bootstrap() } }
        case .signedOut: AuthView()
        case .needsAge: AgeView()
        case .signedIn: MainTabs()
        }
    }
}

/// Shown while the session is restored. After a few seconds it says why it is slow instead of spinning silently.
struct OpeningView: View {
    @State private var slow = false
    var body: some View {
        VStack(spacing: 12) {
            ProgressView("Opening OFTLY")
            if slow { Text("Still opening. OFTLY's server may be waking up after a quiet period; this can take up to a minute. Your wardrobe is safe.").font(.footnote).foregroundStyle(Theme.mute).multilineTextAlignment(.center).padding(.horizontal, 32) }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity).background(Theme.paper)
        .task { try? await Task.sleep(nanoseconds: 4_000_000_000); slow = true }
    }
}

/// The server could not be reached, but the person is still signed in on this device. Nothing was lost; try again.
struct UnreachableView: View {
    let message: String
    let retry: () -> Void
    var body: some View {
        VStack(spacing: 16) {
            Image(systemName: "wifi.exclamationmark").font(.largeTitle).foregroundStyle(Theme.mute).accessibilityHidden(true)
            Text("Can’t reach OFTLY right now").font(.oftlyHeading).foregroundStyle(Theme.ink)
            Text(message).foregroundStyle(Theme.mute).multilineTextAlignment(.center)
            Text("You are still signed in and your wardrobe has not been touched.").font(.footnote).foregroundStyle(Theme.mute).multilineTextAlignment(.center)
            Button("Try again", action: retry).buttonStyle(PrimaryButtonStyle())
        }
        .padding(32).frame(maxWidth: .infinity, maxHeight: .infinity).background(Theme.paper)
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
