import Foundation
import Networking

protocol DiaryTransporting: Sendable {
    func listDiaryEntries(characterId: String, from: String, to: String) async throws -> Components.Schemas.DiaryListResponse
    func listDiaryEntries(characterId: String, from: String, to: String, q: String?) async throws -> Components.Schemas.DiaryListResponse
    func recentDiaryEntries(characterId: String) async throws -> [Components.Schemas.DiaryPreviewResponse]
    func diaryEntry(characterId: String, date: String) async throws -> Components.Schemas.DiaryEntryResponse
    func retryDiaryMemorySync(entryId: String) async throws -> Components.Schemas.DiaryEntryResponse
    func deleteDiaryEntry(entryId: String) async throws
}

extension DiaryTransporting {
    func listDiaryEntries(characterId: String, from: String, to: String, q: String?) async throws -> Components.Schemas.DiaryListResponse {
        try await listDiaryEntries(characterId: characterId, from: from, to: to)
    }
    func deleteDiaryEntry(entryId: String) async throws {}
}

extension BlackBoxClient: DiaryTransporting {
    func listDiaryEntries(characterId: String, from: String, to: String) async throws -> Components.Schemas.DiaryListResponse {
        try await listDiaryEntries(characterId: characterId, from: from, to: to, q: nil)
    }
}

/// 日记正文与服务端同步状态，来自列表或按日期读取接口。
struct DiaryEntrySummary: Identifiable, Equatable, Hashable {
    let id: String
    /// entry_date 原文(YYYY-MM-DD)。
    let date: String
    let content: String
    let createdAt: Date
    /// 记忆同步状态(pending/processing/completed/failed;五期 Hindsight 降级)。
    let memorySyncStatus: String
    let memorySyncError: String?

    init(_ response: Components.Schemas.DiaryEntryResponse) {
        id = response.id
        date = response.entryDate
        content = response.content
        createdAt = response.createdAt
        memorySyncStatus = response.memorySyncStatus
        memorySyncError = response.memorySyncError
    }

    /// Preview / 测试用。
    init(id: String, date: String, content: String, createdAt: Date = .now, memorySyncStatus: String = "completed") {
        self.id = id
        self.date = date
        self.content = content
        self.createdAt = createdAt
        self.memorySyncStatus = memorySyncStatus
        self.memorySyncError = nil
    }

    /// 卡片摘要:剥掉 Markdown 标记噪音(标题/引用/列表前缀),压成纯文本截断。
    var excerpt: String {
        Self.excerpt(from: content)
    }

    static func excerpt(from content: String) -> String {
        let plain = content
            .split(separator: "\n")
            .map { line -> String in
                var text = line.trimmingCharacters(in: .whitespaces)
                while text.hasPrefix("#") || text.hasPrefix(">") {
                    text = text.dropFirst().trimmingCharacters(in: .whitespaces)
                }
                if text.hasPrefix("- ") || text.hasPrefix("* ") {
                    text = String(text.dropFirst(2))
                }
                return text
            }
            .filter { !$0.isEmpty }
            .joined(separator: " ")
        return String(plain.prefix(140))
    }

    /// 预览卡片摘要：按字符上限干净截断并允许完整换行，避免大字体下触发 `.lineLimit` 文本裁切。
    static func previewSummary(_ raw: String, maxCharacters: Int) -> String {
        let normalized = raw
            .split(whereSeparator: \.isNewline)
            .map { $0.trimmingCharacters(in: .whitespaces) }
            .filter { !$0.isEmpty }
            .joined(separator: " ")
        guard normalized.count > maxCharacters else { return normalized }
        return String(normalized.prefix(maxCharacters)) + "…"
    }

    /// 展示用日期（"2026年8月20日"）；解析失败回退原文。
    var displayDate: String {
        Self.displayDate(for: date)
    }

    static func displayDate(for date: String) -> String {
        CalendarGrid.displayDate(date)
    }
}

@Observable
@MainActor
final class DiaryDetailStore {
    private let client: any DiaryTransporting
    private let characterId: String
    private let onSessionExpired: () -> Void
    private let onUpdate: (DiaryEntrySummary) -> Void
    private let sleep: () async throws -> Void
    private var observationGeneration = 0
    private var requestGeneration = 0
    private(set) var entry: DiaryEntrySummary
    private(set) var errorMessage: String?
    private(set) var retryErrorMessage: String?
    private(set) var isRetrying = false
    private(set) var observationRevision = 0

    init(
        entry: DiaryEntrySummary,
        characterId: String,
        client: any DiaryTransporting,
        sleep: @escaping () async throws -> Void = { try await Task.sleep(for: .seconds(2)) },
        onSessionExpired: @escaping () -> Void,
        onUpdate: @escaping (DiaryEntrySummary) -> Void = { _ in }
    ) {
        self.entry = entry
        self.characterId = characterId
        self.client = client
        self.sleep = sleep
        self.onSessionExpired = onSessionExpired
        self.onUpdate = onUpdate
    }

    func requestRefresh() { observationRevision &+= 1 }

    /// SwiftUI owns cancellation on background/disappearance; generations also fence late responses.
    func observe() async {
        guard !isRetrying else { return }
        observationGeneration &+= 1
        let generation = observationGeneration
        repeat {
            guard !Task.isCancelled, generation == observationGeneration else { return }
            guard await refresh(), ["pending", "processing"].contains(entry.memorySyncStatus) else { return }
            do { try await sleep() }
            catch is CancellationError { return }
            catch {
                guard !Task.isCancelled, generation == observationGeneration else { return }
                errorMessage = "同步状态刷新已中断，请重试"
                return
            }
        } while generation == observationGeneration
    }

    func invalidate() {
        observationGeneration &+= 1
        requestGeneration &+= 1
        isRetrying = false
    }

    private func refresh() async -> Bool {
        requestGeneration &+= 1
        let generation = requestGeneration
        do {
            let response = try await client.diaryEntry(characterId: characterId, date: entry.date)
            guard !Task.isCancelled, generation == requestGeneration else { return false }
            update(response)
            errorMessage = nil
            return true
        } catch is CancellationError {
            return false
        } catch APIError.unauthenticated {
            guard !Task.isCancelled, generation == requestGeneration else { return false }
            onSessionExpired()
        } catch {
            guard !Task.isCancelled, generation == requestGeneration else { return false }
            errorMessage = "日记状态未刷新，请重试"
        }
        return false
    }

    func retryMemorySync() async {
        guard !isRetrying else { return }
        observationGeneration &+= 1
        requestGeneration &+= 1
        let generation = requestGeneration
        isRetrying = true
        retryErrorMessage = nil
        defer { if generation == requestGeneration { isRetrying = false } }
        do {
            let response = try await client.retryDiaryMemorySync(entryId: entry.id)
            guard !Task.isCancelled, generation == requestGeneration else { return }
            update(response)
            errorMessage = nil
            requestRefresh()
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard !Task.isCancelled, generation == requestGeneration else { return }
            onSessionExpired()
        } catch {
            guard !Task.isCancelled, generation == requestGeneration else { return }
            retryErrorMessage = "记忆同步未成功，请重试"
        }
    }

    private func update(_ response: Components.Schemas.DiaryEntryResponse) {
        entry = DiaryEntrySummary(response)
        if entry.memorySyncStatus == "completed" { retryErrorMessage = nil }
        onUpdate(entry)
    }
}

struct DiaryEntryPreview: Identifiable, Equatable {
    let id: String
    let date: String
    let excerpt: String

    init(_ response: Components.Schemas.DiaryPreviewResponse) {
        id = response.id
        date = response.entryDate
        excerpt = DiaryEntrySummary.excerpt(from: response.excerpt)
    }

    var displayDate: String { DiaryEntrySummary.displayDate(for: date) }
}

/// 主页只读取最新三篇摘要，进入阅读页时再请求对应日期的完整正文。
@Observable
@MainActor
final class DiaryPreviewStore {
    private let client: any DiaryTransporting
    private let characterId: String
    private let onSessionExpired: () -> Void
    private var loadGeneration = 0
    private var detailGeneration = 0
    private(set) var phase: DiaryStore.Phase = .loading
    private(set) var entries: [DiaryEntryPreview] = []
    private(set) var errorMessage: String?
    private(set) var loadingEntryId: String?

    init(client: any DiaryTransporting, characterId: String, onSessionExpired: @escaping () -> Void) {
        self.client = client
        self.characterId = characterId
        self.onSessionExpired = onSessionExpired
    }

    func load() async {
        loadGeneration &+= 1
        let generation = loadGeneration
        do {
            let response = try await client.recentDiaryEntries(characterId: characterId)
            guard generation == loadGeneration else { return }
            entries = response.map(DiaryEntryPreview.init)
            phase = .loaded
            errorMessage = nil
        } catch APIError.unauthenticated {
            guard generation == loadGeneration else { return }
            onSessionExpired()
        } catch {
            guard generation == loadGeneration else { return }
            phase = entries.isEmpty ? .failed : .loaded
            errorMessage = "日记预览刷新失败，请重试"
        }
    }

    func open(_ preview: DiaryEntryPreview) async -> DiaryEntrySummary? {
        detailGeneration &+= 1
        let generation = detailGeneration
        loadingEntryId = preview.id
        defer { if generation == detailGeneration { loadingEntryId = nil } }
        do {
            let response = try await client.diaryEntry(characterId: characterId, date: preview.date)
            guard generation == detailGeneration else { return nil }
            errorMessage = nil
            return DiaryEntrySummary(response)
        } catch APIError.unauthenticated {
            guard generation == detailGeneration else { return nil }
            onSessionExpired()
        } catch {
            guard generation == detailGeneration else { return nil }
            errorMessage = "日记正文未加载，请再次打开"
        }
        return nil
    }

}

/// 日记按用户时区的月份读取；自动生成开关不影响历史阅读。
@Observable
@MainActor
final class DiaryStore {
    enum Phase: Equatable {
        case loading
        case loaded
        case failed
    }

    private let client: any DiaryTransporting
    private let characterId: String
    private let onSessionExpired: () -> Void
    private let now: () -> Date
    private var timeZone: TimeZone
    private var loadGeneration = 0
    private var followsCurrentMonth = true

    let diaryEnabled: Bool
    /// 记忆关闭时同步状态恒为 pending,不展示任何同步入口。
    let memoryEnabled: Bool
    private(set) var phase: Phase = .loading
    private(set) var entries: [DiaryEntrySummary] = []
    private(set) var year: Int
    private(set) var month: Int
    private(set) var searchQuery: String = ""
    private(set) var errorMessage: String?

    var monthPosition: MonthPosition {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        let today = now()
        let curYear = calendar.component(.year, from: today)
        let curMonth = calendar.component(.month, from: today)
        if year == curYear && month == curMonth { return .current }
        if year < curYear || (year == curYear && month < curMonth) { return .past }
        return .future
    }

    var isViewingCurrentMonth: Bool { monthPosition == .current }

    enum MonthPosition: Equatable {
        case past
        case current
        case future
    }

    /// 供「让 TA 补写这月日记」预填的默认日期（不超过今天）。
    func defaultWriteDate() -> Date {
        let today = now()
        if monthPosition == .current || monthPosition == .future {
            return today
        }
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        guard let first = calendar.date(from: DateComponents(year: year, month: month, day: 1)),
              let range = calendar.range(of: .day, in: .month, for: first),
              let last = calendar.date(from: DateComponents(year: year, month: month, day: range.count)) else {
            return today
        }
        return min(last, today)
    }

    /// 补写日期选择器允许的最大日期（永远不超过今天）。
    func writeDateRange() -> ClosedRange<Date> {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        let today = now()
        let fallbackStart = calendar.date(from: DateComponents(year: 1970, month: 1, day: 1)) ?? Date.distantPast
        if monthPosition == .past,
           let first = calendar.date(from: DateComponents(year: year, month: month, day: 1)),
           let range = calendar.range(of: .day, in: .month, for: first),
           let last = calendar.date(from: DateComponents(year: year, month: month, day: range.count)) {
            return first ... min(last, today)
        }
        return fallbackStart ... today
    }

    init(
        client: any DiaryTransporting,
        characterId: String,
        diaryEnabled: Bool,
        memoryEnabled: Bool = true,
        timeZone: TimeZone = .current,
        now: @escaping () -> Date = { .now },
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.characterId = characterId
        self.diaryEnabled = diaryEnabled
        self.memoryEnabled = memoryEnabled
        self.timeZone = timeZone
        self.now = now
        self.onSessionExpired = onSessionExpired
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        let today = now()
        self.year = calendar.component(.year, from: today)
        self.month = calendar.component(.month, from: today)
    }

    func load(timeZone: TimeZone? = nil) async {
        if let timeZone { self.timeZone = timeZone }
        if followsCurrentMonth {
            var calendar = Calendar(identifier: .gregorian)
            calendar.timeZone = self.timeZone
            let today = now()
            let newYear = calendar.component(.year, from: today)
            let newMonth = calendar.component(.month, from: today)
            if year != newYear || month != newMonth {
                entries = []
                phase = .loading
                year = newYear
                month = newMonth
            }
        }
        loadGeneration &+= 1
        let generation = loadGeneration
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = self.timeZone
        guard let firstDay = calendar.date(from: DateComponents(year: year, month: month, day: 1)),
              let days = calendar.range(of: .day, in: .month, for: firstDay) else {
            preconditionFailure("Invalid diary month: \(year)-\(month)")
        }
        let trimmedQuery = searchQuery.trimmingCharacters(in: .whitespacesAndNewlines)
        do {
            let list = try await client.listDiaryEntries(
                characterId: characterId,
                from: CalendarGrid.dateString(year: year, month: month, day: 1),
                to: CalendarGrid.dateString(year: year, month: month, day: days.count),
                q: trimmedQuery.isEmpty ? nil : trimmedQuery
            )
            guard generation == loadGeneration else { return }
            entries = list.entries.map(DiaryEntrySummary.init)
            errorMessage = nil
            phase = .loaded
        } catch APIError.unauthenticated {
            guard generation == loadGeneration else { return }
            onSessionExpired()
        } catch {
            guard generation == loadGeneration else { return }
            errorMessage = "日记刷新失败，请重试"
            phase = entries.isEmpty ? .failed : .loaded
        }
    }

    func setSearchQuery(_ query: String) async {
        let trimmed = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard trimmed != searchQuery else { return }
        searchQuery = trimmed
        await load()
    }

    func moveMonth(_ delta: Int) async {
        let next = CalendarGrid.adjacent(year: year, month: month, delta: delta)
        followsCurrentMonth = false
        year = next.year
        month = next.month
        entries = []
        errorMessage = nil
        phase = .loading
        await load()
    }

    func selectMonth(containing date: Date) async {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        let targetYear = calendar.component(.year, from: date)
        let targetMonth = calendar.component(.month, from: date)
        await moveMonth((targetYear - year) * 12 + targetMonth - month)
    }

    func jumpToCurrentMonth() async {
        followsCurrentMonth = true
        await load()
    }

    func noteUpdated(_ entry: DiaryEntrySummary) {
        guard entries.contains(where: { $0.id == entry.id }) else { return }
        loadGeneration &+= 1
        entries = entries.map { $0.id == entry.id ? entry : $0 }
    }

    func removeEntry(id: String) {
        loadGeneration &+= 1
        entries.removeAll { $0.id == id }
    }

}
