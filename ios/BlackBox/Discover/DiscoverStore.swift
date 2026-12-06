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

    /// 静默刷新伙伴名册（不切换到 loading 态，避免返回发现页时闪现进度条导致布局跳动）。
    func refreshSilently() async {
        generation += 1
        let expected = generation
        do {
            let result = try await fetchCharacters()
            guard expected == generation, !Task.isCancelled else { return }
            characters = result
            phase = .loaded
            errorMessage = nil
        } catch APIError.unauthenticated {
            if expected == generation, !Task.isCancelled { onSessionExpired() }
        } catch {
            // 静默刷新失败时保留现有展示，用户仍可下拉主动重试。
        }
    }

    func invalidate() { generation += 1 }
}
