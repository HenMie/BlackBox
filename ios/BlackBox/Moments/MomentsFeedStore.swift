import Foundation
import Networking

protocol MomentsTransporting: Sendable {
    func momentsFeed(characterId: String?, cursor: String?, limit: Int64?) async throws -> Components.Schemas.MomentFeedResponse
    func listCharacters() async throws -> [Components.Schemas.CharacterResponse]
    func likeMoment(momentId: String) async throws -> Bool
    func commentOnMoment(momentId: String, content: String, userProfileId: String) async throws -> Components.Schemas.MomentInteractionResponse
    func listMomentInteractions(momentId: String) async throws -> [Components.Schemas.MomentInteractionResponse]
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
    private let interactionDelay: Duration
    private var feedGeneration = 0
    private var interactionRevision: [String: Int] = [:]
    private var interactionRequests: [String: Int] = [:]
    private var refreshTasks: [String: Task<Void, Never>] = [:]
    private var nextCursor: String?
    private(set) var phase: Phase = .loading
    private(set) var items: [MomentCard] = []
    private(set) var isLoadingMore = false
    private(set) var isRefreshing = false
    private(set) var likingIds: Set<String> = []
    private(set) var errorMessage: String?
    private(set) var characters: [String: CharacterSummary] = [:]

    init(
        client: any MomentsTransporting,
        characterFilter: String? = nil,
        pageSize: Int64 = 20,
        interactionDelay: Duration = .seconds(6),
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.characterFilter = characterFilter
        self.pageSize = pageSize
        self.interactionDelay = interactionDelay
        self.onSessionExpired = onSessionExpired
    }

    var hasMore: Bool { nextCursor != nil }

    func load() async {
        feedGeneration &+= 1
        let generation = feedGeneration
        let revisions = interactionRevision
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
                return card
            }
            nextCursor = page.nextCursor
            errorMessage = nil
            phase = .loaded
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
        guard items.contains(where: { $0.id == card.id }), !likingIds.contains(card.id) else { return }
        likingIds.insert(card.id)
        interactionRevision[card.id, default: 0] += 1
        defer { likingIds.remove(card.id) }
        do {
            let liked = try await client.likeMoment(momentId: card.id)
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
    func submitComment(momentId: String, content: String, profileId: String?) async -> Bool {
        guard let profileId, items.contains(where: { $0.id == momentId }) else { return false }
        do {
            let created = try await client.commentOnMoment(momentId: momentId, content: content, userProfileId: profileId)
            interactionRevision[momentId, default: 0] += 1
            if let index = items.firstIndex(where: { $0.id == momentId }),
               !items[index].comments.contains(where: { $0.id == created.id }) {
                items[index].comments.append(MomentComment(created))
                items[index].commentCount += 1
            }
            scheduleInteractionRefresh(momentId: momentId)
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
            guard generation == feedGeneration, revision == interactionRevision[momentId, default: 0],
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
        for task in refreshTasks.values { task.cancel() }
        refreshTasks.removeAll()
    }

    private func scheduleInteractionRefresh(momentId: String) {
        refreshTasks[momentId]?.cancel()
        refreshTasks[momentId] = Task { [weak self, interactionDelay] in
            do { try await Task.sleep(for: interactionDelay) } catch { return }
            guard let self, !Task.isCancelled else { return }
            await self.refreshInteractions(momentId: momentId)
            self.refreshTasks[momentId] = nil
        }
    }
}
