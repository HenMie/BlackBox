import Foundation
import Networking

@Observable
@MainActor
final class DiscoverStore {
    enum Phase { case loading, loaded, failed }
    private let fetchCharacters: () async throws -> [CharacterSummary]
    private let onSessionExpired: () -> Void
    private var generation = 0
    private(set) var characters: [CharacterSummary] = []
    private(set) var phase: Phase = .loading
    private(set) var errorMessage: String?

    var canOpenHistory: Bool { phase == .loaded || !characters.isEmpty }

    init(fetchCharacters: @escaping () async throws -> [CharacterSummary], onSessionExpired: @escaping () -> Void) {
        self.fetchCharacters = fetchCharacters
        self.onSessionExpired = onSessionExpired
    }

    func load() async {
        generation += 1
        let expected = generation
        phase = .loading
        errorMessage = nil
        do {
            let result = try await fetchCharacters()
            guard expected == generation, !Task.isCancelled else { return }
            characters = result
            phase = .loaded
        } catch APIError.unauthenticated {
            if expected == generation, !Task.isCancelled { onSessionExpired() }
        } catch {
            guard expected == generation, !Task.isCancelled else { return }
            phase = .failed
            errorMessage = "伙伴列表未能加载，请重试"
        }
    }

    func invalidate() { generation += 1 }
}
