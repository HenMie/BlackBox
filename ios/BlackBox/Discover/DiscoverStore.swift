import Foundation
import Networking

@Observable
@MainActor
final class DiscoverStore {
    enum Phase { case loading, loaded, failed }
    private let fetchCharacters: () async throws -> [CharacterSummary]
    private let onSessionExpired: () -> Void
    private var generation = 0
    private var inFlight: (generation: Int, task: Task<Void, Never>)?
    private var inFlightIsSilent = true
    private var waiters: [UUID: CheckedContinuation<Void, Never>] = [:]
    private(set) var characters: [CharacterSummary] = []
    private(set) var phase: Phase = .loading
    private(set) var errorMessage: String?

    var canOpenHistory: Bool { phase == .loaded || !characters.isEmpty }

    init(fetchCharacters: @escaping () async throws -> [CharacterSummary], onSessionExpired: @escaping () -> Void) {
        self.fetchCharacters = fetchCharacters
        self.onSessionExpired = onSessionExpired
    }

    isolated deinit {
        inFlight?.task.cancel()
        inFlight = nil
        let pending = waiters
        waiters.removeAll()
        pending.values.forEach { $0.resume() }
    }

    func load() async {
        await runFetch(silent: false)
    }

    /// 静默刷新伙伴名册（不切换到 loading 态，避免返回发现页时闪现进度条导致布局跳动）。
    func refreshSilently() async {
        await runFetch(silent: true)
    }

    /// 页面重新出现或回到前台时的安全同步：未就绪/失败态走完整加载，已加载态走静默刷新。
    func refreshForAppear() async {
        switch phase {
        case .loaded:
            await refreshSilently()
        case .loading, .failed:
            await load()
        }
    }

    func invalidate() {
        generation += 1
        inFlight?.task.cancel()
        inFlight = nil
        resumeAllWaiters()
    }

    private func runFetch(silent: Bool) async {
        guard !Task.isCancelled else { return }

        let targetGeneration: Int
        if let active = inFlight {
            targetGeneration = active.generation
            if !silent && inFlightIsSilent {
                inFlightIsSilent = false
                if phase == .failed {
                    phase = .loading
                    errorMessage = nil
                }
            }
        } else {
            generation += 1
            let expected = generation
            targetGeneration = expected
            inFlightIsSilent = silent
            if !silent {
                phase = .loading
                errorMessage = nil
            }
            let task = Task<Void, Never> { @MainActor [weak self] in
                guard let self else { return }
                await self.executeFetch(expectedGeneration: expected)
            }
            inFlight = (expected, task)
        }

        let waiterId = UUID()
        await withTaskCancellationHandler {
            await withCheckedContinuation { continuation in
                if Task.isCancelled || self.inFlight?.generation != targetGeneration {
                    continuation.resume()
                } else {
                    self.waiters[waiterId] = continuation
                }
            }
        } onCancel: {
            Task { @MainActor [weak self] in
                self?.waiters.removeValue(forKey: waiterId)?.resume()
            }
        }
    }

    private func executeFetch(expectedGeneration expected: Int) async {
        defer {
            if expected == generation {
                inFlight = nil
                resumeAllWaiters()
            }
        }
        do {
            let result = try await fetchCharacters()
            guard expected == generation, !Task.isCancelled else { return }
            characters = result
            phase = .loaded
            errorMessage = nil
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            if expected == generation, !Task.isCancelled { onSessionExpired() }
        } catch {
            guard expected == generation, !Task.isCancelled else { return }
            if !inFlightIsSilent {
                phase = .failed
                errorMessage = "伙伴列表未能加载，请重试"
            }
        }
    }

    private func resumeAllWaiters() {
        let pending = waiters
        waiters.removeAll()
        pending.values.forEach { $0.resume() }
    }
}
