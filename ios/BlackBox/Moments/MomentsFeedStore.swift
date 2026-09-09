import Foundation
import Networking

protocol MomentsTransporting: Sendable {
    func momentsFeed(characterId: String?, cursor: String?, limit: Int64?) async throws -> Components.Schemas.MomentFeedResponse
    func listCharacters() async throws -> [Components.Schemas.CharacterResponse]
    func setMomentLike(momentId: String, liked: Bool) async throws -> Bool
    func commentOnMoment(momentId: String, content: String, userProfileId: String, idempotencyKey: String) async throws -> Components.Schemas.MomentInteractionResponse
    func listMomentInteractions(momentId: String) async throws -> [Components.Schemas.MomentInteractionResponse]
    func socialTask(id: String) async throws -> Components.Schemas.SocialGenerationTask
    func retrySocialTask(id: String) async throws -> Components.Schemas.SocialGenerationTask
    func moment(id: String) async throws -> Components.Schemas.MomentResponse
    func retryMomentMemorySync(momentId: String) async throws -> Components.Schemas.MomentResponse
}

extension BlackBoxClient: MomentsTransporting {}

/// Feed requests and per-card mutations keep independent revisions, so a late
/// page or interaction response cannot overwrite a newer comment or like.
@Observable
@MainActor
final class MomentsFeedStore {
    enum Phase: Equatable { case loading, loaded, failed }

    private let client: any MomentsTransporting
    private let characterFilter: String?
    private let pageSize: Int64
    private let onSessionExpired: () -> Void
    private let waitForReplyPoll: () async throws -> Void
    private var feedGeneration = 0
    private var interactionRevision: [String: Int] = [:]
    private var interactionRequests: [String: Int] = [:]
    private var replyObservations: [String: Int] = [:]
    private var memoryObservations: [String: Int] = [:]
    private var memoryRevisions: [String: Int] = [:]
    private var nextCursor: String?
    private(set) var phase: Phase = .loading
    private(set) var items: [MomentCard] = []
    private(set) var isLoadingMore = false
    private(set) var isRefreshing = false
    private(set) var likingIds: Set<String> = []
    private(set) var errorMessage: String?
    private(set) var characters: [String: CharacterSummary] = [:]
    private(set) var replyTasks: [String: Components.Schemas.SocialGenerationTask] = [:]
    private(set) var replyErrors: [String: String] = [:]
    private(set) var retryingReplyIds: Set<String> = []
    private(set) var replyObservationRevision = 0
    private(set) var memoryObservationRevision = 0
    private(set) var memoryErrors: [String: String] = [:]
    private(set) var syncingMemoryIds: Set<String> = []

    init(
        client: any MomentsTransporting,
        characterFilter: String? = nil,
        pageSize: Int64 = 20,
        waitForReplyPoll: @escaping () async throws -> Void = { try await Task.sleep(for: .seconds(2)) },
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.characterFilter = characterFilter
        self.pageSize = pageSize
        self.waitForReplyPoll = waitForReplyPoll
        self.onSessionExpired = onSessionExpired
    }

    var hasMore: Bool { nextCursor != nil }

    func load() async {
        for id in memoryObservations.keys where !syncingMemoryIds.contains(id) {
            memoryObservations[id, default: 0] += 1
        }
        feedGeneration &+= 1
        let generation = feedGeneration
        let revisions = interactionRevision
        let memoryVersions = memoryRevisions
        isRefreshing = true
        defer { if generation == feedGeneration { isRefreshing = false } }
        do {
            if characterFilter == nil {
                let roster = try await client.listCharacters()
                guard generation == feedGeneration else { return }
                characters = Dictionary(uniqueKeysWithValues: roster.map(CharacterSummary.init).map { ($0.id, $0) })
            }
            let page = try await client.momentsFeed(characterId: characterFilter, cursor: nil, limit: pageSize)
            guard generation == feedGeneration else { return }
            let current = Dictionary(uniqueKeysWithValues: items.map { ($0.id, $0) })
            items = page.moments.map { response in
                var card = MomentCard(response)
                if let existing = current[card.id], revisions[card.id] != interactionRevision[card.id] || likingIds.contains(card.id) {
                    card.userLiked = existing.userLiked
                    card.likeCount = existing.likeCount
                    card.comments = existing.comments
                    card.commentCount = existing.commentCount
                }
                if let existing = current[card.id], memoryVersions[card.id] != memoryRevisions[card.id] || syncingMemoryIds.contains(card.id) {
                    card.memorySyncStatus = existing.memorySyncStatus
                    card.memorySyncError = existing.memorySyncError
                }
                return card
            }
            nextCursor = page.nextCursor
            errorMessage = nil
            phase = .loaded
            refreshMemoryStatus()
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard generation == feedGeneration else { return }
            onSessionExpired()
        } catch {
            guard generation == feedGeneration else { return }
            errorMessage = "动态刷新失败，请重试"
            phase = items.isEmpty ? .failed : .loaded
        }
    }

    func loadMoreIfAvailable() async {
        guard phase == .loaded, hasMore, !isLoadingMore, !isRefreshing else { return }
        let generation = feedGeneration
        isLoadingMore = true
        defer { isLoadingMore = false }
        do {
            let page = try await client.momentsFeed(characterId: characterFilter, cursor: nextCursor, limit: pageSize)
            guard generation == feedGeneration else { return }
            let known = Set(items.map(\.id))
            items.append(contentsOf: page.moments.map(MomentCard.init).filter { !known.contains($0.id) })
            nextCursor = page.nextCursor
            errorMessage = nil
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard generation == feedGeneration else { return }
            onSessionExpired()
        } catch {
            guard generation == feedGeneration else { return }
            errorMessage = "更早的动态没加载出来，请重试"
        }
    }

    func toggleLike(_ card: MomentCard) async {
        guard let current = items.first(where: { $0.id == card.id }), !likingIds.contains(card.id) else { return }
        let targetLiked = !current.userLiked
        likingIds.insert(card.id)
        interactionRevision[card.id, default: 0] += 1
        defer { likingIds.remove(card.id) }
        do {
            let liked = try await client.setMomentLike(momentId: card.id, liked: targetLiked)
            interactionRevision[card.id, default: 0] += 1
            guard let index = items.firstIndex(where: { $0.id == card.id }) else { return }
            let delta = (liked ? 1 : 0) - (items[index].userLiked ? 1 : 0)
            items[index].userLiked = liked
            items[index].likeCount = max(0, items[index].likeCount + delta)
            errorMessage = nil
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            errorMessage = "点赞操作未确认，请刷新查看最新状态"
        }
    }

    @discardableResult
    func submitComment(momentId: String, content: String, profileId: String?, idempotencyKey: String) async -> Bool {
        guard let profileId, items.contains(where: { $0.id == momentId }) else { return false }
        do {
            let created = try await client.commentOnMoment(momentId: momentId, content: content, userProfileId: profileId, idempotencyKey: idempotencyKey)
            interactionRevision[momentId, default: 0] += 1
            if let index = items.firstIndex(where: { $0.id == momentId }),
               !items[index].comments.contains(where: { $0.id == created.id }) {
                items[index].comments.append(MomentComment(created))
                items[index].commentCount += 1
            }
            return true
        } catch is CancellationError {
            return false
        } catch APIError.unauthenticated {
            onSessionExpired()
            return false
        } catch {
            errorMessage = "评论未确认，请刷新查看后重试"
            return false
        }
    }

    func refreshInteractions(momentId: String) async {
        let generation = feedGeneration
        let revision = interactionRevision[momentId, default: 0]
        interactionRequests[momentId, default: 0] += 1
        let request = interactionRequests[momentId]
        do {
            let rows = try await client.listMomentInteractions(momentId: momentId)
            guard !Task.isCancelled, generation == feedGeneration, revision == interactionRevision[momentId, default: 0],
                  request == interactionRequests[momentId],
                  let index = items.firstIndex(where: { $0.id == momentId }) else { return }
            let comments = rows.filter { $0.interactionType == "comment" }.sorted { $0.createdAt < $1.createdAt }.map(MomentComment.init)
            items[index].comments = comments
            items[index].commentCount = comments.count
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard generation == feedGeneration, request == interactionRequests[momentId] else { return }
            onSessionExpired()
        } catch {
            guard generation == feedGeneration, request == interactionRequests[momentId] else { return }
            errorMessage = "互动刷新失败，请下拉重试"
        }
    }

    func cancelPendingRefreshes() {
        feedGeneration &+= 1
        isRefreshing = false
        replyObservations = replyObservations.mapValues { $0 + 1 }
        memoryObservations = memoryObservations.mapValues { $0 + 1 }
    }

    /// The visible card owns this task, so leaving the feed or backgrounding cancels polling.
    func observeReplies(momentId: String) async {
        replyObservations[momentId, default: 0] += 1
        let generation = replyObservations[momentId]
        var pending = Set(items.first(where: { $0.id == momentId })?.comments.compactMap(\.replyTaskId) ?? [])
        while !pending.isEmpty {
            for id in pending.sorted() {
                guard !Task.isCancelled, replyObservations[momentId] == generation else { return }
                do {
                    let task = try await client.socialTask(id: id)
                    guard !Task.isCancelled, replyObservations[momentId] == generation else { return }
                    replyTasks[id] = task
                    replyErrors[id] = nil
                    if task.status == .completed {
                        if !items.contains(where: { $0.id == momentId && $0.comments.contains(where: { $0.id == task.resultId }) }) {
                            await refreshInteractions(momentId: momentId)
                            guard !Task.isCancelled, replyObservations[momentId] == generation else { return }
                            if !items.contains(where: { $0.id == momentId && $0.comments.contains(where: { $0.id == task.resultId }) }) {
                                replyErrors[id] = "回复已生成，内容尚未加载，请刷新"
                            }
                        }
                        pending.remove(id)
                    } else if task.status != .queued && task.status != .running {
                        pending.remove(id)
                    }
                } catch is CancellationError {
                    return
                } catch APIError.unauthenticated {
                    guard !Task.isCancelled, replyObservations[momentId] == generation else { return }
                    onSessionExpired()
                    return
                } catch {
                    guard !Task.isCancelled, replyObservations[momentId] == generation else { return }
                    replyErrors[id] = "回复状态未刷新，请重试"
                    pending.remove(id)
                }
            }
            guard !pending.isEmpty else { return }
            do { try await waitForReplyPoll() }
            catch is CancellationError { return }
            catch {
                guard !Task.isCancelled, replyObservations[momentId] == generation else { return }
                for id in pending { replyErrors[id] = "回复状态刷新已中断，请重试" }
                return
            }
        }
    }

    func refreshReplyStatus() { replyObservationRevision &+= 1 }

    func refreshMemoryStatus() { memoryObservationRevision &+= 1 }

    private func updateMemory(_ response: Components.Schemas.MomentResponse, momentId: String) {
        guard let index = items.firstIndex(where: { $0.id == momentId }) else { return }
        items[index].memorySyncStatus = response.memorySyncStatus
        items[index].memorySyncError = response.memorySyncError
        memoryRevisions[momentId, default: 0] += 1
    }

    func observeMemory(momentId: String) async {
        guard !syncingMemoryIds.contains(momentId) else { return }
        memoryObservations[momentId, default: 0] += 1
        let generation = memoryObservations[momentId]
        while !Task.isCancelled && memoryObservations[momentId] == generation {
            do {
                let response = try await client.moment(id: momentId)
                guard !Task.isCancelled, memoryObservations[momentId] == generation else { return }
                updateMemory(response, momentId: momentId)
                memoryErrors[momentId] = nil
                guard ["pending", "processing"].contains(response.memorySyncStatus) else { return }
                try await waitForReplyPoll()
            } catch is CancellationError {
                return
            } catch APIError.unauthenticated {
                guard !Task.isCancelled, memoryObservations[momentId] == generation else { return }
                onSessionExpired()
                return
            } catch {
                guard !Task.isCancelled, memoryObservations[momentId] == generation else { return }
                memoryErrors[momentId] = "记忆状态未刷新，请重试"
                return
            }
        }
    }

    func retryMemorySync(momentId: String) async {
        guard items.contains(where: { $0.id == momentId }), !syncingMemoryIds.contains(momentId) else { return }
        memoryObservations[momentId, default: 0] += 1
        let generation = memoryObservations[momentId]
        syncingMemoryIds.insert(momentId)
        defer {
            syncingMemoryIds.remove(momentId)
            refreshMemoryStatus()
        }
        do {
            let response = try await client.retryMomentMemorySync(momentId: momentId)
            guard !Task.isCancelled, memoryObservations[momentId] == generation else { return }
            updateMemory(response, momentId: momentId)
            memoryErrors[momentId] = nil
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard !Task.isCancelled, memoryObservations[momentId] == generation else { return }
            onSessionExpired()
        } catch {
            guard !Task.isCancelled, memoryObservations[momentId] == generation else { return }
            memoryErrors[momentId] = "记忆同步重试未确认，请刷新状态"
        }
    }

    func retryReply(id: String) async {
        guard replyTasks[id]?.status == .failed, replyTasks[id]?.retryable == true,
              !retryingReplyIds.contains(id) else { return }
        retryingReplyIds.insert(id)
        for moment in items where moment.comments.contains(where: { $0.replyTaskId == id }) {
            replyObservations[moment.id, default: 0] += 1
        }
        let generation = feedGeneration
        defer { retryingReplyIds.remove(id) }
        do {
            let task = try await client.retrySocialTask(id: id)
            guard !Task.isCancelled, generation == feedGeneration else { return }
            replyTasks[id] = task
            replyErrors[id] = nil
            refreshReplyStatus()
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard !Task.isCancelled, generation == feedGeneration else { return }
            onSessionExpired()
        } catch {
            guard !Task.isCancelled, generation == feedGeneration else { return }
            replyErrors[id] = "回复重试未确认，请刷新状态"
        }
    }
}
