import SwiftUI

/// Who is signed in. The server decides; the app only mirrors it.
@MainActor
final class Session: ObservableObject {
    enum State: Equatable { case loading, signedOut, unreachable(String), needsAge(User), signedIn(User) }
    @Published var state: State = .loading
    @Published var notice: String?
    var user: User? { switch state { case .signedIn(let u), .needsAge(let u): return u; default: return nil } }
    let api = APIClient.shared

    init() { api.onUnauthorised = { [weak self] in self?.sessionEnded() } }

    /// Restores the session on launch. Only a 401 from the server means "signed out". A slow, asleep or unreachable server keeps the cookies and shows
    /// a retry screen, so a cold server never looks like a lost account.
    private var bootstrapping = false
    func bootstrap() async {
        guard !bootstrapping else { return }          // launch task and foreground event must not double-fire
        bootstrapping = true; defer { bootstrapping = false }
        guard let base = api.baseURL else { state = .signedOut; return }
        let wasSignedIn: Bool = { switch state { case .signedIn, .needsAge: return true; default: return false } }()
        if !wasSignedIn, state != .loading { state = .loading }        // a foreground refresh of a signed-in session must not tear down the screens
        // The cookie jar can lose a cookie if the app is killed right after sign-in; the Keychain copy puts it back.
        guard SessionVault.restore(base: base) else { state = .signedOut; return }     // never signed in: no network round trip needed
        do { apply(try await api.get("/api/auth/me")) }
        catch APIError.unauthorised { clearLocal() }
        catch { if !wasSignedIn { state = .unreachable(error.localizedDescription) } }       // keep the cookies; a failed check is not a sign-out
    }

    func signIn(email: String, password: String) async throws {
        apply(try await api.post("/api/auth/login", body: Credentials(email: email, password: password)))
    }

    func register(email: String, password: String, name: String, band: AgeBand) async throws {
        apply(try await api.post("/api/auth/register", body: Registration(email: email, password: password, displayName: name, ageBand: band.rawValue)))
    }

    func confirmAge(_ band: AgeBand) async throws {
        apply(try await api.post("/api/auth/age", body: AgeBody(ageBand: band.rawValue)))
    }

    func signOut() async {
        try? await api.send("POST", "/api/auth/logout")
        clearLocal()
    }

    func deleteAccount(password: String) async throws {
        try await api.send("DELETE", "/api/auth/account", body: PasswordBody(password: password))
        clearLocal()
    }

    func apply(_ u: User) {
        state = u.ageNeeded ? .needsAge(u) : .signedIn(u)
        if let base = api.baseURL { SessionVault.save(base: base) }
    }
    private func sessionEnded() {
        switch state { case .signedIn, .needsAge: break; default: return }      // a 401 while launching or signing in is not "your session ended"
        notice = "Your session ended. Please sign in again."; clearLocal()
    }
    func clearLocal() {
        DailyReminder.clearOnSignOut()
        HTTPCookieStorage.shared.cookies?.filter { SessionVault.names.contains($0.name) }.forEach { HTTPCookieStorage.shared.deleteCookie($0) }
        SessionVault.clear()
        ImageCache.shared.removeAll()
        state = .signedOut
    }
}
