import Foundation
import Networking
import DesignSystem

/// 记忆条目(P7):Hindsight 代理透传,字段宽容解析(契约回源时已核实:
/// 上游无硬删除,"删除"= PATCH 置 invalidated,由客户端过滤;observation
/// 派生记忆上游不允许作废,删除会被 400 拒绝)。
/// 身份归因(§6):写入时后端打 `profile:{id}` tag,宽容解析;解析不到就不显示。
/// 来源(tags 里的 `source:{kind}`):手动写入「告诉 TA」= manual,对话自动记住 = chat,
/// 旧数据无 tag 为 nil(不显示来源小标)。
struct MemoryItem: Identifiable, Equatable {
    /// 记忆来源(tags `source:{kind}` 宽容解析;未知 kind 视为 nil)。
    enum Source: Equatable {
        /// 用户在记忆页「告诉 TA 要记住的事」直接写入。
        case manual
        /// 对话中自动抽取。
        case chat
    }

    let id: String
    let text: String
    /// 形成时间:created_at → updated_at → mentioned_at 依次退化。
    let formedAt: Date?
    /// 派生印象(observation):删除会被上游拒绝,UI 不展示删除入口。
    let isObservation: Bool
    /// 来源身份 id(tags 里的 `profile:{id}`);缺 tag / 解析不到为 nil。
    let profileId: String?
    /// 来源(手动 / 对话);缺 tag / kind 未知为 nil。
    let source: Source?

    init?(_ raw: Components.Schemas.MemoryListItem) {
        guard let id = raw.id, !id.isEmpty else { return nil }
        // 上游列表默认夹带已作废条目,客户端过滤。
        guard raw.state != "invalidated" else { return nil }
        let text = (raw.text ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty else { return nil }
        self.id = id
        self.text = text
        self.formedAt = Self.parseDate(raw.createdAt)
            ?? Self.parseDate(raw.updatedAt)
            ?? Self.parseDate(raw.mentionedAt)
        self.isObservation = raw.factType == "observation"
        self.profileId = Self.parseProfileId(from: raw.tags)
        self.source = Self.parseSource(from: raw.tags)
    }

    init(id: String, text: String, formedAt: Date?, isObservation: Bool = false, profileId: String? = nil, source: Source? = nil) {
        self.id = id
        self.text = text
        self.formedAt = formedAt
        self.isObservation = isObservation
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

    /// 取 tags 里第一个 `source:{kind}`;只认 manual / chat,其余(含缺 tag)为 nil。
    static func parseSource(from tags: [String]?) -> Source? {
        guard let raw = tags?.first(where: { $0.hasPrefix("source:") })?
            .dropFirst("source:".count) else { return nil }
        switch raw {
        case "manual": return .manual
        case "chat": return .chat
        default: return nil
        }
    }

    /// 上游时间字段保持字符串形态(RFC3339,可能带小数秒/时区偏移),宽容解析。
    private static func parseDate(_ raw: String?) -> Date? {
        guard let raw, !raw.isEmpty else { return nil }
        let withFractional = ISO8601DateFormatter()
        withFractional.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let date = withFractional.date(from: raw) { return date }
        let plain = ISO8601DateFormatter()
        plain.formatOptions = [.withInternetDateTime]
        return plain.date(from: raw)
    }
}

protocol MemoryTransporting: Sendable {
    func memoryOverview(characterId: String) async throws -> Components.Schemas.MemoryOverviewResponse
    func listMemories(characterId: String, limit: Int32?, offset: Int32?, q: String?) async throws -> Components.Schemas.MemoryListResponse
    func updateMemoryText(characterId: String, memoryId: String, text: String) async throws
    func invalidateMemory(characterId: String, memoryId: String) async throws
    @discardableResult
    func createManualMemory(characterId: String, content: String, userProfileId: String) async throws -> String
}

extension BlackBoxClient: MemoryTransporting {}

/// 记忆数据层(P6 预览 + P7 列表共用)。
/// 三态:骨架 / 列表 / "记忆暂时不可用"(记忆是独立服务,可单独故障,F8);
/// 角色记忆开关关闭是第四种正常态(disabled),不算错误。
@Observable
@MainActor
final class MemoryListStore {
    static let defaultPageSize: Int32 = 50

    enum Phase: Equatable {
        case loading
        case loaded
        /// 记忆服务单独故障(Hindsight 不可用 / 网络错误)。
        case unavailable
    }

    private let client: any MemoryTransporting
    private let characterId: String
    private let pageLimit: Int32?
    private let onSessionExpired: () -> Void
    private var nextOffset: Int32 = 0
    private var loadGeneration: Int = 0
    private var manualRefreshTask: Task<Void, Never>?

    private(set) var phase: Phase = .loading
    private(set) var items: [MemoryItem] = []
    /// 共同记忆总数(overview 计数,供 P6 资料卡"共同记忆 X 条")。
    private(set) var totalCount: Int = 0
    /// 角色记忆开关已关闭(P5 编辑页可关):正常态,不报错。
    private(set) var isMemoryDisabled = false
    /// 分页状态(仅完整列表模式生效;pageLimit 预览模式始终为 false)。
    private(set) var hasMore = false
    private(set) var isLoadingMore = false
    /// 服务端搜索状态（仅完整列表模式使用）。
    private(set) var activeQuery: String = ""
    private(set) var isSearching = false
    private(set) var searchError: String?
    private(set) var searchResultCount: Int = 0
    var toast: BBToastMessage?

    init(
        client: any MemoryTransporting,
        characterId: String,
        pageLimit: Int32? = nil,
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.characterId = characterId
        self.pageLimit = pageLimit
        self.onSessionExpired = onSessionExpired
    }

    func load() async {
        manualRefreshTask?.cancel()
        manualRefreshTask = nil
        loadGeneration += 1
        let generation = loadGeneration
        phase = .loading
        isLoadingMore = false
        isSearching = false
        searchError = nil
        activeQuery = ""
        searchResultCount = 0
        hasMore = false
        nextOffset = 0
        do {
            let overview = try await client.memoryOverview(characterId: characterId)
            guard generation == loadGeneration else { return }
            totalCount = Int(overview.counts.memories)
            guard overview.memoryEnabled else {
                isMemoryDisabled = true
                items = []
                phase = .loaded
                return
            }
            isMemoryDisabled = false
            let pageSize = pageLimit ?? Self.defaultPageSize
            let page = try await client.listMemories(characterId: characterId, limit: pageSize, offset: 0, q: nil)
            guard generation == loadGeneration else { return }
            let rawCount = page.items.count
            items = Self.deduplicated(page.items.compactMap(MemoryItem.init))
            nextOffset = Int32(rawCount)
            if pageLimit == nil {
                totalCount = Int(page.total)
                hasMore = rawCount > 0 && Int(nextOffset) < totalCount
            } else {
                hasMore = false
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
                phase = .loaded
            } else {
                phase = .unavailable
            }
        } catch {
            guard generation == loadGeneration else { return }
            phase = .unavailable
        }
    }

    /// 服务端全量搜索（空词恢复完整列表）；失败时就地提示错误，不打断已加载视图。
    func search(_ rawQuery: String, force: Bool = false) async {
        guard pageLimit == nil, phase == .loaded, !isMemoryDisabled else { return }
        let trimmed = rawQuery.trimmingCharacters(in: .whitespacesAndNewlines)
        if !force, trimmed == activeQuery, searchError == nil { return }
        manualRefreshTask?.cancel()
        manualRefreshTask = nil
        loadGeneration += 1
        let generation = loadGeneration
        activeQuery = trimmed
        searchError = nil
        isSearching = true
        isLoadingMore = false
        defer {
            if generation == loadGeneration {
                isSearching = false
            }
        }
        do {
            let page = try await client.listMemories(
                characterId: characterId,
                limit: Self.defaultPageSize,
                offset: 0,
                q: trimmed.isEmpty ? nil : trimmed
            )
            guard generation == loadGeneration else { return }
            let rawCount = page.items.count
            items = Self.deduplicated(page.items.compactMap(MemoryItem.init))
            nextOffset = Int32(rawCount)
            if trimmed.isEmpty {
                totalCount = Int(page.total)
                searchResultCount = 0
                hasMore = rawCount > 0 && Int(nextOffset) < totalCount
            } else {
                searchResultCount = Int(page.total)
                hasMore = rawCount > 0 && Int(nextOffset) < searchResultCount
            }
        } catch APIError.unauthenticated {
            guard generation == loadGeneration else { return }
            onSessionExpired()
        } catch {
            guard generation == loadGeneration else { return }
            searchError = "搜索暂时没响应，请重试"
        }
    }

    /// 完整记忆列表分页加载(预览模式 `pageLimit != nil` 直接返回)。
    /// 按上游原始条目数推进 offset，即使某页全是被过滤掉的 `invalidated` 条目也能顺畅续拉。
    func loadMoreIfAvailable() async {
        guard pageLimit == nil, phase == .loaded, !isMemoryDisabled, !isSearching, hasMore, !isLoadingMore else { return }
        let generation = loadGeneration
        let query = activeQuery.isEmpty ? nil : activeQuery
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
                    q: query
                )
                guard generation == loadGeneration else { return }
                let rawCount = page.items.count
                let currentTotal = Int(page.total)
                if query == nil {
                    totalCount = currentTotal
                } else {
                    searchResultCount = currentTotal
                }
                guard rawCount > 0 else {
                    hasMore = false
                    return
                }
                nextOffset += Int32(rawCount)
                hasMore = Int(nextOffset) < currentTotal
                let fresh = page.items.compactMap(MemoryItem.init).filter { seen.insert($0.id).inserted }
                if !fresh.isEmpty {
                    items.append(contentsOf: fresh)
                    return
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

    /// 删除(P7:二次确认后执行):PATCH 作废,本地即时移除 + toast。
    func delete(_ item: MemoryItem) async {
        do {
            try await client.invalidateMemory(characterId: characterId, memoryId: item.id)
            items.removeAll { $0.id == item.id }
            totalCount = max(0, totalCount - 1)
            if !activeQuery.isEmpty {
                searchResultCount = max(0, searchResultCount - 1)
            }
            toast = BBToastMessage("已删除")
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            toast = BBToastMessage("没删掉，请稍后再试", isError: true)
        }
    }

    /// 「告诉 TA 要记住的事」：手动写入一条记忆（归因当前身份）。
    /// retain 是异步的（202 已受理）：成功 toast 后在 1.5s 与 3.5s（若条数未变）
    /// 各做一次静默补刷新，不做无限轮询。返回是否受理，供 sheet 决定是否 dismiss。
    func addManualMemory(content: String, userProfileId: String) async -> Bool {
        let previousItemCount = items.count
        let previousTotalCount = totalCount
        do {
            try await client.createManualMemory(
                characterId: characterId,
                content: content,
                userProfileId: userProfileId
            )
            toast = BBToastMessage("好，TA 会记住的")
            manualRefreshTask?.cancel()
            manualRefreshTask = Task {
                await refreshAfterManualSubmit(
                    previousItemCount: previousItemCount,
                    previousTotalCount: previousTotalCount
                )
            }
            return true
        } catch APIError.unauthenticated {
            onSessionExpired()
            return false
        } catch {
            // 失败原因由 ManualMemorySheet 内联呈现，不在被弹层遮住的父列表弹 toast。
            return false
        }
    }

    /// 手动提交后的延迟补刷新：1.5s 刷一次；若条数未变化，再等 2.0s（总计 3.5s）补刷一次。
    /// 静默执行（不动三态 / 不闪骨架），失败就等下次手动刷新。
    private func refreshAfterManualSubmit(previousItemCount: Int, previousTotalCount: Int) async {
        let generation = loadGeneration
        try? await Task.sleep(for: .seconds(1.5))
        guard !Task.isCancelled, !isMemoryDisabled, generation == loadGeneration else { return }
        let changed = await silentReloadFirstPage(
            generation: generation,
            previousItemCount: previousItemCount,
            previousTotalCount: previousTotalCount
        )
        guard !changed else { return }
        try? await Task.sleep(for: .seconds(2.0))
        guard !Task.isCancelled, !isMemoryDisabled, generation == loadGeneration else { return }
        _ = await silentReloadFirstPage(
            generation: generation,
            previousItemCount: previousItemCount,
            previousTotalCount: previousTotalCount
        )
    }

    private func silentReloadFirstPage(
        generation: Int,
        previousItemCount: Int,
        previousTotalCount: Int
    ) async -> Bool {
        guard activeQuery.isEmpty else { return true }
        do {
            let pageSize = pageLimit ?? Self.defaultPageSize
            let page = try await client.listMemories(characterId: characterId, limit: pageSize, offset: 0, q: nil)
            guard !Task.isCancelled, generation == loadGeneration else { return true }
            let rawCount = page.items.count
            let refreshed = Self.deduplicated(page.items.compactMap(MemoryItem.init))
            items = refreshed
            nextOffset = Int32(rawCount)
            totalCount = Int(page.total)
            if pageLimit == nil {
                hasMore = rawCount > 0 && Int(nextOffset) < totalCount
            } else {
                hasMore = false
            }
            phase = .loaded
            return refreshed.count != previousItemCount || totalCount != previousTotalCount
        } catch {
            // 静默：用户下拉刷新仍可取到。
            return false
        }
    }

    private static func deduplicated(_ items: [MemoryItem]) -> [MemoryItem] {
        var seen = Set<String>()
        return items.filter { seen.insert($0.id).inserted }
    }
}
