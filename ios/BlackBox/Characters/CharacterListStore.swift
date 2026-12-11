import Foundation
import SwiftData
import Networking
import Persistence
import DesignSystem

/// 伙伴摘要:列表 / 编辑表单 / 占位主页共用的值类型。
/// 字段对齐 openapi.json `CharacterResponse` 的一期所需子集。
struct CharacterSummary: Identifiable, Equatable, Hashable {
    let id: String
    let name: String
    let avatarUrl: String?
    let memoryEnabled: Bool
    let diaryEnabled: Bool
    let festivalsEnabled: Bool
    let createdAt: Date
    /// 人格模板直绑(A4;nil = 跟随默认模板)。本地缓存不存此字段,缓存兜底为 nil。
    let promptTemplateId: String?
    /// 经方案绑定(A4;只读感知,切换会改为直绑)。
    let chatSchemeId: String?

    init(_ response: Components.Schemas.CharacterResponse) {
        id = response.id
        name = response.name
        avatarUrl = response.avatarUrl
        memoryEnabled = response.memoryEnabled
        diaryEnabled = response.diaryEnabled
        festivalsEnabled = response.festivalsEnabled
        createdAt = response.createdAt
        promptTemplateId = response.promptTemplateId
        chatSchemeId = response.chatSchemeId
    }

    init(_ cached: CachedCharacter) {
        id = cached.id
        name = cached.name
        avatarUrl = cached.avatarUrl
        memoryEnabled = cached.memoryEnabled
        diaryEnabled = cached.diaryEnabled
        festivalsEnabled = true
        createdAt = cached.createdAt
        promptTemplateId = nil
        chatSchemeId = nil
    }

    init(
        id: String,
        name: String,
        avatarUrl: String?,
        memoryEnabled: Bool,
        diaryEnabled: Bool = true,
        festivalsEnabled: Bool = true,
        createdAt: Date,
        promptTemplateId: String? = nil,
        chatSchemeId: String? = nil
    ) {
        self.id = id
        self.name = name
        self.avatarUrl = avatarUrl
        self.memoryEnabled = memoryEnabled
        self.diaryEnabled = diaryEnabled
        self.festivalsEnabled = festivalsEnabled
        self.createdAt = createdAt
        self.promptTemplateId = promptTemplateId
        self.chatSchemeId = chatSchemeId
    }
}

/// 伙伴 Tab 数据层:网络为先,成功写缓存;失败 / 离线读缓存(与会话列表同策略)。
@Observable
@MainActor
final class CharacterListStore {
    enum Phase: Equatable {
        case loading
        case loaded
        case failed
    }

    private let client: BlackBoxClient
    private let container: ModelContainer?
    private let onSessionExpired: () -> Void
    private var loadGeneration = 0

    private(set) var phase: Phase = .loading
    private(set) var items: [CharacterSummary] = []
    private(set) var isShowingStaleCache = false
    var toast: BBToastMessage?

    init(
        client: BlackBoxClient,
        container: ModelContainer?,
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.container = container
        self.onSessionExpired = onSessionExpired
    }

    func load() async {
        if items.isEmpty {
            loadFromCache()
            if items.isEmpty { phase = .loading }
        }
        await refresh()
    }

    func refresh() async {
        loadGeneration &+= 1
        let generation = loadGeneration
        do {
            let characters = try await client.listCharacters()
            guard generation == loadGeneration, !Task.isCancelled else { return }
            writeCache(characters)
            items = characters.map(CharacterSummary.init)
            phase = .loaded
            isShowingStaleCache = false
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard generation == loadGeneration, !Task.isCancelled else { return }
            onSessionExpired()
        } catch {
            guard generation == loadGeneration, !Task.isCancelled else { return }
            if items.isEmpty { loadFromCache() }
            isShowingStaleCache = !items.isEmpty
            phase = items.isEmpty ? .failed : .loaded
        }
    }

    /// 删除伙伴(P5 二次确认后的执行):连带删除 TA 的全部记忆与所有会话,
    /// 本地同时清掉角色缓存与其会话缓存。
    func delete(_ character: CharacterSummary) async {
        do {
            try await client.deleteCharacter(id: character.id)
            noteDeleted(characterId: character.id)
            toast = BBToastMessage("已删除")
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            toast = BBToastMessage("没删掉，请稍后再试", isError: true)
        }
    }

    /// 资料在别处已更新（伙伴主页 / 编辑页）时就地同步列表，保留实时模板绑定状态。
    func noteEdited(_ updated: CharacterSummary) {
        if let index = items.firstIndex(where: { $0.id == updated.id }) {
            items[index] = updated
        }
    }

    /// 删除已在别处完成（编辑表单内）时的本地收尾：清缓存 + 移出列表。
    func noteDeleted(characterId: String) {
        removeFromCache(characterId: characterId)
        items.removeAll { $0.id == characterId }
        toast = BBToastMessage("已删除")
    }

    // MARK: - Cache

    private func loadFromCache() {
        guard let container else { return }
        let context = ModelContext(container)
        let cached = (try? context.fetch(FetchDescriptor<CachedCharacter>(
            sortBy: [SortDescriptor(\.createdAt)]
        ))) ?? []
        // 本地 CachedCharacter 不保存 promptTemplateId / chatSchemeId，
        // 读取缓存时保留内存中已有的实时模板绑定，避免离线回退覆写掉模板状态。
        let liveById = Dictionary(uniqueKeysWithValues: items.map { ($0.id, $0) })
        items = cached.map { row in
            let fallback = CharacterSummary(row)
            guard let live = liveById[row.id] else { return fallback }
            return CharacterSummary(
                id: fallback.id,
                name: fallback.name,
                avatarUrl: fallback.avatarUrl,
                memoryEnabled: fallback.memoryEnabled,
                diaryEnabled: fallback.diaryEnabled,
                festivalsEnabled: live.festivalsEnabled,
                createdAt: fallback.createdAt,
                promptTemplateId: live.promptTemplateId,
                chatSchemeId: live.chatSchemeId
            )
        }
        if !cached.isEmpty { phase = .loaded }
    }

    private func writeCache(_ characters: [Components.Schemas.CharacterResponse]) {
        guard let container else { return }
        let context = ModelContext(container)
        let cached = (try? context.fetch(FetchDescriptor<CachedCharacter>())) ?? []
        let byId = Dictionary(uniqueKeysWithValues: cached.map { ($0.id, $0) })
        let liveIds = Set(characters.map(\.id))
        for character in characters {
            if let existing = byId[character.id] {
                existing.name = character.name
                existing.avatarUrl = character.avatarUrl
                existing.isDefault = character.isDefault
                existing.memoryEnabled = character.memoryEnabled
                existing.diaryEnabled = character.diaryEnabled
                existing.createdAt = character.createdAt
                existing.updatedAt = character.updatedAt
            } else {
                context.insert(CachedCharacter(
                    id: character.id,
                    name: character.name,
                    avatarUrl: character.avatarUrl,
                    isDefault: character.isDefault,
                    memoryEnabled: character.memoryEnabled,
                    diaryEnabled: character.diaryEnabled,
                    createdAt: character.createdAt,
                    updatedAt: character.updatedAt
                ))
            }
        }
        for stale in cached where !liveIds.contains(stale.id) {
            context.delete(stale)
        }
        try? context.save()
    }

    private func removeFromCache(characterId: String) {
        guard let container else { return }
        let context = ModelContext(container)
        let characters = (try? context.fetch(FetchDescriptor<CachedCharacter>(
            predicate: #Predicate { $0.id == characterId }
        ))) ?? []
        characters.forEach(context.delete)
        // 会话级联删除:本地缓存同步清掉该伙伴的会话(后端已连带删除)。
        let conversations = (try? context.fetch(FetchDescriptor<CachedConversation>(
            predicate: #Predicate { $0.characterId == characterId }
        ))) ?? []
        conversations.forEach(context.delete)
        try? context.save()
    }
}
