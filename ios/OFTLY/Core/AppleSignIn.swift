import AuthenticationServices
import CryptoKit
import SwiftUI

/// Sign in with Apple (native). The server issues a one-time nonce; the phone gives Apple its SHA-256, Apple puts that in the identity token, and the server
/// verifies the token's signature, audience and nonce. No secret is stored in the app. See docs/APPLE_SIGN_IN.md.
enum AppleNonce {
    static func sha256Hex(_ s: String) -> String { SHA256.hash(data: Data(s.utf8)).map { String(format: "%02x", $0) }.joined() }
}

struct AuthConfig: Decodable { let appleSignin: Bool?; let inviteRequired: Bool? }
struct AppleNonceResponse: Decodable { let nonce: String }
struct AppleBody: Encodable { let identityToken: String; let nonce: String; let firstName: String }
struct AppleProofBody: Encodable { let identityToken: String; let nonce: String }

struct AppleCredentialResult: Equatable { let identityToken: String; let givenName: String }

enum AppleSignInError: LocalizedError {
    case cancelled, noToken
    var errorDescription: String? {
        switch self {
        case .cancelled: return nil
        case .noToken: return "Apple did not return a sign-in token. Please try again."
        }
    }
}

enum AppleCredentialReader {
    /// Turns Apple's result into a token + given name. A cancelled sheet is not an error worth showing.
    static func read(_ result: Result<ASAuthorization, Error>) throws -> AppleCredentialResult {
        switch result {
        case .failure(let e):
            if (e as? ASAuthorizationError)?.code == .canceled { throw AppleSignInError.cancelled }
            throw e
        case .success(let auth):
            guard let c = auth.credential as? ASAuthorizationAppleIDCredential, let data = c.identityToken, let token = String(data: data, encoding: .utf8), !token.isEmpty
            else { throw AppleSignInError.noToken }
            return AppleCredentialResult(identityToken: token, givenName: c.fullName?.givenName ?? "")
        }
    }
}

extension Session {
    func appleNonce() async throws -> String { let r: AppleNonceResponse = try await api.get("/api/auth/apple/nonce"); return r.nonce }
    func authConfig() async -> AuthConfig? { let r: AuthConfig? = try? await api.get("/api/auth/config"); return r }

    func signInWithApple(token: String, nonce: String, firstName: String) async throws {
        apply(try await api.post("/api/auth/apple", body: AppleBody(identityToken: token, nonce: nonce, firstName: firstName)))
    }
    func deleteAccountWithApple(token: String, nonce: String) async throws {
        try await api.send("POST", "/api/auth/apple/delete-account", body: AppleProofBody(identityToken: token, nonce: nonce))
        clearLocal()
    }
}

/// "Continue with Apple" under the email form. It is only shown when the server says Sign in with Apple is on (and no invite code is needed, because
/// the Apple sheet has no place to type one). New accounts need a first name: Apple only reports it the first time, so if it is missing we ask.
struct AppleSignInSection: View {
    @EnvironmentObject var session: Session
    @State private var enabled = false
    @State private var nonce: String?
    @State private var pending: (token: String, nonce: String)?
    @State private var askName = false
    @State private var first = ""
    @State private var busy = false
    @State private var error: String?

    var body: some View {
        Group {
            if enabled {
                VStack(spacing: 8) {
                    SignInWithAppleButton(.continue, onRequest: { req in
                        req.requestedScopes = [.fullName, .email]
                        if let nonce { req.nonce = AppleNonce.sha256Hex(nonce) }
                    }, onCompletion: { result in Task { await handle(result) } })
                        .signInWithAppleButtonStyle(.black).frame(height: 50)
                        .disabled(nonce == nil || busy).opacity(nonce == nil ? 0.5 : 1)
                    if let error { Text(error).font(.footnote).foregroundStyle(Theme.danger).frame(maxWidth: .infinity, alignment: .leading).accessibilityLabel("Problem: \(error)") }
                }
            }
        }
        .task { await load() }
        .alert("Your first name", isPresented: $askName) {
            TextField("First name", text: $first).textContentType(.givenName)
            Button("Continue") { if let p = pending { Task { await submit(p.token, p.nonce, AuthValidation.cleanName(first)) } } }
            Button("Cancel", role: .cancel) { pending = nil; Task { await refreshNonce() } }
        } message: { Text("OFTLY uses it to greet you. Apple only shares it the first time.") }
    }

    private func load() async {
        guard let cfg = await session.authConfig(), cfg.appleSignin == true, cfg.inviteRequired != true else { return }
        enabled = true; await refreshNonce()
    }
    private func refreshNonce() async { nonce = try? await session.appleNonce() }

    private func handle(_ result: Result<ASAuthorization, Error>) async {
        guard let used = nonce else { return }
        do {
            let c = try AppleCredentialReader.read(result)
            first = c.givenName
            await submit(c.identityToken, used, c.givenName)
        } catch AppleSignInError.cancelled { await refreshNonce() }
        catch { self.error = (error as? LocalizedError)?.errorDescription ?? "Apple sign-in did not complete."; await refreshNonce() }
    }

    private func submit(_ token: String, _ used: String, _ name: String) async {
        busy = true; error = nil; defer { busy = false }
        do { try await session.signInWithApple(token: token, nonce: used, firstName: name) }
        catch APIError.server(let status, _) where status == 428 {          // first name needed: keep the SAME token + nonce (the server did not consume it)
            pending = (token, used); askName = true; return
        } catch { self.error = (error as? LocalizedError)?.errorDescription ?? "Apple sign-in did not complete."; await refreshNonce() }
    }
}

/// Account deletion for someone who signs in with Apple: Apple confirms it is really them, no password involved.
struct AppleDeleteSheet: View {
    @EnvironmentObject var session: Session
    @Environment(\.dismiss) private var dismiss
    var usePassword: () -> Void
    @State private var nonce: String?
    @State private var error: String?
    var body: some View {
        NavigationStack {
            VStack(alignment: .leading, spacing: 16) {
                Text("Delete your account").font(.oftlyHeading).foregroundStyle(Theme.ink)
                Text("Confirm with Apple to remove your wardrobe, photos, outfits and sign-in from OFTLY straight away. This can't be undone.").foregroundStyle(Theme.mute)
                SignInWithAppleButton(.continue, onRequest: { req in
                    req.requestedScopes = []
                    if let nonce { req.nonce = AppleNonce.sha256Hex(nonce) }
                }, onCompletion: { result in Task { await handle(result) } })
                    .signInWithAppleButtonStyle(.black).frame(height: 50).disabled(nonce == nil)
                if let error { Text(error).font(.footnote).foregroundStyle(Theme.danger) }
                Button("I have a password instead") { dismiss(); usePassword() }.buttonStyle(GhostButtonStyle())
                Spacer()
            }
            .padding(20).background(Theme.paper)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } } }
        }
        .task { nonce = try? await session.appleNonce() }
    }
    private func handle(_ result: Result<ASAuthorization, Error>) async {
        guard let used = nonce else { return }
        do {
            let c = try AppleCredentialReader.read(result)
            try await session.deleteAccountWithApple(token: c.identityToken, nonce: used)
        } catch AppleSignInError.cancelled { nonce = try? await session.appleNonce() }
        catch { self.error = (error as? LocalizedError)?.errorDescription ?? "Could not confirm with Apple."; nonce = try? await session.appleNonce() }
    }
}
