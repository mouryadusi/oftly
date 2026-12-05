import SwiftUI

/// (Named Loader, not Section, so it never shadows SwiftUI.Section.) One independently loading piece of a screen (for example Home's insights). It keeps its own value, loading flag and failure, so one failed request can
/// never blank, or put an error banner over, the rest of the page.
///  - Only the NEWEST load may change the state, so a slow older answer can never overwrite a newer one.
///  - A cancelled request (the view went away, a refresh was superseded) is not a failure and shows nothing.
///  - A failed refresh keeps the last good value on screen and records the failure beside it.
///  - `retry()` really re-runs the same request.
@MainActor
final class Loader<T>: ObservableObject {
    @Published private(set) var value: T?
    @Published private(set) var loading = false
    @Published private(set) var failure: SectionFailure?
    private var generation = 0
    private let fetch: () async throws -> T
    private let name: String

    init(_ name: String, fetch: @escaping () async throws -> T) { self.name = name; self.fetch = fetch }

    var hasLoaded: Bool { value != nil }

    func load() async {
        generation += 1; let mine = generation
        loading = true
        defer { if mine == generation { loading = false } }
        do {
            let v = try await fetch()
            guard mine == generation, !Task.isCancelled else { return }
            value = v; failure = nil
        } catch {
            guard mine == generation, !Task.isCancelled, !SectionFailure.isCancellation(error) else { return }
            failure = SectionFailure(error)
        }
    }
    func retry() { Task { await load() } }
}

struct SectionFailure: Equatable {
    let message: String
    /// The connection or server is the problem (offline, asleep, starting up): the person did nothing wrong and trying again is the right answer.
    let transient: Bool
    /// The session is genuinely gone. The session layer handles signing out; the section shows nothing of its own.
    let needsSignIn: Bool

    init(_ error: Error) {
        let api = error as? APIError
        message = (error as? LocalizedError)?.errorDescription ?? "We couldn't load this. Please try again."
        transient = api?.isTransient ?? false
        if case .unauthorised? = api { needsSignIn = true } else { needsSignIn = false }
    }
    static func isCancellation(_ e: Error) -> Bool { e is CancellationError || (e as? URLError)?.code == .cancelled }
}

/// A small, in-place notice for one failed section, with a Try again button. Used instead of a page-wide error.
struct SectionNotice: View {
    let title: String; let failure: SectionFailure; let retry: () -> Void
    var body: some View {
        if failure.needsSignIn { EmptyView() }
        else {
            HStack(alignment: .top, spacing: 12) {
                Image(systemName: failure.transient ? "wifi.exclamationmark" : "exclamationmark.circle").foregroundStyle(Theme.mute).accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 4) {
                    Text(title).font(.subheadline.weight(.semibold)).foregroundStyle(Theme.ink)
                    Text(failure.message).font(.footnote).foregroundStyle(Theme.mute).fixedSize(horizontal: false, vertical: true)
                    Button("Try again", action: retry).font(.footnote.weight(.semibold)).padding(.top, 2)
                }
            }
            .padding(14).frame(maxWidth: .infinity, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: 12, style: .continuous).fill(Theme.sand))
            .accessibilityElement(children: .combine)
        }
    }
}
