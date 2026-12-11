import Foundation
import Networking

/// P6 伙伴主页数据层：记忆预览（3 条 + 总数，复用 MemoryListStore）+
/// 日记预览（A1，DiaryPreviewStore 取回后视图只展示前 3 条）+
/// 动态预览 + 「和 TA 聊天」入口（已有对话进对话，没有则建）。
@Observable
@MainActor
final class CharacterDetailStore {
    let client: BlackBoxClient
    let onSessionExpired: () -> Void

    /// 主页展示的角色资料（编辑保存或就地开启记忆后更新）。
    private(set) var character: CharacterSummary
    /// 记忆区数据（三态 + disabled 由它承载）。
    let memories: MemoryListStore
    /// 最新三篇日记摘要，与自动生成开关无关。
    let diary: DiaryPreviewStore
    /// 动态区数据（三期）：单伙伴过滤流，主页预览只拉一小页。
    let moments: MomentsFeedStore
    private(set) var isStartingChat = false
    private(set) var isEnablingMemory = false

    init(
        character: CharacterSummary,
        client: BlackBoxClient,
        onSessionExpired: @escaping () -> Void
    ) {
        self.character = character
        self.client = client
        self.onSessionExpired = onSessionExpired
        self.memories = MemoryListStore(
            client: client,
            characterId: character.id,
            pageLimit: 3,
            onSessionExpired: onSessionExpired
        )
        self.diary = DiaryPreviewStore(
            client: client,
            characterId: character.id,
            onSessionExpired: onSessionExpired
        )
        self.moments = MomentsFeedStore(
            client: client,
            characterFilter: character.id,
            pageSize: 3,
            onSessionExpired: onSessionExpired
        )
    }

    func noteEdited(_ updated: CharacterSummary) {
        let memoryChanged = updated.memoryEnabled != character.memoryEnabled
        character = updated
        if memoryChanged {
            Task { await memories.load() }
        }
    }

    /// 就地重新开启记忆开关，并立即重载记忆预览区。
    func enableMemory() async -> CharacterSummary? {
        guard !isEnablingMemory else { return nil }
        isEnablingMemory = true
        defer { isEnablingMemory = false }
        do {
            let updated = try await client.updateCharacter(id: character.id, memoryEnabled: true)
            let summary = CharacterSummary(updated)
            character = summary
            await memories.load()
            return summary
        } catch APIError.unauthenticated {
            onSessionExpired()
            return nil
        } catch {
            return nil
        }
    }

    /// 主行动:当前身份下已有会话进会话;没有则 createConversation 绑当前身份再进(§5)。
    /// 返回 nil 表示失败(调用方 toast)。
    func openChat(profileId: String?) async -> ChatTarget? {
        guard !isStartingChat else { return nil }
        isStartingChat = true
        defer { isStartingChat = false }
        do {
            return try await chatTarget(for: profileId)
        } catch APIError.unauthenticated {
            onSessionExpired()
            return nil
        } catch {
            return nil
        }
    }

    /// 找/建(伙伴 × 身份)会话:先拉该伙伴全部会话本地过滤指定身份,
    /// 有则取最近活跃一条;无则建(绑该身份,后端幂等:同(伙伴×身份)有 active 会话返回它)。
    /// `profileId` 为 nil(身份尚未加载)时维持一期行为:取最近一条 / 建时走后端默认身份兜底。
    func chatTarget(for profileId: String?) async throws -> ChatTarget {
        let conversation: Components.Schemas.ConversationResponse
        let existing: Components.Schemas.ConversationResponse?
        if let profileId {
            let all = try await fetchAllConversations()
            existing = all
                .filter { $0.userProfileId == profileId }
                .max(by: { $0.updatedAt < $1.updatedAt })
        } else {
            existing = try await client.listConversations(characterId: character.id, limit: 1).items.first
        }
        if let existing {
            conversation = existing
        } else {
            conversation = try await client.createConversation(characterId: character.id, userProfileId: profileId)
        }
        return ChatTarget(
            conversationId: conversation.id,
            characterId: character.id,
            characterName: character.name,
            characterAvatarUrl: character.avatarUrl,
            conversationTitle: conversation.title,
            messageCount: Int(conversation.messageCount)
        )
    }

    /// 拉该伙伴全部会话(游标分页,封顶 10 页防御,与会话列表同款)。
    private func fetchAllConversations() async throws -> [Components.Schemas.ConversationResponse] {
        var all: [Components.Schemas.ConversationResponse] = []
        var cursor: String?
        for _ in 0 ..< 10 {
            let page = try await client.listConversations(characterId: character.id, cursor: cursor, limit: 50)
            all.append(contentsOf: page.items)
            guard page.hasMore, let next = page.nextCursor else { break }
            cursor = next
        }
        return all
    }
}
