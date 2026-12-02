import Foundation
import Security

/// Keeps a copy of the sign-in cookies in the iOS Keychain so a session survives app termination, device restart and cookie-jar flush races.
/// The server issues an opaque random session token (only its hash is stored server-side) as an HttpOnly cookie; this mirrors that cookie into the Keychain
/// (`AfterFirstUnlockThisDeviceOnly`: not in backups, not synced, readable after first unlock). No password is ever stored. Cleared on sign-out, expiry and account deletion.
enum SessionVault {
    private static let service = "com.mouryadusi.oftly.session"
    private static let account = "cookies.v1"
    static let names: Set<String> = ["oftly_session", "oftly_csrf"]

    struct Stored: Codable, Equatable {
        let name: String, value: String, domain: String, path: String
        let expires: Date?, secure: Bool
    }

    /// Mirrors the current OFTLY cookies for `base` into the Keychain. No-op when there is no unexpired session cookie.
    static func save(base: URL, from storage: HTTPCookieStorage = .shared, now: Date = Date()) {
        let kept = (storage.cookies(for: base) ?? []).filter { names.contains($0.name) && ($0.expiresDate ?? .distantFuture) > now }
        guard kept.contains(where: { $0.name == "oftly_session" }) else { return }
        let stored = kept.map { Stored(name: $0.name, value: $0.value, domain: $0.domain, path: $0.path, expires: $0.expiresDate, secure: $0.isSecure) }
        if let data = try? JSONEncoder().encode(stored) { write(data) }
    }

    /// If the cookie jar has lost the session cookie, puts the Keychain copy back. Returns true when a usable session cookie is present afterwards.
    @discardableResult
    static func restore(base: URL, into storage: HTTPCookieStorage = .shared, now: Date = Date()) -> Bool {
        if hasSession(base: base, storage: storage, now: now) { return true }
        guard let data = read(), let stored = try? JSONDecoder().decode([Stored].self, from: data) else { return false }
        let host = base.host ?? ""
        let live = stored.filter { c in
            let fresh = (c.expires ?? .distantFuture) > now
            let sameSite = c.domain == host || c.domain.hasSuffix("." + host) || host.hasSuffix("." + c.domain.trimmingCharacters(in: CharacterSet(charactersIn: ".")))
            return fresh && sameSite
        }
        guard live.contains(where: { $0.name == "oftly_session" }) else { clear(); return false }
        for c in live {
            var props: [HTTPCookiePropertyKey: Any] = [.name: c.name, .value: c.value, .domain: c.domain, .path: c.path]
            if let e = c.expires { props[.expires] = e }
            if c.secure { props[.secure] = "TRUE" }
            if c.name == "oftly_session" { props[HTTPCookiePropertyKey("HttpOnly")] = "TRUE" }
            if let cookie = HTTPCookie(properties: props) { storage.setCookie(cookie) }
        }
        return hasSession(base: base, storage: storage, now: now)
    }

    static func hasSession(base: URL, storage: HTTPCookieStorage = .shared, now: Date = Date()) -> Bool {
        (storage.cookies(for: base) ?? []).contains { $0.name == "oftly_session" && ($0.expiresDate ?? .distantFuture) > now }
    }

    static func clear() {
        SecItemDelete(query() as CFDictionary)
    }

    // MARK: Keychain primitives
    private static func query() -> [String: Any] {
        [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service, kSecAttrAccount as String: account]
    }
    private static func write(_ data: Data) {
        SecItemDelete(query() as CFDictionary)
        var q = query()
        q[kSecValueData as String] = data
        q[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        SecItemAdd(q as CFDictionary, nil)
    }
    private static func read() -> Data? {
        var q = query(); q[kSecReturnData as String] = true; q[kSecMatchLimit as String] = kSecMatchLimitOne
        var out: CFTypeRef?
        return SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess ? out as? Data : nil
    }
}
