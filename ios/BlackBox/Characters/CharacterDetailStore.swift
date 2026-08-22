import Foundation
import Networking

/// P6 伙伴主页数据层:记忆预览(3 条 + 总数,复用 MemoryListStore)+
/// "和 TA 聊天"入口(已有会话进会话,没有则建,F3 同款补建逻辑)。
@Observable
@MainActor
final class CharacterDetailStore {
    private let client: BlackBoxClient
    private let onSessionExpired: () -> Void

    /// 主页展示的角色资料(编辑保存后更新)。
    private(set) var character: CharacterSummary
    /// 记忆区数据(三态 + disabled 由它承载)。
    let memories: MemoryListStore
    private(set) var isStartingChat = false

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
    }

    func noteEdited(_ updated: CharacterSummary) {
        character = updated
    }

    /// 主行动:已有会话进会话;没有则 createConversation 再进。
    /// 返回 nil 表示失败(调用方 toast)。
    func openChat() async -> ChatTarget? {
        guard !isStartingChat else { return nil }
        isStartingChat = true
        defer { isStartingChat = false }
        do {
            let page = try await client.listConversations(characterId: character.id, limit: 1)
            let conversationId: String
            if let existing = page.items.first {
                conversationId = existing.id
            } else {
                conversationId = try await client.createConversation(characterId: character.id).id
            }
            return ChatTarget(
                conversationId: conversationId,
                characterId: character.id,
                characterName: character.name,
                characterAvatarUrl: character.avatarUrl
            )
        } catch APIError.unauthenticated {
            onSessionExpired()
            return nil
        } catch {
            return nil
        }
    }
}
