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
    /// 动态区数据(三期):单伙伴过滤流,主页预览只拉一小页。
    let moments: MomentsFeedStore
    private(set) var isStartingChat = false
    /// 「让 TA 发条动态」进行中(同步 LLM 生成,可持续数秒到数十秒)。
    private(set) var isGeneratingMoment = false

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
        self.moments = MomentsFeedStore(
            client: client,
            characterFilter: character.id,
            pageSize: 3,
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

    /// 「让 TA 发条动态」(手动催更,三期):同步生成 + 发布,成功后刷新
    /// 主页动态预览。返回是否成功(失败由调用方 toast)。
    @discardableResult
    func generateMoment() async -> Bool {
        guard !isGeneratingMoment else { return false }
        isGeneratingMoment = true
        defer { isGeneratingMoment = false }
        do {
            _ = try await client.generateMoment(characterId: character.id, triggerType: "manual")
            await moments.load()
            return true
        } catch APIError.unauthenticated {
            onSessionExpired()
            return false
        } catch {
            return false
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
