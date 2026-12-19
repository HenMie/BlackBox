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
    func deleteMoment(momentId: String) async throws
    func deleteMomentInteraction(momentId: String, interactionId: String) async throws
}

extension MomentsTransporting {
    func deleteMoment(momentId: String) async throws {}
    func deleteMomentInteraction(momentId: String, interactionId: String) async throws {}
}

extension BlackBoxClient: MomentsTransporting {}

/// Feed requests and per-card mutations keep independent revisions, so a late
/// page or interaction response cannot overwrite a newer comment or like.
@Observable
@MainActor
final class MomentsFeedStore {
    enum Phase: Equatable { case loading, loaded, failed }

    private let client: any MomentsTransporting
    let characterFilter: String?
    /// 混合流下的可选伙伴筛选芯片（nil = 全部伙伴）。
    private(set) var activeCharacterFilter: String?
    private let loadsCharacterRoster: Bool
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
    private(set) var errorRevision = 0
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
        loadsCharacterRoster: Bool? = nil,
        pageSize: Int64 = 20,
        waitForReplyPoll: @escaping () async throws -> Void = { try await Task.sleep(for: .seconds(2)) },
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.characterFilter = characterFilter
        self.activeCharacterFilter = characterFilter
        self.loadsCharacterRoster = loadsCharacterRoster ?? (characterFilter == nil)
        self.pageSize = pageSize
        self.waitForReplyPoll = waitForReplyPoll
        self.onSessionExpired = onSessionExpired
    }

    var hasMore: Bool { nextCursor != nil }

    func selectPartnerFilter(_ partnerId: String?) async {
        guard characterFilter == nil, activeCharacterFilter != partnerId else { return }
        activeCharacterFilter = partnerId
        nextCursor = nil
        await load()
    }

    func prependCreatedMoment(_ response: Components.Schemas.MomentResponse) {
        let card = MomentCard(response)
        if let filter = activeCharacterFilter, filter.lowercased() != card.characterId.lowercased() {
            return
        }
        items.removeAll { $0.id.lowercased() == card.id.lowercased() }
        items.insert(card, at: 0)
        phase = .loaded
    }

    func ensureHighlightedMomentLoaded(id rawId: String) async {
        let target = rawId.lowercased()
        guard !items.contains(where: { $0.id.lowercased() == target }) else { return }
        let generation = feedGeneration
        do {
            let response = try await client.moment(id: rawId)
            guard generation == feedGeneration else { return }
            guard !items.contains(where: { $0.id.lowercased() == response.id.lowercased() }) else { return }
            items.insert(MomentCard(response), at: 0)
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard generation == feedGeneration else { return }
            onSessionExpired()
        } catch {
            // Keep feed visible if the deep-linked moment no longer exists.
        }
    }

    @discardableResult
    func deleteMoment(id: String) async -> Bool {
        guard items.contains(where: { $0.id == id }) else { return false }
        let generation = feedGeneration
        do {
            try await client.deleteMoment(momentId: id)
            guard generation == feedGeneration else { return true }
            items.removeAll { $0.id == id }
            return true
        } catch is CancellationError {
            return false
        } catch APIError.unauthenticated {
            guard generation == feedGeneration else { return false }
            onSessionExpired()
            return false
        } catch {
            guard generation == feedGeneration else { return false }
            reportError("动态没删掉，稍后再试")
            return false
        }
    }

    @discardableResult
    func deleteComment(momentId: String, commentId: String) async -> Bool {
        guard let index = items.firstIndex(where: { $0.id == momentId }),
              items[index].comments.contains(where: { $0.id == commentId }) else {
            return false
        }
        let generation = feedGeneration
        do {
            try await client.deleteMomentInteraction(momentId: momentId, interactionId: commentId)
            guard generation == feedGeneration else { return true }
            interactionRevision[momentId, default: 0] += 1
            replyObservations[momentId, default: 0] += 1
            if let currentIndex = items.firstIndex(where: { $0.id == momentId }) {
                let removedReplyTasks = items[currentIndex].comments
                    .filter { $0.id == commentId }
                    .compactMap(\.replyTaskId)
                for taskId in removedReplyTasks {
                    replyTasks.removeValue(forKey: taskId)
                    replyErrors.removeValue(forKey: taskId)
                }
                let before = items[currentIndex].comments.count
                items[currentIndex].comments.removeAll { $0.id == commentId }
                if items[currentIndex].comments.count < before {
                    items[currentIndex].commentCount = max(0, items[currentIndex].commentCount - 1)
                }
            }
            return true
        } catch is CancellationError {
            return false
        } catch APIError.unauthenticated {
            guard generation == feedGeneration else { return false }
            onSessionExpired()
            return false
        } catch {
            guard generation == feedGeneration else { return false }
            reportError("评论没删掉，稍后再试")
            return false
        }
    }

    func updateCharacter(_ summary: CharacterSummary) {
        characters[summary.id] = summary
    }

    private func reportError(_ message: String) {
        errorMessage = message
        errorRevision &+= 1
    }

    func load() async {
        for id in memoryObservations.keys where !syncingMemoryIds.contains(id) {
            memoryObservations[id, default: 0] += 1
        }
        feedGeneration &+= 1
        let generation = feedGeneration
        let revisions = interactionRevision
        let memoryVersions = memoryRevisions
        isRefreshing = true
        isLoadingMore = false
        defer { if generation == feedGeneration { isRefreshing = false } }
        do {
            if loadsCharacterRoster {
                let roster = try await client.listCharacters()
                guard generation == feedGeneration else { return }
                characters = Dictionary(uniqueKeysWithValues: roster.map(CharacterSummary.init).map { ($0.id, $0) })
            }
            let page = try await client.momentsFeed(characterId: activeCharacterFilter, cursor: nil, limit: pageSize)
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
            reportError("动态刷新失败，请重试")
            phase = items.isEmpty ? .failed : .loaded
        }
    }

    func loadMoreIfAvailable() async {
        guard phase == .loaded, hasMore, !isLoadingMore, !isRefreshing else { return }
        let generation = feedGeneration
        isLoadingMore = true
        defer {
            if generation == feedGeneration {
                isLoadingMore = false
            }
        }
        do {
            let page = try await client.momentsFeed(characterId: activeCharacterFilter, cursor: nextCursor, limit: pageSize)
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
            reportError("更早的动态没加载出来，请重试")
        }
    }

    func toggleLike(_ card: MomentCard) async {
        guard let index = items.firstIndex(where: { $0.id == card.id }), !likingIds.contains(card.id) else { return }
        let previousLiked = items[index].userLiked
        let previousCount = items[index].likeCount
        let targetLiked = !previousLiked
        // 乐观更新点赞态，让轻触反馈即刻生效；接口失败时回滚并轻提示。
        items[index].userLiked = targetLiked
        items[index].likeCount = max(0, previousCount + (targetLiked ? 1 : -1))
        likingIds.insert(card.id)
        interactionRevision[card.id, default: 0] += 1
        defer { likingIds.remove(card.id) }
        do {
            let liked = try await client.setMomentLike(momentId: card.id, liked: targetLiked)
            interactionRevision[card.id, default: 0] += 1
            guard let currentIndex = items.firstIndex(where: { $0.id == card.id }) else { return }
            let delta = (liked ? 1 : 0) - (items[currentIndex].userLiked ? 1 : 0)
            items[currentIndex].userLiked = liked
            items[currentIndex].likeCount = max(0, items[currentIndex].likeCount + delta)
            errorMessage = nil
        } catch is CancellationError {
            revertLike(momentId: card.id, liked: previousLiked, count: previousCount)
            return
        } catch APIError.unauthenticated {
            revertLike(momentId: card.id, liked: previousLiked, count: previousCount)
            onSessionExpired()
        } catch {
            revertLike(momentId: card.id, liked: previousLiked, count: previousCount)
            reportError("点赞没同步上，下拉刷新试试")
        }
    }

    private func revertLike(momentId: String, liked: Bool, count: Int) {
        guard let currentIndex = items.firstIndex(where: { $0.id == momentId }) else { return }
        items[currentIndex].userLiked = liked
        items[currentIndex].likeCount = count
        interactionRevision[momentId, default: 0] += 1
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
            reportError("评论发送状态未确认，下拉刷新看看")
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
            reportError("互动刷新失败，请下拉重试")
        }
    }

    func cancelPendingRefreshes() {
        feedGeneration &+= 1
        isRefreshing = false
        isLoadingMore = false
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
                                replyErrors[id] = "TA 回复了，下拉刷新查看"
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
                    replyErrors[id] = "回复状态没刷出来，点按重试"
                    pending.remove(id)
                }
            }
            guard !pending.isEmpty else { return }
            do { try await waitForReplyPoll() }
            catch is CancellationError { return }
            catch {
                guard !Task.isCancelled, replyObservations[momentId] == generation else { return }
                for id in pending { replyErrors[id] = "回复状态刷新中断了，点按重试" }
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
        if let existing = items.first(where: { $0.id == momentId }),
           existing.memorySyncStatus == "completed",
           existing.memorySyncError == nil,
           memoryErrors[momentId] == nil {
            return
        }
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
                memoryErrors[momentId] = "记忆状态没刷出来，点按重试"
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
            memoryErrors[momentId] = "记忆同步还没确认，稍后刷新看看"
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
            replyErrors[id] = "重试还没确认，稍后刷新看看"
        }
    }
}
