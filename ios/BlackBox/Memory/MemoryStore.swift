import Foundation
import Networking
import DesignSystem

/// 记忆筛选维度（水平轻标签栏）。
enum MemoryFacet: String, CaseIterable, Identifiable, Equatable {
    case all
    case facts
    case observations
    case manual
    case social
    case currentIdentity

    var id: String { rawValue }

    var label: String {
        switch self {
        case .all: return "全部"
        case .facts: return "事实"
        case .observations: return "自动归纳"
        case .manual: return "手动告诉 TA"
        case .social: return "日记与动态"
        case .currentIdentity: return "当前身份"
        }
    }

    static func visibleFacets(showsIdentityUI: Bool, currentProfileId: String? = nil) -> [MemoryFacet] {
        let hasValidProfile = !(currentProfileId ?? "").trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
        return showsIdentityUI && hasValidProfile
            ? [.all, .facts, .observations, .manual, .social, .currentIdentity]
            : [.all, .facts, .observations, .manual, .social]
    }

    func queryParameters(currentProfileId: String?) -> (types: [String]?, tags: [String]?, tagsMatch: String?) {
        switch self {
        case .all:
            return (nil, nil, nil)
        case .facts:
            return (["world", "experience"], nil, nil)
        case .observations:
            return (["observation"], nil, nil)
        case .manual:
            return (nil, ["source:manual"], "all_strict")
        case .social:
            return (nil, ["source:diary", "source:moment", "source:calendar"], "any")
        case .currentIdentity:
            let trimmed = (currentProfileId ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
            guard !trimmed.isEmpty else {
                return (nil, nil, nil)
            }
            return (nil, ["profile:\(trimmed)"], "all_strict")
        }
    }
}

/// 记忆条目(P7):Hindsight 代理透传,字段宽容解析(契约回源时已核实:
/// 上游无硬删除,"删除"= PATCH 置 invalidated,由客户端过滤;observation
/// 派生记忆上游不允许作废,删除会被 400 拒绝)。
/// 身份归因(§6):写入时后端打 `profile:{id}` tag,宽容解析;解析不到就不显示。
/// 来源(tags 里的 `source:{kind}`):覆盖 manual / chat / diary / moment / calendar。
struct MemoryItem: Identifiable, Equatable {
    /// 记忆来源(tags `source:{kind}` 宽容解析;未知 kind 视为 nil)。
    enum Source: Equatable {
        /// 用户在记忆页「告诉 TA 要记住的事」直接写入。
        case manual
        /// 对话中自动抽取。
        case chat
        /// TA 写的日记同步记忆。
        case diary
        /// TA 发的动态同步记忆。
        case moment
        /// 纪念日 / 日历同步记忆。
        case calendar

        var label: String? {
            switch self {
            case .manual: return "你直接告诉 TA 的"
            case .chat: return nil
            case .diary: return "来自 TA 的日记"
            case .moment: return "来自 TA 的动态"
            case .calendar: return "来自纪念日"
            }
        }
    }

    let id: String
    let text: String
    /// 形成时间:created_at → updated_at → mentioned_at 依次退化。
    let formedAt: Date?
    /// 派生印象(observation):删除会被上游拒绝,UI 不展示删除入口。
    let isObservation: Bool
    /// 是否处于已遗忘(invalidated)状态。
    let isInvalidated: Bool
    /// 来源身份 id(tags 里的 `profile:{id}`);缺 tag / 解析不到为 nil。
    let profileId: String?
    /// 来源(手动 / 对话 / 日记 / 动态 / 纪念日);缺 tag / kind 未知为 nil。
    let source: Source?

    init?(_ raw: Components.Schemas.MemoryListItem) {
        guard let item = Self.parse(raw, includeInvalidated: false) else { return nil }
        self = item
    }

    static func parse(_ raw: Components.Schemas.MemoryListItem, includeInvalidated: Bool = false) -> MemoryItem? {
        guard let id = raw.id, !id.isEmpty else { return nil }
        let invalidated = raw.state == "invalidated"
        if !includeInvalidated, invalidated { return nil }
        let text = (raw.text ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty else { return nil }
        return MemoryItem(
            id: id,
            text: text,
            formedAt: Self.parseDate(raw.createdAt)
                ?? Self.parseDate(raw.updatedAt)
                ?? Self.parseDate(raw.mentionedAt),
            isObservation: raw.factType == "observation",
            isInvalidated: invalidated,
            profileId: Self.parseProfileId(from: raw.tags),
            source: Self.parseSource(from: raw.tags)
        )
    }

    init(
        id: String,
        text: String,
        formedAt: Date?,
        isObservation: Bool = false,
        isInvalidated: Bool = false,
        profileId: String? = nil,
        source: Source? = nil
    ) {
        self.id = id
        self.text = text
        self.formedAt = formedAt
        self.isObservation = isObservation
        self.isInvalidated = isInvalidated
        self.profileId = profileId
        self.source = source
    }

    /// 取 tags 里第一个 `profile:{id}`(后端记忆写入的归因 tag)。
    private static func parseProfileId(from tags: [String]?) -> String? {
        guard let raw = tags?.first(where: { $0.hasPrefix("profile:") })?
            .dropFirst("profile:".count),
            !raw.isEmpty else { return nil }
        return String(raw)
    }

    /// 取 tags 里第一个 `source:{kind}`;覆盖后端全部来源，未知值宽容为 nil。
    static func parseSource(from tags: [String]?) -> Source? {
        guard let raw = tags?.first(where: { $0.hasPrefix("source:") })?
            .dropFirst("source:".count) else { return nil }
        switch raw {
        case "manual": return .manual
        case "chat": return .chat
        case "diary": return .diary
        case "moment": return .moment
        case "calendar": return .calendar
        default: return nil
        }
    }

    /// 上游时间字段保持字符串形态(RFC3339,可能带小数秒/时区偏移),宽容解析。
    static func parseDate(_ raw: String?) -> Date? {
        guard let raw, !raw.isEmpty else { return nil }
        let withFractional = ISO8601DateFormatter()
        withFractional.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let date = withFractional.date(from: raw) { return date }
        let plain = ISO8601DateFormatter()
        plain.formatOptions = [.withInternetDateTime]
        return plain.date(from: raw)
    }
}

/// 手动记忆异步整理进度状态。
struct PendingMemoryOperation: Equatable {
    enum Status: Equatable {
        case processing
        case failed(String)
        case timedOut
    }

    let operationId: String
    let content: String
    let status: Status
}

protocol MemoryTransporting: Sendable {
    func memoryOverview(characterId: String) async throws -> Components.Schemas.MemoryOverviewResponse
    func listMemories(
        characterId: String,
        limit: Int32?,
        offset: Int32?,
        q: String?,
        types: [String]?,
        tags: [String]?,
        tagsMatch: String?,
        status: String?
    ) async throws -> Components.Schemas.MemoryListResponse
    func updateMemoryText(characterId: String, memoryId: String, text: String) async throws
    func invalidateMemory(characterId: String, memoryId: String) async throws
    func restoreMemory(characterId: String, memoryId: String) async throws
    @discardableResult
    func createManualMemory(characterId: String, content: String, userProfileId: String) async throws -> String
    func queryMemory(
        characterId: String,
        query: String,
        mode: String,
        profileId: String?,
        maxTokens: Int32?
    ) async throws -> Components.Schemas.MemoryQueryResponse
    func listMentalModels(
        characterId: String,
        detail: String?,
        limit: Int32?,
        offset: Int32?
    ) async throws -> Components.Schemas.MentalModelListResponse
    func createMentalModel(
        characterId: String,
        name: String,
        sourceQuery: String,
        tags: [String]?,
        maxTokens: Int32?
    ) async throws -> Components.Schemas.MentalModelItem
    func updateMentalModel(
        characterId: String,
        mentalModelId: String,
        name: String?,
        sourceQuery: String?,
        tags: [String]?,
        maxTokens: Int32?
    ) async throws -> Components.Schemas.MentalModelItem
    func deleteMentalModel(characterId: String, mentalModelId: String) async throws
    @discardableResult
    func refreshMentalModel(characterId: String, mentalModelId: String) async throws -> Components.Schemas.MentalModelRefreshResponse
    func getMemoryOperation(characterId: String, operationId: String) async throws -> Components.Schemas.MemoryOperationItem
    @discardableResult
    func retryMemoryOperation(characterId: String, operationId: String) async throws -> Components.Schemas.MemoryOperationItem
}

extension BlackBoxClient: MemoryTransporting {}

/// 记忆数据层(P6 预览 + P7 列表共用)。
/// 三态:骨架 / 列表 / "记忆暂时不可用"(记忆是独立服务,可单独故障,F8);
/// 角色记忆开关关闭是第四种正常态(disabled),不算错误。
@Observable
@MainActor
final class MemoryListStore {
    static let defaultPageSize: Int32 = 50
    static let defaultOperationPollDelays: [Duration] = [
        .milliseconds(500),
        .seconds(1),
        .milliseconds(1500),
        .seconds(2),
        .milliseconds(2500),
        .milliseconds(2500),
    ]

    enum Phase: Equatable {
        case loading
        case loaded
        /// 记忆服务单独故障(Hindsight 不可用 / 网络错误)。
        case unavailable
    }

    private struct QueryCriteria: Equatable {
        let query: String
        let facet: MemoryFacet
        let profileId: String?
    }

    private let client: any MemoryTransporting
    private let characterId: String
    private let pageLimit: Int32?
    private let onSessionExpired: () -> Void
    private let operationPollDelays: [Duration]
    private var nextOffset: Int32 = 0
    private var loadGeneration: Int = 0
    private var activeOperationToken: Int = 0
    private var forgottenGeneration: Int = 0
    private var manualRefreshTask: Task<Void, Never>?
    private var upstreamTotal: Int = 0
    private var invalidatedIDsInCurrentQuery: Set<String> = []
    private var activeProfileId: String?
    private var failedCriteria: QueryCriteria?

    private(set) var phase: Phase = .loading
    private(set) var items: [MemoryItem] = []
    /// 共同记忆总数(扣除已知已作废条目,供 P6 资料卡"共同记忆 X 条"与列表页头使用)。
    private(set) var totalCount: Int = 0
    /// 角色记忆开关已关闭(P5 编辑页可关):正常态,不报错。
    private(set) var isMemoryDisabled = false
    /// 分页状态(仅完整列表模式生效;pageLimit 预览模式始终为 false)。
    private(set) var hasMore = false
    private(set) var isLoadingMore = false
    /// 服务端搜索与筛选状态（仅完整列表模式使用）。
    private(set) var activeQuery: String = ""
    private(set) var activeFacet: MemoryFacet = .all
    private(set) var pendingFacet: MemoryFacet?
    private(set) var isSearching = false
    private(set) var searchError: String?
    private(set) var searchResultCount: Int = 0
    /// 最近一次手动遗忘的条目（用于即时撤销）。
    private(set) var lastDeletedItem: MemoryItem?
    /// 已遗忘的记忆恢复箱。
    private(set) var forgottenItems: [MemoryItem] = []
    private(set) var isLoadingForgotten = false
    private(set) var forgottenError: String?
    /// 当前正在跟踪/失败的手动记忆写入操作。
    private(set) var pendingOperation: PendingMemoryOperation?
    var toast: BBToastMessage?

    /// 精确的可见条数：拉完所有页时直接以 `items.count` 为准，避免被上游已作废条目虚增。
    var visibleCount: Int {
        if !hasMore {
            return items.count
        }
        let base = activeQuery.isEmpty ? upstreamTotal : searchResultCount
        return max(items.count, base - invalidatedIDsInCurrentQuery.count)
    }

    init(
        client: any MemoryTransporting,
        characterId: String,
        pageLimit: Int32? = nil,
        operationPollDelays: [Duration] = MemoryListStore.defaultOperationPollDelays,
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.characterId = characterId
        self.pageLimit = pageLimit
        self.operationPollDelays = operationPollDelays
        self.onSessionExpired = onSessionExpired
    }

    /// 取消正在进行的异步写入轮询，并立即清理 `.processing` 状态，绝不留悬空转圈。
    func cancelPendingTasks() {
        activeOperationToken += 1
        manualRefreshTask?.cancel()
        manualRefreshTask = nil
        if case .processing = pendingOperation?.status {
            pendingOperation = nil
        }
    }

    func load() async {
        loadGeneration += 1
        let generation = loadGeneration
        phase = .loading
        isLoadingMore = false
        isSearching = false
        pendingFacet = nil
        searchError = nil
        failedCriteria = nil
        activeQuery = ""
        searchResultCount = 0
        hasMore = false
        nextOffset = 0
        upstreamTotal = 0
        invalidatedIDsInCurrentQuery = []
        let facetParams = activeFacet.queryParameters(currentProfileId: activeProfileId)
        do {
            let overview = try await client.memoryOverview(characterId: characterId)
            guard generation == loadGeneration else { return }
            totalCount = Int(overview.counts.memories)
            upstreamTotal = Int(overview.counts.memories)
            guard overview.memoryEnabled else {
                isMemoryDisabled = true
                items = []
                phase = .loaded
                return
            }
            isMemoryDisabled = false
            let pageSize = pageLimit ?? Self.defaultPageSize
            let page = try await client.listMemories(
                characterId: characterId,
                limit: pageSize,
                offset: 0,
                q: nil,
                types: facetParams.types,
                tags: facetParams.tags,
                tagsMatch: facetParams.tagsMatch,
                status: nil
            )
            guard generation == loadGeneration else { return }
            let rawCount = page.items.count
            recordInvalidatedIDs(from: page.items)
            items = Self.deduplicated(page.items.compactMap(MemoryItem.init))
            nextOffset = Int32(rawCount)
            upstreamTotal = Int(page.total)
            if pageLimit == nil {
                hasMore = rawCount > 0 && Int(nextOffset) < upstreamTotal
                totalCount = recomputedVisibleTotal()
            } else {
                hasMore = false
                totalCount = max(items.count, upstreamTotal - invalidatedIDsInCurrentQuery.count)
            }
            phase = .loaded
        } catch APIError.unauthenticated {
            guard generation == loadGeneration else { return }
            onSessionExpired()
        } catch let error as APIError {
            guard generation == loadGeneration else { return }
            // 409 = 该角色记忆已关闭(与 overview 双保险)。
            if case .http(409, _, _, _) = error {
                isMemoryDisabled = true
                items = []
                hasMore = false
                totalCount = 0
                phase = .loaded
            } else {
                phase = .unavailable
            }
        } catch {
            guard generation == loadGeneration else { return }
            phase = .unavailable
        }
    }

    /// 切换筛选维度（原子提交：失败时保持原筛选条件、条目与计数不变）。
    func selectFacet(_ facet: MemoryFacet, currentProfileId: String? = nil, force: Bool = false) async {
        guard pageLimit == nil, phase == .loaded, !isMemoryDisabled else { return }
        let normalizedProfileId: String?
        if facet == .currentIdentity {
            let trimmed = (currentProfileId ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
            guard !trimmed.isEmpty else { return }
            normalizedProfileId = trimmed
        } else {
            normalizedProfileId = nil
        }
        if !force, facet == activeFacet, normalizedProfileId == activeProfileId, searchError == nil {
            return
        }
        await fetchFirstPageForCriteria(
            QueryCriteria(query: activeQuery, facet: facet, profileId: normalizedProfileId),
            isFacetSwitch: true
        )
    }

    /// 服务端全量搜索（空词恢复当前筛选下的完整列表）；失败时保留原结果与筛选条件。
    func search(_ rawQuery: String, force: Bool = false) async {
        guard pageLimit == nil, phase == .loaded, !isMemoryDisabled else { return }
        let trimmed = rawQuery.trimmingCharacters(in: .whitespacesAndNewlines)
        if !force, trimmed == activeQuery, searchError == nil { return }
        await fetchFirstPageForCriteria(
            QueryCriteria(query: trimmed, facet: activeFacet, profileId: activeProfileId),
            isFacetSwitch: false
        )
    }

    /// 重试上一次失败的搜索或筛选请求。
    func retryLastFailedCriteria() async {
        guard let criteria = failedCriteria else {
            await fetchFirstPageForCriteria(
                QueryCriteria(query: activeQuery, facet: activeFacet, profileId: activeProfileId),
                isFacetSwitch: false
            )
            return
        }
        await fetchFirstPageForCriteria(criteria, isFacetSwitch: criteria.facet != activeFacet || criteria.profileId != activeProfileId)
    }

    private func fetchFirstPageForCriteria(_ target: QueryCriteria, isFacetSwitch: Bool) async {
        guard pageLimit == nil, phase == .loaded, !isMemoryDisabled else { return }
        loadGeneration += 1
        let generation = loadGeneration
        searchError = nil
        failedCriteria = nil
        isSearching = true
        isLoadingMore = false
        pendingFacet = isFacetSwitch ? target.facet : nil
        let facetParams = target.facet.queryParameters(currentProfileId: target.profileId)
        defer {
            if generation == loadGeneration {
                isSearching = false
                pendingFacet = nil
            }
        }
        do {
            let page = try await client.listMemories(
                characterId: characterId,
                limit: Self.defaultPageSize,
                offset: 0,
                q: target.query.isEmpty ? nil : target.query,
                types: facetParams.types,
                tags: facetParams.tags,
                tagsMatch: facetParams.tagsMatch,
                status: nil
            )
            guard generation == loadGeneration else { return }
            // 仅在网络请求成功后原子提交新的筛选条件、计数与列表，避免失败污染旧状态。
            activeFacet = target.facet
            activeProfileId = target.profileId
            activeQuery = target.query
            invalidatedIDsInCurrentQuery = []
            recordInvalidatedIDs(from: page.items)
            let rawCount = page.items.count
            items = Self.deduplicated(page.items.compactMap(MemoryItem.init))
            nextOffset = Int32(rawCount)
            if target.query.isEmpty {
                upstreamTotal = Int(page.total)
                searchResultCount = 0
                hasMore = rawCount > 0 && Int(nextOffset) < upstreamTotal
                totalCount = recomputedVisibleTotal()
            } else {
                searchResultCount = Int(page.total)
                hasMore = rawCount > 0 && Int(nextOffset) < searchResultCount
            }
        } catch APIError.unauthenticated {
            guard generation == loadGeneration else { return }
            onSessionExpired()
        } catch {
            guard generation == loadGeneration else { return }
            failedCriteria = target
            searchError = isFacetSwitch ? "筛选暂时没响应，请重试" : "搜索暂时没响应，请重试"
        }
    }

    /// 完整记忆列表分页加载(预览模式 `pageLimit != nil` 直接返回)。
    /// 按上游原始条目数推进 offset，即使某页全是被过滤掉的 `invalidated` 条目也能顺畅续拉。
    func loadMoreIfAvailable() async {
        guard pageLimit == nil, phase == .loaded, !isMemoryDisabled, !isSearching, hasMore, !isLoadingMore else { return }
        let generation = loadGeneration
        let query = activeQuery.isEmpty ? nil : activeQuery
        let facetParams = activeFacet.queryParameters(currentProfileId: activeProfileId)
        isLoadingMore = true
        defer {
            if generation == loadGeneration {
                isLoadingMore = false
            }
        }

        var seen = Set(items.map(\.id))
        do {
            while hasMore {
                let page = try await client.listMemories(
                    characterId: characterId,
                    limit: Self.defaultPageSize,
                    offset: nextOffset,
                    q: query,
                    types: facetParams.types,
                    tags: facetParams.tags,
                    tagsMatch: facetParams.tagsMatch,
                    status: nil
                )
                guard generation == loadGeneration else { return }
                let rawCount = page.items.count
                let currentTotal = Int(page.total)
                recordInvalidatedIDs(from: page.items)
                if query == nil {
                    upstreamTotal = currentTotal
                } else {
                    searchResultCount = currentTotal
                }
                guard rawCount > 0 else {
                    hasMore = false
                    if query == nil {
                        totalCount = recomputedVisibleTotal()
                    }
                    return
                }
                nextOffset += Int32(rawCount)
                hasMore = Int(nextOffset) < currentTotal
                let fresh = page.items.compactMap(MemoryItem.init).filter { seen.insert($0.id).inserted }
                if !fresh.isEmpty {
                    items.append(contentsOf: fresh)
                    if query == nil {
                        totalCount = recomputedVisibleTotal()
                    }
                    return
                }
                if query == nil {
                    totalCount = recomputedVisibleTotal()
                }
            }
        } catch APIError.unauthenticated {
            guard generation == loadGeneration else { return }
            onSessionExpired()
        } catch {
            // 静默保留已加载条目与 hasMore，继续滚动或下拉刷新可重试。
        }
    }

    /// 纠偏/修改一条普通事实记忆的正文（派生归纳 `observation` 上游不支持修改）。
    func edit(_ item: MemoryItem, newText: String) async -> ManualMemorySubmitResult {
        guard !item.isObservation else {
            return .failed("自动归纳的记忆暂不支持直接修改")
        }
        let trimmed = newText.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else {
            return .failed("记忆内容不能为空")
        }
        guard trimmed.count <= ManualMemorySheet.maxLength else {
            return .failed("内容过长，请精简后再保存")
        }
        if trimmed == item.text {
            return .accepted
        }
        do {
            try await client.updateMemoryText(
                characterId: characterId,
                memoryId: item.id,
                text: trimmed
            )
            if let index = items.firstIndex(where: { $0.id == item.id }) {
                items[index] = MemoryItem(
                    id: item.id,
                    text: trimmed,
                    formedAt: item.formedAt,
                    isObservation: item.isObservation,
                    isInvalidated: item.isInvalidated,
                    profileId: item.profileId,
                    source: item.source
                )
            }
            toast = BBToastMessage("已更新记忆")
            return .accepted
        } catch APIError.unauthenticated {
            onSessionExpired()
            return .failed("登录状态已失效，请重新登录")
        } catch APIError.http(statusCode: 400, code: _, message: _, retryable: _) {
            return .failed("这条记忆不支持直接修改")
        } catch {
            return .failed("没改成功，请稍后再试")
        }
    }

    /// 删除(P7:二次确认后执行):PATCH 作废,本地即时移除并记录可撤销项。
    func delete(_ item: MemoryItem) async {
        do {
            try await client.invalidateMemory(characterId: characterId, memoryId: item.id)
            items.removeAll { $0.id == item.id }
            invalidatedIDsInCurrentQuery.insert(item.id)
            totalCount = recomputedVisibleTotal()
            lastDeletedItem = item
            if !forgottenItems.contains(where: { $0.id == item.id }) {
                forgottenItems.insert(
                    MemoryItem(
                        id: item.id,
                        text: item.text,
                        formedAt: item.formedAt,
                        isObservation: item.isObservation,
                        isInvalidated: true,
                        profileId: item.profileId,
                        source: item.source
                    ),
                    at: 0
                )
            }
            toast = BBToastMessage("已移入已遗忘的记忆")
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            toast = BBToastMessage("没删掉，请稍后再试", isError: true)
        }
    }

    func dismissUndoBanner() {
        lastDeletedItem = nil
    }

    /// 拉取已遗忘（`state == "invalidated"`）的记忆列表，供恢复箱展示。
    func loadForgottenMemories() async {
        forgottenGeneration += 1
        let generation = forgottenGeneration
        isLoadingForgotten = true
        forgottenError = nil
        defer {
            if generation == forgottenGeneration {
                isLoadingForgotten = false
            }
        }
        do {
            let page = try await client.listMemories(
                characterId: characterId,
                limit: 100,
                offset: 0,
                q: nil,
                types: nil,
                tags: nil,
                tagsMatch: nil,
                status: "invalidated"
            )
            guard generation == forgottenGeneration else { return }
            forgottenItems = Self.deduplicated(
                page.items
                    .filter { $0.state == "invalidated" }
                    .compactMap { MemoryItem.parse($0, includeInvalidated: true) }
            )
        } catch APIError.unauthenticated {
            guard generation == forgottenGeneration else { return }
            onSessionExpired()
        } catch {
            guard generation == forgottenGeneration else { return }
            forgottenError = "暂时没能加载已遗忘的记忆，请稍后重试"
        }
    }

    /// 恢复一条已遗忘记忆（PATCH `state: "valid"`）。
    /// 当无筛选且无搜索时即时插回列表并更新计数；有筛选/搜索时静默重拉当前第一页以防插入不匹配项。
    @discardableResult
    func restore(_ item: MemoryItem) async -> Bool {
        do {
            try await client.restoreMemory(characterId: characterId, memoryId: item.id)
            forgottenItems.removeAll { $0.id == item.id }
            if lastDeletedItem?.id == item.id {
                lastDeletedItem = nil
            }
            if activeFacet == .all && activeQuery.isEmpty {
                invalidatedIDsInCurrentQuery.remove(item.id)
                let restored = MemoryItem(
                    id: item.id,
                    text: item.text,
                    formedAt: item.formedAt,
                    isObservation: item.isObservation,
                    isInvalidated: false,
                    profileId: item.profileId,
                    source: item.source
                )
                if !items.contains(where: { $0.id == item.id }) {
                    items.insert(restored, at: 0)
                }
                totalCount = recomputedVisibleTotal()
            } else {
                await silentReloadFirstPage(generation: loadGeneration)
            }
            toast = BBToastMessage("已恢复这条记忆")
            return true
        } catch APIError.unauthenticated {
            onSessionExpired()
            return false
        } catch {
            toast = BBToastMessage("没能恢复，请稍后再试", isError: true)
            return false
        }
    }

    /// 「告诉 TA 要记住的事」：手动写入一条记忆（归因当前身份），
    /// 并真实轮询 `operation_id` 直到完成、失败或达到有界轮询上限。
    func addManualMemory(content: String, userProfileId: String) async -> Bool {
        do {
            let operationId = try await client.createManualMemory(
                characterId: characterId,
                content: content,
                userProfileId: userProfileId
            )
            startPollingOperation(operationId: operationId, content: content)
            return true
        } catch APIError.unauthenticated {
            onSessionExpired()
            return false
        } catch {
            // 失败原因由 ManualMemorySheet 内联呈现，不在被弹层遮住的父列表弹 toast。
            return false
        }
    }

    /// 重试当前失败的手动记忆写入操作，并重新开启有界轮询。
    func retryPendingOperation() async {
        guard let op = pendingOperation else { return }
        do {
            _ = try await client.retryMemoryOperation(characterId: characterId, operationId: op.operationId)
            startPollingOperation(operationId: op.operationId, content: op.content)
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            pendingOperation = PendingMemoryOperation(
                operationId: op.operationId,
                content: op.content,
                status: .failed("重试暂时没成功，请稍后再试")
            )
            toast = BBToastMessage("重试暂时没成功，请稍后再试", isError: true)
        }
    }

    func dismissPendingOperation() {
        if case .processing = pendingOperation?.status {
            cancelPendingTasks()
        } else {
            pendingOperation = nil
        }
    }

    private func startPollingOperation(operationId: String, content: String) {
        manualRefreshTask?.cancel()
        manualRefreshTask = nil
        activeOperationToken += 1
        let token = activeOperationToken
        pendingOperation = PendingMemoryOperation(
            operationId: operationId,
            content: content,
            status: .processing
        )
        manualRefreshTask = Task { [weak self] in
            guard let self else { return }
            await self.pollManualMemoryOperation(
                operationId: operationId,
                content: content,
                token: token
            )
        }
    }

    private func pollManualMemoryOperation(
        operationId: String,
        content: String,
        token: Int
    ) async {
        defer {
            if token == activeOperationToken {
                manualRefreshTask = nil
            }
        }
        for delay in operationPollDelays {
            do {
                try await Task.sleep(for: delay)
            } catch {
                return
            }
            guard !Task.isCancelled, token == activeOperationToken else { return }
            do {
                let op = try await client.getMemoryOperation(characterId: characterId, operationId: operationId)
                guard !Task.isCancelled, token == activeOperationToken else { return }
                let normalized = (op.status ?? "").trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
                switch normalized {
                case "completed", "succeeded", "done":
                    pendingOperation = nil
                    let reloadGen = loadGeneration
                    await silentReloadFirstPage(generation: reloadGen)
                    guard !Task.isCancelled, token == activeOperationToken else { return }
                    toast = BBToastMessage("好，TA 记住了")
                    return
                case "failed", "cancelled", "canceled", "error":
                    pendingOperation = PendingMemoryOperation(
                        operationId: operationId,
                        content: content,
                        status: .failed("TA 暂时没能整理好这段记忆，可以点按重试")
                    )
                    toast = BBToastMessage("这段记忆没能整理成功", isError: true)
                    return
                default:
                    continue
                }
            } catch APIError.unauthenticated {
                guard token == activeOperationToken else { return }
                pendingOperation = nil
                onSessionExpired()
                return
            } catch {
                // 单次轮询网络波动不立刻判失败，继续等待下次退避。
                continue
            }
        }
        guard !Task.isCancelled, token == activeOperationToken else { return }
        pendingOperation = PendingMemoryOperation(
            operationId: operationId,
            content: content,
            status: .timedOut
        )
        toast = BBToastMessage("已提交，TA 正在整理这段记忆")
    }

    private func silentReloadFirstPage(generation: Int) async {
        guard !isMemoryDisabled else { return }
        let query = activeQuery.isEmpty ? nil : activeQuery
        let facetParams = activeFacet.queryParameters(currentProfileId: activeProfileId)
        do {
            let pageSize = pageLimit ?? Self.defaultPageSize
            let page = try await client.listMemories(
                characterId: characterId,
                limit: pageSize,
                offset: 0,
                q: query,
                types: facetParams.types,
                tags: facetParams.tags,
                tagsMatch: facetParams.tagsMatch,
                status: nil
            )
            guard !Task.isCancelled, generation == loadGeneration else { return }
            let rawCount = page.items.count
            invalidatedIDsInCurrentQuery = []
            recordInvalidatedIDs(from: page.items)
            items = Self.deduplicated(page.items.compactMap(MemoryItem.init))
            nextOffset = Int32(rawCount)
            if query == nil {
                upstreamTotal = Int(page.total)
                if pageLimit == nil {
                    hasMore = rawCount > 0 && Int(nextOffset) < upstreamTotal
                } else {
                    hasMore = false
                }
                totalCount = recomputedVisibleTotal()
            } else {
                searchResultCount = Int(page.total)
                hasMore = rawCount > 0 && Int(nextOffset) < searchResultCount
            }
            phase = .loaded
        } catch {
            // 静默：用户下拉刷新仍可取到。
        }
    }

    private func recordInvalidatedIDs(from rawItems: [Components.Schemas.MemoryListItem]) {
        for raw in rawItems where raw.state == "invalidated" {
            if let id = raw.id, !id.isEmpty {
                invalidatedIDsInCurrentQuery.insert(id)
            }
        }
    }

    private func recomputedVisibleTotal() -> Int {
        if !hasMore && activeQuery.isEmpty {
            return items.count
        }
        return max(items.count, upstreamTotal - invalidatedIDsInCurrentQuery.count)
    }

    private static func deduplicated(_ items: [MemoryItem]) -> [MemoryItem] {
        var seen = Set<String>()
        return items.filter { seen.insert($0.id).inserted }
    }
}
