import Foundation
import SwiftData
import Networking
import Persistence
import DesignSystem

/// P3 会话列表数据层:网络为先,成功写 SwiftData 缓存;失败 / 离线读缓存。
/// 置顶与已读标记本地存储(ConversationPinStore / ConversationReadMarkStore)。
/// 身份体系:拉全量后按当前身份过滤,同伙伴防御性聚合取最近活跃一条(§4)。
@Observable
@MainActor
final class ConversationListStore {
    enum Phase: Equatable {
        /// 首屏加载中且无缓存(骨架列表)。
        case loading
        case loaded
        /// 加载失败且无任何缓存可显示。
        case failed
    }

    struct Item: Identifiable, Equatable {
        let id: String // conversation id
        let characterId: String
        let characterName: String
        let characterAvatarUrl: String?
        /// 会话绑定身份(身份过滤 / 调试追溯用;列表行不展示身份徽章,§4)。
        let userProfileId: String
        let userProfileName: String
        let title: String?
        let lastMessage: String?
        let updatedAt: Date
        let messageCount: Int
        let pinnedAt: Date?
        let unreadCount: Int
        /// 流式中标记(呼吸圆点),由聊天页经 `setStreaming` 写入。
        let isStreaming: Bool

        var isPinned: Bool { pinnedAt != nil }
        /// 展示名:角色名优先,其次会话标题。
        var displayName: String { characterName.isEmpty ? (title ?? "伙伴") : characterName }
    }

    private let client: BlackBoxClient
    private let container: ModelContainer?
    private let identity: IdentityStore
    private let onSessionExpired: () -> Void
    private let pins: ConversationPinStore
    private let readMarks: ConversationReadMarkStore

    private(set) var phase: Phase = .loading
    private(set) var items: [Item] = []
    /// 有伙伴但当前身份无会话 → 新身份空态(§4);完全没有伙伴才走"创建第一个伙伴"。
    private(set) var hasCharacters = false
    /// 正在展示缓存而刷新失败:顶部一行"内容可能不是最新"(P3 错误态)。
    private(set) var isShowingStaleCache = false
    var toast: BBToastMessage?

    /// 最近一次拼装源(网络 / 缓存快照):身份切换后本地重过滤,不必等网络。
    private var sourceConversations: [ConversationSnapshot] = []
    private var sourceCharacters: [CharacterSnapshot] = []

    /// 流式中的会话 id 集合(由聊天页 SSE 状态写入,驱动列表呼吸圆点)。
    var streamingConversationIds: Set<String> = []

    init(
        client: BlackBoxClient,
        container: ModelContainer?,
        identity: IdentityStore,
        pins: ConversationPinStore,
        readMarks: ConversationReadMarkStore,
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.container = container
        self.identity = identity
        self.pins = pins
        self.readMarks = readMarks
        self.onSessionExpired = onSessionExpired
    }

    /// 进入页面:先展示缓存(离线打开不阻断,P3 边界),再做网络刷新。
    func load() async {
        if items.isEmpty {
            loadFromCache()
            if items.isEmpty { phase = .loading }
        }
        await refreshFromNetwork()
    }

    /// 下拉刷新。
    func refresh() async {
        await refreshFromNetwork()
    }

    /// 身份切换:先用内存源按新身份重过滤(立即响应),再网络刷新。
    func identityDidChange() async {
        assemble(conversations: sourceConversations, characters: sourceCharacters)
        await refreshFromNetwork()
    }

    func togglePin(_ item: Item) {
        pins.toggle(item.id)
        reassembleFromCache()
    }

    func markRead(_ item: Item) {
        readMarks.markRead(conversationId: item.id, messageCount: item.messageCount)
        reassembleFromCache()
    }

    /// 进入会话即已读(聊天页 onAppear 调用)。
    func markRead(conversationId: String) {
        guard let item = items.first(where: { $0.id == conversationId }) else { return }
        markRead(item)
    }

    /// 聊天页按实际消息总数标已读(比列表缓存的 messageCount 更新)。
    func markRead(conversationId: String, messageCount: Int) {
        readMarks.markRead(conversationId: conversationId, messageCount: messageCount)
        reassembleFromCache()
    }

    /// 聊天页流式状态写入(P4 → P3 呼吸圆点)。
    func setStreaming(_ conversationId: String, _ streaming: Bool) {
        let changed = streaming
            ? streamingConversationIds.insert(conversationId).inserted
            : streamingConversationIds.remove(conversationId) != nil
        if changed { reassembleFromCache() }
    }

    /// 删除会话(P3 二次确认后的执行):成功后本地缓存 / 置顶 / 已读一并清掉。
    func delete(_ item: Item) async {
        do {
            try await client.deleteConversation(id: item.id)
            pins.remove(item.id)
            readMarks.remove(item.id)
            deleteCachedConversation(id: item.id)
            items.removeAll { $0.id == item.id }
            toast = BBToastMessage("已删除")
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            toast = BBToastMessage("没删掉，稍后再试", isError: true)
        }
    }

    // MARK: - Network

    private func refreshFromNetwork() async {
        do {
            async let conversationsTask = fetchAllConversations()
            async let charactersTask = client.listCharacters()
            let (conversations, characters) = try await (conversationsTask, charactersTask)
            writeCache(conversations: conversations, characters: characters)
            hasCharacters = !characters.isEmpty
            assemble(conversations: conversations.map(ConversationSnapshot.init), characters: characters.map(CharacterSnapshot.init))
            phase = .loaded
            isShowingStaleCache = false
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            // 失败:有缓存则保留缓存 + 顶部灰褐一行;无缓存才进失败态(P3 错误态,不弹窗)。
            if items.isEmpty { loadFromCache() }
            isShowingStaleCache = !items.isEmpty
            phase = items.isEmpty ? .failed : .loaded
        }
    }

    /// 拉全量会话(游标分页,封顶 10 页防御)。
    private func fetchAllConversations() async throws -> [Components.Schemas.ConversationResponse] {
        var all: [Components.Schemas.ConversationResponse] = []
        var cursor: String?
        for _ in 0 ..< 10 {
            let page = try await client.listConversations(cursor: cursor, limit: 50)
            all.append(contentsOf: page.items)
            guard page.hasMore, let next = page.nextCursor else { break }
            cursor = next
        }
        return all
    }

    // MARK: - Cache

    private func loadFromCache() {
        guard let container else { return }
        let context = ModelContext(container)
        let conversations = (try? context.fetch(FetchDescriptor<CachedConversation>())) ?? []
        let characters = (try? context.fetch(FetchDescriptor<CachedCharacter>())) ?? []
        hasCharacters = !characters.isEmpty
        assemble(conversations: conversations.map(ConversationSnapshot.init), characters: characters.map(CharacterSnapshot.init))
        if !conversations.isEmpty { phase = .loaded }
    }

    private func reassembleFromCache() {
        // 置顶 / 已读变化只需重排,源数据以当前 items 为准重算排序。
        items = Self.sorted(items.map { item in
            Item(
                id: item.id,
                characterId: item.characterId,
                characterName: item.characterName,
                characterAvatarUrl: item.characterAvatarUrl,
                userProfileId: item.userProfileId,
                userProfileName: item.userProfileName,
                title: item.title,
                lastMessage: item.lastMessage,
                updatedAt: item.updatedAt,
                messageCount: item.messageCount,
                pinnedAt: pins.pinnedAt[item.id],
                unreadCount: readMarks.unreadCount(conversationId: item.id, messageCount: item.messageCount),
                isStreaming: streamingConversationIds.contains(item.id)
            )
        })
    }

    private func writeCache(
        conversations: [Components.Schemas.ConversationResponse],
        characters: [Components.Schemas.CharacterResponse]
    ) {
        guard let container else { return }
        let context = ModelContext(container)

        let cachedCharacters = (try? context.fetch(FetchDescriptor<CachedCharacter>())) ?? []
        var characterById = Dictionary(uniqueKeysWithValues: cachedCharacters.map { ($0.id, $0) })
        let liveCharacterIds = Set(characters.map(\.id))
        for character in characters {
            if let existing = characterById[character.id] {
                existing.name = character.name
                existing.avatarUrl = character.avatarUrl
                existing.isDefault = character.isDefault
                existing.memoryEnabled = character.memoryEnabled
                existing.createdAt = character.createdAt
                existing.updatedAt = character.updatedAt
            } else {
                let fresh = CachedCharacter(
                    id: character.id,
                    name: character.name,
                    avatarUrl: character.avatarUrl,
                    isDefault: character.isDefault,
                    memoryEnabled: character.memoryEnabled,
                    createdAt: character.createdAt,
                    updatedAt: character.updatedAt
                )
                context.insert(fresh)
                characterById[character.id] = fresh
            }
        }
        for stale in cachedCharacters where !liveCharacterIds.contains(stale.id) {
            context.delete(stale)
        }

        let cachedConversations = (try? context.fetch(FetchDescriptor<CachedConversation>())) ?? []
        let conversationById = Dictionary(uniqueKeysWithValues: cachedConversations.map { ($0.id, $0) })
        let liveConversationIds = Set(conversations.map(\.id))
        for conversation in conversations {
            if let existing = conversationById[conversation.id] {
                existing.apply(conversation)
            } else {
                context.insert(CachedConversation(conversation))
            }
        }
        for stale in cachedConversations where !liveConversationIds.contains(stale.id) {
            context.delete(stale)
        }

        try? context.save()
    }

    private func deleteCachedConversation(id: String) {
        guard let container,
              let context = Optional(ModelContext(container)),
              let cached = try? context.fetch(FetchDescriptor<CachedConversation>(
                  predicate: #Predicate { $0.id == id }
              )) else { return }
        cached.forEach(context.delete)
        try? context.save()
    }

    // MARK: - Assembly

    /// 值快照:网络 / SwiftData 两种来源统一成快照再拼装,排序逻辑只有一份。
    private struct ConversationSnapshot {
        let id: String
        let characterId: String
        let userProfileId: String
        let userProfileName: String
        let title: String?
        let lastMessage: String?
        let messageCount: Int
        let updatedAt: Date

        init(_ response: Components.Schemas.ConversationResponse) {
            id = response.id
            characterId = response.characterId
            userProfileId = response.userProfileId
            userProfileName = response.userProfileName
            title = response.title
            lastMessage = response.lastMessageContent
            messageCount = Int(response.messageCount)
            updatedAt = response.updatedAt
        }

        init(_ cached: CachedConversation) {
            id = cached.id
            characterId = cached.characterId
            userProfileId = cached.userProfileId
            userProfileName = cached.userProfileName
            title = cached.title
            lastMessage = cached.lastMessageContent
            messageCount = cached.messageCount
            updatedAt = cached.updatedAt
        }
    }

    private struct CharacterSnapshot {
        let id: String
        let name: String
        let avatarUrl: String?

        init(_ response: Components.Schemas.CharacterResponse) {
            id = response.id
            name = response.name
            avatarUrl = response.avatarUrl
        }

        init(_ cached: CachedCharacter) {
            id = cached.id
            name = cached.name
            avatarUrl = cached.avatarUrl
        }
    }

    private func assemble(conversations: [ConversationSnapshot], characters: [CharacterSnapshot]) {
        sourceConversations = conversations
        sourceCharacters = characters
        let characterById = Dictionary(uniqueKeysWithValues: characters.map { ($0.id, $0) })
        items = Self.sorted(Self.filteredForCurrentIdentity(conversations, profileId: identity.current?.id).map { conversation in
            let character = characterById[conversation.characterId]
            return Item(
                id: conversation.id,
                characterId: conversation.characterId,
                characterName: character?.name ?? "",
                characterAvatarUrl: character?.avatarUrl,
                userProfileId: conversation.userProfileId,
                userProfileName: conversation.userProfileName,
                title: conversation.title,
                lastMessage: conversation.lastMessage,
                updatedAt: conversation.updatedAt,
                messageCount: conversation.messageCount,
                pinnedAt: pins.pinnedAt[conversation.id],
                unreadCount: readMarks.unreadCount(conversationId: conversation.id, messageCount: conversation.messageCount),
                isStreaming: streamingConversationIds.contains(conversation.id)
            )
        })
    }

    /// §4:按当前身份过滤(身份未加载时不过滤,维持一期行为);
    /// 同伙伴防御性聚合取最近活跃一条(挡存量 / Web 端遗留的多会话数据)。
    private static func filteredForCurrentIdentity(
        _ conversations: [ConversationSnapshot],
        profileId: String?
    ) -> [ConversationSnapshot] {
        let scoped = profileId.map { id in conversations.filter { $0.userProfileId == id } } ?? conversations
        var latestByCharacter: [String: ConversationSnapshot] = [:]
        for conversation in scoped {
            if let existing = latestByCharacter[conversation.characterId] {
                if conversation.updatedAt > existing.updatedAt {
                    latestByCharacter[conversation.characterId] = conversation
                }
            } else {
                latestByCharacter[conversation.characterId] = conversation
            }
        }
        return Array(latestByCharacter.values)
    }

    /// P3 排序:置顶层在上(按置顶时间倒序),其余按最近活跃倒序。
    private static func sorted(_ items: [Item]) -> [Item] {
        items.sorted { lhs, rhs in
            switch (lhs.pinnedAt, rhs.pinnedAt) {
            case let (l?, r?): return l > r
            case (_?, nil): return true
            case (nil, _?): return false
            case (nil, nil): return lhs.updatedAt > rhs.updatedAt
            }
        }
    }
}

private extension CachedConversation {
    convenience init(_ response: Components.Schemas.ConversationResponse) {
        self.init(
            id: response.id,
            characterId: response.characterId,
            userProfileId: response.userProfileId,
            userProfileName: response.userProfileName,
            title: response.title,
            status: response.status,
            messageCount: Int(response.messageCount),
            lastMessageContent: response.lastMessageContent,
            modelPresetId: response.modelPresetId,
            presetName: response.presetName,
            model: response.model,
            provider: response.provider,
            modelAvailable: response.modelAvailable,
            createdAt: response.createdAt,
            updatedAt: response.updatedAt
        )
    }

    func apply(_ response: Components.Schemas.ConversationResponse) {
        characterId = response.characterId
        userProfileId = response.userProfileId
        userProfileName = response.userProfileName
        title = response.title
        status = response.status
        messageCount = Int(response.messageCount)
        lastMessageContent = response.lastMessageContent
        modelPresetId = response.modelPresetId
        presetName = response.presetName
        model = response.model
        provider = response.provider
        modelAvailable = response.modelAvailable
        createdAt = response.createdAt
        updatedAt = response.updatedAt
    }
}
