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
        /// 未发送的本地草稿摘要（单行裁剪）；非空时列表优先显示 `[草稿] <snippet>`。
        var draftPreview: String? = nil

        var isPinned: Bool { pinnedAt != nil }

        /// 经过裁剪的自定义对话标题；为空或与角色名一致时视为未自定义。
        var customTitle: String? {
            let trimmedTitle = title?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
            guard !trimmedTitle.isEmpty else { return nil }
            let trimmedCharacter = characterName.trimmingCharacters(in: .whitespacesAndNewlines)
            guard trimmedTitle != trimmedCharacter else { return nil }
            return trimmedTitle
        }

        /// 列表行主标题：优先显示不同的自定义对话标题，否则显示角色名，兜底「伙伴」。
        var displayName: String {
            if let customTitle { return customTitle }
            let trimmedCharacter = characterName.trimmingCharacters(in: .whitespacesAndNewlines)
            return trimmedCharacter.isEmpty ? "伙伴" : trimmedCharacter
        }

        /// 当主标题展示自定义标题且角色名存在时，以角色名作为副标识保留伙伴识别度。
        var subtitleCharacterName: String? {
            guard customTitle != nil else { return nil }
            let trimmedCharacter = characterName.trimmingCharacters(in: .whitespacesAndNewlines)
            return trimmedCharacter.isEmpty ? nil : trimmedCharacter
        }

        /// 始终解析伙伴名（用于头像与聊天页角色上下文，不随自定义标题替换）。
        var resolvedCharacterName: String {
            let trimmedCharacter = characterName.trimmingCharacters(in: .whitespacesAndNewlines)
            if !trimmedCharacter.isEmpty { return trimmedCharacter }
            return customTitle ?? "伙伴"
        }

        /// 本地搜索匹配：同时覆盖自定义标题、角色名与最近消息摘要。
        func matches(searchQuery rawQuery: String) -> Bool {
            let query = rawQuery.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !query.isEmpty else { return true }
            return displayName.localizedCaseInsensitiveContains(query)
                || characterName.localizedCaseInsensitiveContains(query)
                || (title?.localizedCaseInsensitiveContains(query) ?? false)
                || (lastMessage?.localizedCaseInsensitiveContains(query) ?? false)
        }

        fileprivate func withTitle(_ newTitle: String?) -> Item {
            Item(
                id: id,
                characterId: characterId,
                characterName: characterName,
                characterAvatarUrl: characterAvatarUrl,
                userProfileId: userProfileId,
                userProfileName: userProfileName,
                title: newTitle,
                lastMessage: lastMessage,
                updatedAt: updatedAt,
                messageCount: messageCount,
                pinnedAt: pinnedAt,
                unreadCount: unreadCount,
                isStreaming: isStreaming,
                draftPreview: draftPreview
            )
        }
    }

    private let client: BlackBoxClient
    private let container: ModelContainer?
    private let identity: IdentityStore
    private let onSessionExpired: () -> Void
    private let pins: ConversationPinStore
    private let readMarks: ConversationReadMarkStore
    private let defaults: UserDefaults
    private let serverKey: String
    private var loadGeneration = 0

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
    private var draftsByConversationId: [String: String] = [:]

    /// 流式中的会话 id 集合(由聊天页 SSE 状态写入,驱动列表呼吸圆点)。
    var streamingConversationIds: Set<String> = []

    init(
        client: BlackBoxClient,
        container: ModelContainer?,
        identity: IdentityStore,
        pins: ConversationPinStore,
        readMarks: ConversationReadMarkStore,
        defaults: UserDefaults = .standard,
        serverKey: String? = nil,
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.container = container
        self.identity = identity
        self.pins = pins
        self.readMarks = readMarks
        self.defaults = defaults
        self.serverKey = serverKey ?? ServerIdentity.storageKey(for: client.baseURL)
        self.onSessionExpired = onSessionExpired
    }

    /// 本地搜索过滤：匹配角色名、自定义对话标题及最后一条消息摘要。
    func filteredItems(matching query: String) -> [Item] {
        let trimmed = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return items }
        return items.filter { $0.matches(searchQuery: trimmed) }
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

    /// 聊天页重命名后即时更新源快照、当前列表与本地缓存，避免返回列表闪回旧标题。
    func updateTitle(conversationId: String, title: String?) {
        var updatedSource = false
        sourceConversations = sourceConversations.map { snapshot in
            guard snapshot.id == conversationId else { return snapshot }
            updatedSource = true
            return snapshot.withTitle(title)
        }
        if updatedSource {
            assemble(conversations: sourceConversations, characters: sourceCharacters)
        } else {
            items = Self.sorted(items.map { item in
                guard item.id == conversationId else { return item }
                return item.withTitle(title)
            })
        }
        updateCachedConversationTitle(id: conversationId, title: title)
    }

    /// 重新读取本地草稿并即时刷新列表行的 `[草稿]` 预览。
    func reloadDrafts() {
        loadDrafts()
        reassembleFromCache()
    }

    /// 聊天页内编辑伙伴资料后即时更新源快照、当前列表与本地缓存。
    func updateCharacter(id: String, name: String, avatarUrl: String?) {
        let updated = CharacterSnapshot(id: id, name: name, avatarUrl: avatarUrl)
        if let index = sourceCharacters.firstIndex(where: { $0.id == id }) {
            sourceCharacters[index] = updated
        } else {
            sourceCharacters.append(updated)
        }
        if !sourceConversations.isEmpty {
            assemble(conversations: sourceConversations, characters: sourceCharacters)
        }
        guard let container else { return }
        let context = ModelContext(container)
        let characterId = id
        if let cached = try? context.fetch(FetchDescriptor<CachedCharacter>(
            predicate: #Predicate { $0.id == characterId }
        )), !cached.isEmpty {
            for row in cached {
                row.name = name
                row.avatarUrl = avatarUrl
            }
            try? context.save()
        }
    }

    /// 归档会话：调用后端 `PATCH status = "archived"`，仅移出活跃列表并保留本地草稿与历史缓存。
    @discardableResult
    func archive(_ item: Item) async -> Bool {
        do {
            _ = try await client.updateConversationStatus(id: item.id, status: "archived")
            streamingConversationIds.remove(item.id)
            sourceConversations.removeAll { $0.id == item.id }
            items.removeAll { $0.id == item.id }
            updateCachedConversationStatus(id: item.id, status: "archived")
            toast = BBToastMessage("已移至归档")
            return true
        } catch APIError.unauthenticated {
            onSessionExpired()
            return false
        } catch {
            toast = BBToastMessage("没归档成功，稍后再试", isError: true)
            return false
        }
    }

    /// 取消归档：将会话恢复至 `"active"` 状态。
    @discardableResult
    func unarchive(conversationId: String) async -> Bool {
        do {
            _ = try await client.updateConversationStatus(id: conversationId, status: "active")
            updateCachedConversationStatus(id: conversationId, status: "active")
            await refreshFromNetwork()
            toast = BBToastMessage("已恢复至对话列表")
            return true
        } catch APIError.unauthenticated {
            onSessionExpired()
            return false
        } catch {
            toast = BBToastMessage("没恢复成功，稍后再试", isError: true)
            return false
        }
    }

    /// 删除会话(P3 二次确认后的执行):成功后移除列表与源快照，并级联清理会话/消息/待恢复 run/草稿/分支记忆/置顶/已读。
    func delete(_ item: Item) async {
        let ownerUserId = identity.userId
        do {
            try await client.deleteConversation(id: item.id)
            pins.remove(item.id)
            readMarks.remove(item.id)
            streamingConversationIds.remove(item.id)
            draftsByConversationId.removeValue(forKey: item.id)
            sourceConversations.removeAll { $0.id == item.id }
            items.removeAll { $0.id == item.id }
            deleteLocalConversationArtifacts(id: item.id, ownerUserId: ownerUserId)
            toast = BBToastMessage("已删除")
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            toast = BBToastMessage("没删掉，稍后再试", isError: true)
        }
    }

    // MARK: - Network

    private func refreshFromNetwork() async {
        loadGeneration &+= 1
        let generation = loadGeneration
        do {
            async let conversationsTask = fetchAllConversations()
            async let charactersTask = client.listCharacters()
            let (conversations, characters) = try await (conversationsTask, charactersTask)
            guard generation == loadGeneration, !Task.isCancelled else { return }
            writeCache(conversations: conversations, characters: characters)
            loadDrafts()
            hasCharacters = !characters.isEmpty
            assemble(conversations: conversations.map(ConversationSnapshot.init), characters: characters.map(CharacterSnapshot.init))
            phase = .loaded
            isShowingStaleCache = false
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard generation == loadGeneration, !Task.isCancelled else { return }
            onSessionExpired()
        } catch {
            guard generation == loadGeneration, !Task.isCancelled else { return }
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

    private func loadDrafts() {
        guard let container, let ownerUserId = identity.userId else {
            draftsByConversationId = [:]
            return
        }
        let store = ChatDraftStore(container: container, serverKey: serverKey, ownerUserId: ownerUserId)
        let rawDrafts = store.loadAll()
        draftsByConversationId = rawDrafts.compactMapValues { ChatDraftStore.previewSnippet(for: $0) }
    }

    private func loadFromCache() {
        guard let container else { return }
        let context = ModelContext(container)
        let conversations = ((try? context.fetch(FetchDescriptor<CachedConversation>())) ?? [])
            .filter { $0.status != "archived" }
        let characters = (try? context.fetch(FetchDescriptor<CachedCharacter>())) ?? []
        loadDrafts()
        hasCharacters = !characters.isEmpty
        assemble(conversations: conversations.map(ConversationSnapshot.init), characters: characters.map(CharacterSnapshot.init))
        if !conversations.isEmpty { phase = .loaded }
    }

    private func reassembleFromCache() {
        // 置顶 / 已读 / 草稿变化只需重排,源数据以当前 items 为准重算排序。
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
                isStreaming: streamingConversationIds.contains(item.id),
                draftPreview: draftsByConversationId[item.id]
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

    private func updateCachedConversationStatus(id: String, status: String) {
        guard let container else { return }
        let context = ModelContext(container)
        let conversationId = id
        if let rows = try? context.fetch(FetchDescriptor<CachedConversation>(
            predicate: #Predicate { $0.id == conversationId }
        )), !rows.isEmpty {
            for row in rows {
                row.status = status
            }
            try? context.save()
        }
    }

    private func updateCachedConversationTitle(id: String, title: String?) {
        guard let container else { return }
        let context = ModelContext(container)
        let conversationId = id
        guard let cached = try? context.fetch(FetchDescriptor<CachedConversation>(
            predicate: #Predicate { $0.id == conversationId }
        )), !cached.isEmpty else { return }
        for row in cached {
            row.title = title
        }
        try? context.save()
    }

    private func deleteLocalConversationArtifacts(id: String, ownerUserId: String?) {
        defaults.removeObject(forKey: ChatStore.branchChoicesKey(conversationId: id))
        guard let container else { return }
        let context = ModelContext(container)
        let conversationId = id

        if let cachedConversations = try? context.fetch(FetchDescriptor<CachedConversation>(
            predicate: #Predicate { $0.id == conversationId }
        )) {
            cachedConversations.forEach(context.delete)
        }

        if let cachedMessages = try? context.fetch(FetchDescriptor<CachedMessage>(
            predicate: #Predicate { $0.conversationId == conversationId }
        )) {
            cachedMessages.forEach(context.delete)
        }

        if let ownerUserId {
            let pendingDescriptor = FetchDescriptor<PendingRun>(
                predicate: #Predicate { $0.conversationId == conversationId && $0.ownerUserId == ownerUserId }
            )
            if let pendingRuns = try? context.fetch(pendingDescriptor) {
                pendingRuns.forEach(context.delete)
            }
            ChatDraftStore(container: container, serverKey: serverKey, ownerUserId: ownerUserId)
                .remove(conversationId: conversationId)
        }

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

        private init(
            id: String,
            characterId: String,
            userProfileId: String,
            userProfileName: String,
            title: String?,
            lastMessage: String?,
            messageCount: Int,
            updatedAt: Date
        ) {
            self.id = id
            self.characterId = characterId
            self.userProfileId = userProfileId
            self.userProfileName = userProfileName
            self.title = title
            self.lastMessage = lastMessage
            self.messageCount = messageCount
            self.updatedAt = updatedAt
        }

        func withTitle(_ newTitle: String?) -> Self {
            Self(
                id: id,
                characterId: characterId,
                userProfileId: userProfileId,
                userProfileName: userProfileName,
                title: newTitle,
                lastMessage: lastMessage,
                messageCount: messageCount,
                updatedAt: updatedAt
            )
        }
    }

    private struct CharacterSnapshot {
        let id: String
        let name: String
        let avatarUrl: String?

        init(id: String, name: String, avatarUrl: String?) {
            self.id = id
            self.name = name
            self.avatarUrl = avatarUrl
        }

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
                isStreaming: streamingConversationIds.contains(conversation.id),
                draftPreview: draftsByConversationId[conversation.id]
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
