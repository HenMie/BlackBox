import Foundation
import Networking

/// 动态 feed 数据层(三期):cursor 分页(newest first),`characterFilter`
/// 为 nil 时是动态 Tab 的全部伙伴混合流,传伙伴 id 时是主页的单伙伴流。
/// 混合流卡片要显示伙伴头像/名字,而 MomentResponse 只有 character_id,
/// 加载时并行拉一次角色列表建映射(失败不阻断 feed,未知伙伴防御降级)。
@Observable
@MainActor
final class MomentsFeedStore {
    enum Phase: Equatable {
        case loading
        case loaded
        case failed
    }

    private let client: BlackBoxClient
    private let characterFilter: String?
    private let pageSize: Int64
    private let onSessionExpired: () -> Void

    private(set) var phase: Phase = .loading
    private(set) var items: [MomentCard] = []
    private(set) var isLoadingMore = false
    private var nextCursor: String?
    /// characterId → 伙伴资料(卡片头像 / 名字)。
    private(set) var characters: [String: CharacterSummary] = [:]

    init(
        client: BlackBoxClient,
        characterFilter: String? = nil,
        pageSize: Int64 = 20,
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.characterFilter = characterFilter
        self.pageSize = pageSize
        self.onSessionExpired = onSessionExpired
    }

    var hasMore: Bool { nextCursor != nil }

    func load() async {
        do {
            // 名册失败不阻断 feed:卡片对未知伙伴显示"伙伴"兜底名。
            if characterFilter == nil {
                await loadCharacterRoster()
            }
            let page = try await client.momentsFeed(characterId: characterFilter, limit: pageSize)
            items = page.moments.map(MomentCard.init)
            nextCursor = page.nextCursor
            phase = .loaded
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            phase = items.isEmpty ? .failed : .loaded
        }
    }

    /// 滚到底加载下一页(最后一卡 onAppear 触发);到底 / 加载中 / 首屏未好时静默跳过。
    func loadMoreIfAvailable() async {
        guard phase == .loaded, hasMore, !isLoadingMore else { return }
        isLoadingMore = true
        defer { isLoadingMore = false }
        do {
            let page = try await client.momentsFeed(characterId: characterFilter, cursor: nextCursor, limit: pageSize)
            let known = Set(items.map(\.id))
            // cursor 翻页窗口内可能有新发布/新评论导致重复,按 id 去重。
            items.append(contentsOf: page.moments.map(MomentCard.init).filter { !known.contains($0.id) })
            nextCursor = page.nextCursor
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            // 翻页失败静默:现有内容仍在,滚动手势自然会再触发。
        }
    }

    /// 点赞 toggle:乐观翻转 + 失败回滚(信任原则:状态反馈要真实)。
    /// 服务端返回的 liked 与预期不一致(并发下极小概率)时只对齐开关,
    /// 计数以下次刷新为准。
    func toggleLike(_ card: MomentCard) async {
        guard let index = items.firstIndex(where: { $0.id == card.id }) else { return }
        let target = !items[index].userLiked
        applyLike(card.id, liked: target, delta: target ? 1 : -1)
        do {
            let liked = try await client.likeMoment(momentId: card.id)
            if liked != target {
                applyLike(card.id, liked: liked, delta: 0)
            }
        } catch APIError.unauthenticated {
            onSessionExpired()
            rollbackLike(card, at: index)
        } catch {
            rollbackLike(card, at: index)
        }
    }

    /// 发评论:落库返回的评论立即插入本地,返回是否成功(失败由调用方 toast)。
    /// TA 的回复由 worker 异步生成,延迟几秒后静默补拉互动区
    /// (与手动记忆的延迟刷新同款;失败等用户下拉刷新兜底)。
    @discardableResult
    func submitComment(momentId: String, content: String, profileId: String?) async -> Bool {
        guard let profileId,
              let index = items.firstIndex(where: { $0.id == momentId }) else { return false }
        do {
            let created = try await client.commentOnMoment(momentId: momentId, content: content, userProfileId: profileId)
            items[index].comments.append(MomentComment(created))
            items[index].commentCount += 1
            Task {
                try? await Task.sleep(for: .seconds(6))
                guard !Task.isCancelled else { return }
                await refreshInteractions(momentId: momentId)
            }
            return true
        } catch APIError.unauthenticated {
            onSessionExpired()
            return false
        } catch {
            return false
        }
    }

    /// 重拉单条动态的互动区(TA 的回复 / 他人互动落地),静默失败。
    func refreshInteractions(momentId: String) async {
        do {
            let rows = try await client.listMomentInteractions(momentId: momentId)
            guard let index = items.firstIndex(where: { $0.id == momentId }) else { return }
            let comments = rows
                .filter { $0.interactionType == "comment" }
                .sorted { $0.createdAt < $1.createdAt }
                .map(MomentComment.init)
            items[index].comments = comments
            items[index].commentCount = max(items[index].commentCount, comments.count)
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            // 静默:下拉刷新仍可取到。
        }
    }

    private func applyLike(_ id: String, liked: Bool, delta: Int) {
        guard let index = items.firstIndex(where: { $0.id == id }) else { return }
        items[index].userLiked = liked
        items[index].likeCount = max(0, items[index].likeCount + delta)
    }

    private func rollbackLike(_ original: MomentCard, at index: Int) {
        guard items.indices.contains(index), items[index].id == original.id else { return }
        items[index].userLiked = original.userLiked
        items[index].likeCount = original.likeCount
    }

    private func loadCharacterRoster() async {
        guard let roster = try? await client.listCharacters() else { return }
        characters = Dictionary(uniqueKeysWithValues: roster.map(CharacterSummary.init).map { ($0.id, $0) })
    }
}
