import SwiftUI

/// Who is signed in. The server decides; the app only mirrors it.
@MainActor
final class Session: ObservableObject {
    enum State: Equatable { case loading, signedOut, needsAge(User), signedIn(User) }
    @Published var state: State = .loading
    @Published var notice: String?
    private let api = APIClient.shared

    init() { api.onUnauthorised = { [weak self] in self?.sessionEnded() } }

    func bootstrap() async {
        guard api.baseURL != nil else { state = .signedOut; return }
        do { apply(try await api.get("/api/auth/me")) }
        catch APIError.offline { notice = APIError.offline.errorDescription; state = .signedOut }
        catch { state = .signedOut }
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

    private func apply(_ u: User) { state = u.ageNeeded ? .needsAge(u) : .signedIn(u) }
    private func sessionEnded() { if state != .signedOut { notice = "Your session ended. Please sign in again."; clearLocal() } }
    private func clearLocal() {
        HTTPCookieStorage.shared.cookies?.forEach { HTTPCookieStorage.shared.deleteCookie($0) }
        ImageCache.shared.removeAll()
        state = .signedOut
    }
}
