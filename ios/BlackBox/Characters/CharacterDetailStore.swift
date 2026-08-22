import Foundation
import Networking

/// P6 伙伴主页数据层:记忆预览(3 条 + 总数,复用 MemoryListStore)+
/// 日记预览(A1,DiaryStore 取回后视图只展示前 3 条)+
/// "和 TA 聊天"入口(已有会话进会话,没有则建,F3 同款补建逻辑)。
@Observable
@MainActor
final class CharacterDetailStore {
    /// 内部可读:人格模板行进详情页时构造子 store 用(同模块)。
    let client: BlackBoxClient
    let onSessionExpired: () -> Void

    /// 主页展示的角色资料(编辑保存后更新)。
    private(set) var character: CharacterSummary
    /// 记忆区数据(三态 + disabled 由它承载)。
    let memories: MemoryListStore
    /// 日记区数据(A1 只读,三态 + diaryEnabled 由它承载)。
    let diary: DiaryStore
    private(set) var isStartingChat = false

    /// 🧩 人格模板区(A4 查看层):当前生效模板名,点行进模板详情。
    enum PersonaPhase: Equatable {
        case loading
        case loaded
        case failed
    }
    private(set) var personaPhase: PersonaPhase = .loading
    private(set) var personaTemplate: PromptTemplateSummary?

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
        self.diary = DiaryStore(
            client: client,
            characterId: character.id,
            diaryEnabled: character.diaryEnabled,
            onSessionExpired: onSessionExpired
        )
    }

    func noteEdited(_ updated: CharacterSummary) {
        character = updated
        // 模板切换可能改了直绑,刷新"人格模板"行。
        Task { await loadPersonaTemplate() }
    }

    /// 🧩 人格模板:解析当前生效模板(直绑 > 默认),失败只影响该行。
    func loadPersonaTemplate() async {
        personaPhase = .loading
        do {
            let templates = try await client.listPromptTemplates(scope: "chat").map(PromptTemplateSummary.init)
            let currentId = PromptTemplateLogic.currentTemplateID(
                promptTemplateID: character.promptTemplateId,
                templates: templates
            )
            personaTemplate = templates.first(where: { $0.id == currentId })
            personaPhase = .loaded
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            personaPhase = .failed
        }
    }

    /// 主行动:已有会话进会话;没有则 createConversation 再进。
    /// 返回 nil 表示失败(调用方 toast)。
    func openChat() async -> ChatTarget? {
        guard !isStartingChat else { return nil }
        isStartingChat = true
        defer { isStartingChat = false }
        do {
            let page = try await client.listConversations(characterId: character.id, limit: 1)
            let existing = page.items.first
            let conversationId: String
            if let existing {
                conversationId = existing.id
            } else {
                conversationId = try await client.createConversation(characterId: character.id).id
            }
            return ChatTarget(
                conversationId: conversationId,
                characterId: character.id,
                characterName: character.name,
                characterAvatarUrl: character.avatarUrl,
                messageCount: existing.map { Int($0.messageCount) }
            )
        } catch APIError.unauthenticated {
            onSessionExpired()
            return nil
        } catch {
            return nil
        }
    }
}
