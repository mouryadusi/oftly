import SwiftUI

@main
struct OFTLYApp: App {
    @StateObject private var session = Session()
    @ObservedObject private var a11y = A11yStore.shared
    @Environment(\.scenePhase) private var phase
    init() { Appearance.apply(); SystemDiagnostics.shared.start() }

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

/// Five destinations: Home, Closet, Discover, Stylist, You. Face-Off and Refresh (the website's other tools) live in You > Tools so nothing was removed.
struct MainTabs: View {
    @State private var tab = 0
    @State private var hub = false
    @State private var adding = false
    @State private var extracting = false
    @State private var pending: AddChoice?
    @State private var refreshToken = 0

    var body: some View {
        TabView(selection: $tab) {
            NavigationStack { TodayView(onAdd: { hub = true }).id(refreshToken) }
                .tabItem { Label("Home", systemImage: tab == 0 ? "house.fill" : "house") }.tag(0)
            WardrobeView().tabItem { Label("Closet", systemImage: tab == 1 ? "tshirt.fill" : "tshirt") }.tag(1)
            NavigationStack { DiscoverView() }.tabItem { Label("Discover", systemImage: tab == 2 ? "sparkle.magnifyingglass" : "magnifyingglass") }.tag(2)
            NavigationStack { AskView(initial: "") }.tabItem { Label("Stylist", systemImage: tab == 3 ? "bubble.left.and.text.bubble.right.fill" : "bubble.left.and.text.bubble.right") }.tag(3)
            NavigationStack { ProfileView() }.tabItem { Label("You", systemImage: tab == 4 ? "person.fill" : "person") }.tag(4)
        }
        .animation(Motion.off ? nil : .easeInOut(duration: 0.2), value: tab)
        .tint(Theme.accent)
        .sheet(isPresented: $hub, onDismiss: {
            switch pending { case .photos: extracting = true; case .manual: adding = true; case nil: break }
            pending = nil
        }) { AddClothesHub { pending = $0; hub = false }.presentationDetents([.medium, .large]).presentationDragIndicator(.visible) }
        .sheet(isPresented: $adding) { GarmentEditor { _ in refreshToken += 1 } }
        .sheet(isPresented: $extracting, onDismiss: { refreshToken += 1 }) { NavigationStack { ExtractView().toolbar { ToolbarItem(placement: .confirmationAction) { Button("Done") { extracting = false } } } } }
    }
}
