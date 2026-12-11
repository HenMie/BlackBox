import SwiftUI
import Networking
import OpenAPIRuntime
import DesignSystem

/// 用量统计页：支持按月切换、按场景分布统计、按场景筛选明细流水，以及缓存读取/写入展示。
/// 数字一律等宽数字样式，不给数值加 `~` 前缀。
struct UsageView: View {
    @State private var store: UsageStore

    init(store: UsageStore) {
        _store = State(initialValue: store)
    }

    var body: some View {
        content
            .bbPaperBackdrop()
            .navigationTitle("用量统计")
            .navigationBarTitleDisplayMode(.inline)
            // 二级页:push 进来时隐藏底部 Tab 栏(返回时 SwiftUI 自动恢复)。
            .toolbar(.hidden, for: .tabBar)
            .task { await store.load() }
    }

    @ViewBuilder
    private var content: some View {
        switch store.phase {
        case .loading:
            skeleton
        case .failed:
            ScrollView {
                VStack(spacing: 16) {
                    monthSwitcherBar
                    BBEmptyState(
                        title: "没加载出来",
                        actionTitle: "点这里重试"
                    ) {
                        Task { await store.load() }
                    }
                }
                .padding(.horizontal, 16)
                .padding(.vertical, 20)
                .bbReadableWidth(760)
            }
            .refreshable { await store.load() }
        case .loaded:
            loaded
        }
    }

    private var skeleton: some View {
        VStack(spacing: 20) {
            RoundedRectangle(cornerRadius: 16, style: .continuous)
                .fill(Color.bbSeparator)
                .frame(height: 120)
            VStack(spacing: 10) {
                ForEach(0 ..< 4, id: \.self) { _ in
                    RoundedRectangle(cornerRadius: 12, style: .continuous)
                        .fill(Color.bbSeparator)
                        .frame(height: 56)
                }
            }
            Spacer()
        }
        .padding(.horizontal, 16)
        .padding(.top, 20)
        .bbReadableWidth(760)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("正在加载用量统计")
    }

    private var loaded: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                monthSwitcherBar

                if store.isEmpty && store.selectedTaskFilter == .all {
                    BBEmptyState(
                        title: "\(store.monthTitle)还没有消耗记录",
                        message: "和 TA 聊过几句后，这里会出现用量"
                    )
                    .padding(.top, 24)
                } else {
                    UsageSummaryCard(
                        periodTitle: store.selectedMonthOffset == 0 ? "本月消耗" : "\(store.monthTitle)消耗",
                        totalTokens: store.monthTokens,
                        promptTokens: store.monthPromptTokens,
                        completionTokens: store.monthCompletionTokens,
                        cacheReadTokens: store.monthCacheReadTokens,
                        cacheWriteTokens: store.monthCacheWriteTokens,
                        estimatedCost: store.monthCost
                    )

                    if !store.taskBreakdown.isEmpty {
                        BBSectionHeader(title: "按场景分布")
                        UsageBreakdownCard(items: store.taskBreakdown)
                    }

                    BBSectionHeader(title: "消耗明细")
                    taskFilterRibbon

                    if store.history.isEmpty && !store.loadMoreFailed {
                        Text(store.selectedTaskFilter == .all
                             ? "这个月没有明细记录"
                             : "这个月在「\(store.selectedTaskFilter.title)」场景下没有记录")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                            .frame(maxWidth: .infinity, alignment: .center)
                            .padding(.vertical, 24)
                    } else {
                        LazyVStack(spacing: 10) {
                            ForEach(store.history, id: \.id) { entry in
                                UsageHistoryRow(entry: entry, timeZone: store.timeZone)
                            }
                            loadMoreRow
                        }
                    }
                }
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 20)
            .bbReadableWidth(760)
        }
        .refreshable { await store.load() }
    }

    private var monthSwitcherBar: some View {
        HStack {
            Button {
                Task { await store.selectPreviousMonth() }
            } label: {
                Image(systemName: "chevron.left")
                    .font(.body.weight(.medium))
                    .foregroundStyle(Color.bbInk)
                    .frame(width: 44, height: 44)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel("上一个月")

            Spacer()

            Text(store.monthTitle)
                .font(.bbListTitle)
                .monospacedDigit()
                .foregroundStyle(Color.bbInk)

            Spacer()

            Button {
                Task { await store.selectNextMonth() }
            } label: {
                Image(systemName: "chevron.right")
                    .font(.body.weight(.medium))
                    .foregroundStyle(store.canGoNextMonth ? Color.bbInk : Color.bbSubtext.opacity(0.35))
                    .frame(width: 44, height: 44)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .disabled(!store.canGoNextMonth)
            .accessibilityLabel("下一个月")
        }
        .padding(.horizontal, 8)
        .bbCardSurface(cornerRadius: 14)
    }

    private var taskFilterRibbon: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                ForEach(UsageStore.TaskFilter.allCases) { filter in
                    let isSelected = store.selectedTaskFilter == filter
                    Button {
                        Task { await store.selectTaskFilter(filter) }
                    } label: {
                        Text(filter.title)
                            .font(.bbCaption.weight(isSelected ? .medium : .regular))
                            .foregroundStyle(isSelected ? Color.bbOnAccent : Color.bbInk)
                            .padding(.horizontal, 12)
                            .padding(.vertical, 7)
                            .background(
                                isSelected ? Color.bbAccent : Color.bbCard,
                                in: Capsule()
                            )
                            .overlay {
                                if !isSelected {
                                    Capsule().strokeBorder(Color.bbSeparator, lineWidth: 0.5)
                                }
                            }
                            .frame(minHeight: 44)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityAddTraits(isSelected ? .isSelected : [])
                }
            }
        }
    }

    /// 分页尾行:加载更多 / 加载中 / 行内重试;到底就不显示。
    @ViewBuilder
    private var loadMoreRow: some View {
        if store.loadMoreFailed {
            Button {
                Task { await store.loadMoreHistory() }
            } label: {
                Label("没加载出来，点这里重试", systemImage: "arrow.clockwise")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(maxWidth: .infinity, minHeight: 44)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
        } else if store.isLoadingMore {
            ProgressView()
                .controlSize(.small)
                .frame(maxWidth: .infinity, minHeight: 44)
        } else if !store.historyExhausted {
            Button {
                Task { await store.loadMoreHistory() }
            } label: {
                Text("加载更多")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbAccent)
                    .frame(maxWidth: .infinity, minHeight: 44)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
        }
    }
}

/// 月度总览卡:tokens 总数(输入/输出拆分 + 可选缓存命中)+ 估算费用。
/// 费用为后端按 preset 定价折算的估算值,币种未提供,故不带币种符号。
struct UsageSummaryCard: View {
    var periodTitle: String = "本月消耗"
    let totalTokens: Int64
    let promptTokens: Int64
    let completionTokens: Int64
    var cacheReadTokens: Int64 = 0
    var cacheWriteTokens: Int64 = 0
    let estimatedCost: Double

    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text(periodTitle)
                .font(.bbCaption)
                .foregroundStyle(Color.bbSubtext)
            HStack(alignment: .firstTextBaseline, spacing: 6) {
                Text(UsageFormatting.tokenCount(totalTokens))
                    .font(.bbLargeTitle)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbInk)
                Text("Token")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }
            if dynamicTypeSize.isAccessibilitySize {
                VStack(alignment: .leading, spacing: 6) {
                    Label("输入 \(UsageFormatting.tokenCount(promptTokens))", systemImage: "arrow.up")
                    Label("输出 \(UsageFormatting.tokenCount(completionTokens))", systemImage: "arrow.down")
                }
                .font(.bbCaption)
                .monospacedDigit()
                .foregroundStyle(Color.bbSubtext)
            } else {
                HStack(spacing: 16) {
                    Label("输入 \(UsageFormatting.tokenCount(promptTokens))", systemImage: "arrow.up")
                    Label("输出 \(UsageFormatting.tokenCount(completionTokens))", systemImage: "arrow.down")
                }
                .font(.bbCaption)
                .monospacedDigit()
                .foregroundStyle(Color.bbSubtext)
            }
            if cacheReadTokens > 0 || cacheWriteTokens > 0 {
                let parts = [
                    cacheReadTokens > 0 ? "缓存读取 \(UsageFormatting.tokenCount(cacheReadTokens))" : nil,
                    cacheWriteTokens > 0 ? "缓存写入 \(UsageFormatting.tokenCount(cacheWriteTokens))" : nil
                ].compactMap { $0 }
                Text(parts.joined(separator: " · "))
                    .font(.bbCaption)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbSubtext)
            }
            if estimatedCost > 0 {
                HStack(spacing: 6) {
                    Text("参考费用")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                    Text(UsageFormatting.cost(estimatedCost))
                        .font(.bbListTitle)
                        .monospacedDigit()
                        .foregroundStyle(Color.bbInk)
                }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, 16)
        .padding(.vertical, 16)
        .bbCardSurface(cornerRadius: 16)
        .accessibilityElement(children: .combine)
    }
}

/// 按场景分布汇总卡。
struct UsageBreakdownCard: View {
    let items: [UsageStore.TaskBreakdownItem]

    var body: some View {
        VStack(spacing: 0) {
            ForEach(Array(items.enumerated()), id: \.element.id) { index, item in
                HStack(spacing: 12) {
                    Text(item.label)
                        .font(.bbListTitle)
                        .foregroundStyle(Color.bbInk)
                    Spacer(minLength: 8)
                    VStack(alignment: .trailing, spacing: 2) {
                        Text("\(UsageFormatting.tokenCount(item.totalTokens)) Token")
                            .font(.bbCaption)
                            .monospacedDigit()
                            .foregroundStyle(Color.bbInk)
                        if item.estimatedCost > 0 {
                            Text("参考费用 \(UsageFormatting.cost(item.estimatedCost))")
                                .font(.caption2)
                                .monospacedDigit()
                                .foregroundStyle(Color.bbSubtext)
                        }
                    }
                }
                .padding(.horizontal, 14)
                .padding(.vertical, 11)
                .accessibilityElement(children: .combine)

                if index < items.count - 1 {
                    BBRowDivider()
                }
            }
        }
        .bbCardSurface(cornerRadius: 14)
    }
}

/// 明细行:任务类型 · 模型 / 时间 + 右侧 tokens、缓存信息与估算费用。
struct UsageHistoryRow: View {
    let entry: Components.Schemas.TokenUsageEntry
    var timeZone: TimeZone = .current

    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    var body: some View {
        Group {
            if dynamicTypeSize.isAccessibilitySize {
                VStack(alignment: .leading, spacing: 6) {
                    titleBlock
                    metricsBlock(alignment: .leading)
                }
            } else {
                HStack(spacing: 12) {
                    titleBlock
                    Spacer(minLength: 8)
                    metricsBlock(alignment: .trailing)
                }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, 14)
        .padding(.vertical, 12)
        .bbCardSurface(cornerRadius: 14)
        .accessibilityElement(children: .combine)
    }

    private var cacheSummary: String? {
        let parts = [
            entry.cacheReadPromptTokens > 0 ? "缓存读 \(UsageFormatting.tokenCount(Int64(entry.cacheReadPromptTokens)))" : nil,
            entry.cacheWritePromptTokens > 0 ? "缓存写 \(UsageFormatting.tokenCount(Int64(entry.cacheWritePromptTokens)))" : nil
        ].compactMap { $0 }
        return parts.isEmpty ? nil : parts.joined(separator: " · ")
    }

    private var titleBlock: some View {
        VStack(alignment: .leading, spacing: 3) {
            Text("\(UsageFormatting.taskTypeLabel(entry.taskType)) · \(entry.model)")
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
                .lineLimit(2)
            Text(UsageFormatting.entryTimestamp(entry.createdAt, timeZone: timeZone))
                .font(.bbCaption)
                .monospacedDigit()
                .foregroundStyle(Color.bbSubtext)
            if let cacheSummary {
                Text(cacheSummary)
                    .font(.caption2)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbSubtext)
            }
        }
    }

    private func metricsBlock(alignment: HorizontalAlignment) -> some View {
        VStack(alignment: alignment, spacing: 3) {
            Text("\(UsageFormatting.tokenCount(Int64(entry.totalTokens))) Token")
                .font(.bbCaption)
                .monospacedDigit()
                .foregroundStyle(Color.bbInk)
            if entry.estimatedCost > 0 {
                Text("参考费用 \(UsageFormatting.cost(entry.estimatedCost))")
                    .font(.bbCaption)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbSubtext)
            }
        }
    }
}

/// 用量页数字 / 文案格式化(纯函数)。
enum UsageFormatting {
    /// 千分位整数(等宽数字在视图上叠加)。
    static func tokenCount(_ value: Int64) -> String {
        let formatter = NumberFormatter()
        formatter.numberStyle = .decimal
        formatter.groupingSeparator = ","
        return formatter.string(from: NSNumber(value: value)) ?? "\(value)"
    }

    /// 估算费用:最多 4 位小数,去掉多余的尾零;不带币种符号(后端未给币种)。
    static func cost(_ value: Double) -> String {
        var text = String(format: "%.4f", value)
        while text.hasSuffix("0") { text.removeLast() }
        if text.hasSuffix(".") { text.removeLast() }
        return text
    }

    /// 明细行时间戳（严格按用户所选时区格式化）。
    static func entryTimestamp(
        _ date: Date,
        now: Date = .now,
        timeZone: TimeZone = .current
    ) -> String {
        ConversationTimeFormatter.string(for: date, now: now, timeZone: timeZone)
    }

    /// task_type → 中文标签（未识别类型统一兜底「其他」，不泄露原始标识）。
    static func taskTypeLabel(_ taskType: String) -> String {
        switch taskType {
        case "main_chat": return "对话"
        case "diary": return "日记"
        case "moment": return "动态"
        case "moment_reply": return "动态回复"
        case "sticker_auto_tag": return "贴纸标签"
        default: return "其他"
        }
    }
}

/// 用量数据层：按月汇总（支持上/下月切换 + 按场景分布）+ 明细流水（按月 + 场景筛选 + offset 分页）。
@Observable
@MainActor
final class UsageStore {
    enum Phase: Equatable {
        case loading
        case loaded
        case failed
    }

    enum TaskFilter: String, CaseIterable, Identifiable {
        case all
        case mainChat = "main_chat"
        case diary
        case moment
        case momentReply = "moment_reply"
        case stickerAutoTag = "sticker_auto_tag"

        var id: String { rawValue }

        var apiValue: String? {
            self == .all ? nil : rawValue
        }

        var title: String {
            switch self {
            case .all: "全部"
            case .mainChat: "对话"
            case .diary: "日记"
            case .moment: "动态"
            case .momentReply: "动态回复"
            case .stickerAutoTag: "贴纸标签"
            }
        }
    }

    struct TaskBreakdownItem: Identifiable, Equatable {
        let taskType: String
        let label: String
        let totalTokens: Int64
        let estimatedCost: Double

        var id: String { taskType }
    }

    private static let historyPageSize: Int32 = 20

    private let client: BlackBoxClient
    let timeZone: TimeZone
    private let onSessionExpired: () -> Void

    private(set) var phase: Phase = .loading
    private(set) var selectedMonthOffset = 0
    private(set) var selectedTaskFilter: TaskFilter = .all
    private(set) var monthTokens: Int64 = 0
    private(set) var monthPromptTokens: Int64 = 0
    private(set) var monthCompletionTokens: Int64 = 0
    private(set) var monthCacheReadTokens: Int64 = 0
    private(set) var monthCacheWriteTokens: Int64 = 0
    private(set) var monthCost: Double = 0
    private(set) var taskBreakdown: [TaskBreakdownItem] = []
    private(set) var history: [Components.Schemas.TokenUsageEntry] = []
    private(set) var historyExhausted = false
    private(set) var isLoadingMore = false
    /// "加载更多"失败（行内重试）；首屏失败走整页 failed。
    private(set) var loadMoreFailed = false
    private var loadGeneration = 0

    var canGoNextMonth: Bool { selectedMonthOffset < 0 }

    var monthTitle: String {
        Self.monthRange(monthOffset: selectedMonthOffset, timeZone: timeZone).title
    }

    /// 空态：所选月份没有汇总且没有任何明细。
    var isEmpty: Bool {
        monthTokens == 0 && history.isEmpty
    }

    init(
        client: BlackBoxClient,
        timeZone: TimeZone = .current,
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.timeZone = timeZone
        self.onSessionExpired = onSessionExpired
    }

    func selectPreviousMonth() async {
        selectedMonthOffset -= 1
        await load()
    }

    func selectNextMonth() async {
        guard canGoNextMonth else { return }
        selectedMonthOffset += 1
        await load()
    }

    func selectTaskFilter(_ filter: TaskFilter) async {
        guard filter != selectedTaskFilter else { return }
        selectedTaskFilter = filter
        await reloadHistoryOnly()
    }

    func load() async {
        loadGeneration &+= 1
        let generation = loadGeneration
        phase = .loading
        isLoadingMore = false
        loadMoreFailed = false
        let month = Self.monthRange(monthOffset: selectedMonthOffset, timeZone: timeZone)
        let filterValue = selectedTaskFilter.apiValue
        do {
            async let summaryResult = client.tokenUsageSummary(fromDate: month.from, toDate: month.to)
            async let historyResult = client.tokenUsageHistory(
                fromDate: month.from,
                toDate: month.to,
                taskType: filterValue,
                limit: Self.historyPageSize,
                offset: 0
            )
            let (summary, history) = try await (summaryResult, historyResult)
            guard generation == loadGeneration else { return }
            monthTokens = summary.reduce(0) { $0 + $1.totalTokens }
            monthPromptTokens = summary.reduce(0) { $0 + $1.promptTokens }
            monthCompletionTokens = summary.reduce(0) { $0 + $1.completionTokens }
            monthCacheReadTokens = summary.reduce(0) { $0 + $1.cacheReadPromptTokens }
            monthCacheWriteTokens = summary.reduce(0) { $0 + $1.cacheWritePromptTokens }
            monthCost = summary.reduce(0) { $0 + $1.estimatedCost }
            taskBreakdown = Self.aggregateByTaskType(summary)
            self.history = history
            historyExhausted = history.count < Self.historyPageSize
            loadMoreFailed = false
            phase = .loaded
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard generation == loadGeneration else { return }
            onSessionExpired()
        } catch {
            guard generation == loadGeneration else { return }
            phase = .failed
        }
    }

    private func reloadHistoryOnly() async {
        loadGeneration &+= 1
        let generation = loadGeneration
        let month = Self.monthRange(monthOffset: selectedMonthOffset, timeZone: timeZone)
        let filterValue = selectedTaskFilter.apiValue
        isLoadingMore = true
        loadMoreFailed = false
        defer {
            if generation == loadGeneration {
                isLoadingMore = false
            }
        }
        do {
            let page = try await client.tokenUsageHistory(
                fromDate: month.from,
                toDate: month.to,
                taskType: filterValue,
                limit: Self.historyPageSize,
                offset: 0
            )
            guard generation == loadGeneration else { return }
            history = page
            historyExhausted = page.count < Self.historyPageSize
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard generation == loadGeneration else { return }
            onSessionExpired()
        } catch {
            guard generation == loadGeneration else { return }
            loadMoreFailed = true
        }
    }

    func loadMoreHistory() async {
        guard !isLoadingMore, !historyExhausted else { return }
        let generation = loadGeneration
        let month = Self.monthRange(monthOffset: selectedMonthOffset, timeZone: timeZone)
        let filterValue = selectedTaskFilter.apiValue
        isLoadingMore = true
        loadMoreFailed = false
        defer {
            if generation == loadGeneration {
                isLoadingMore = false
            }
        }
        do {
            let page = try await client.tokenUsageHistory(
                fromDate: month.from,
                toDate: month.to,
                taskType: filterValue,
                limit: Self.historyPageSize,
                offset: Int32(history.count)
            )
            guard generation == loadGeneration else { return }
            history.append(contentsOf: page)
            historyExhausted = page.count < Self.historyPageSize
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard generation == loadGeneration else { return }
            onSessionExpired()
        } catch {
            guard generation == loadGeneration else { return }
            loadMoreFailed = true
        }
    }

    /// 按 task_type 聚合汇总列表，按总 Token 降序排列。
    static func aggregateByTaskType(_ summary: [Components.Schemas.TokenUsageSummary]) -> [TaskBreakdownItem] {
        var totals: [String: (tokens: Int64, cost: Double)] = [:]
        for item in summary {
            let current = totals[item.taskType] ?? (0, 0)
            totals[item.taskType] = (current.tokens + item.totalTokens, current.cost + item.estimatedCost)
        }
        return totals
            .filter { $0.value.tokens > 0 }
            .map { key, value in
                TaskBreakdownItem(
                    taskType: key,
                    label: UsageFormatting.taskTypeLabel(key),
                    totalTokens: value.tokens,
                    estimatedCost: value.cost
                )
            }
            .sorted { ($0.totalTokens, $0.taskType) > ($1.totalTokens, $1.taskType) }
    }

    /// 偏移月份的 YYYY-MM-DD 闭区间与展示标题（0 = 当月截止今天；<0 = 历史整月）。
    static func monthRange(
        monthOffset: Int,
        now: Date = .now,
        timeZone: TimeZone = .current
    ) -> (from: String, to: String, title: String) {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        let formatter = DateFormatter()
        formatter.calendar = calendar
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.timeZone = timeZone
        formatter.dateFormat = "yyyy-MM-dd"

        let currentStart = calendar.date(from: calendar.dateComponents([.year, .month], from: now)) ?? now
        let targetStart = calendar.date(byAdding: .month, value: min(monthOffset, 0), to: currentStart) ?? currentStart
        let targetComponents = calendar.dateComponents([.year, .month], from: targetStart)
        let title = "\(targetComponents.year ?? 0)年\(targetComponents.month ?? 0)月"

        let endDate: Date
        if monthOffset >= 0 {
            endDate = now
        } else if let nextMonthStart = calendar.date(byAdding: .month, value: 1, to: targetStart),
                  let lastDay = calendar.date(byAdding: .day, value: -1, to: nextMonthStart) {
            endDate = lastDay
        } else {
            endDate = targetStart
        }
        return (formatter.string(from: targetStart), formatter.string(from: endDate), title)
    }

    /// 本月 YYYY-MM-DD 闭区间（按所选时区日历计算）。
    static func currentMonthRange(now: Date = .now, timeZone: TimeZone = .current) -> (from: String, to: String) {
        let range = monthRange(monthOffset: 0, now: now, timeZone: timeZone)
        return (range.from, range.to)
    }
}

#Preview("浅色") {
    NavigationStack {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                UsageSummaryCard(
                    totalTokens: 128_540,
                    promptTokens: 96_300,
                    completionTokens: 32_240,
                    cacheReadTokens: 18_400,
                    estimatedCost: 1.0823
                )
                BBSectionHeader(title: "消耗明细")
                UsageHistoryRow(entry: .preview(taskType: "main_chat", model: "gpt-5.6-terra", totalTokens: 1234, cost: 0.0123))
                UsageHistoryRow(entry: .preview(taskType: "diary", model: "claude-sonnet-4", totalTokens: 860, cost: 0.004))
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 20)
        }
        .bbPaperBackdrop()
        .navigationTitle("用量统计")
        .navigationBarTitleDisplayMode(.inline)
    }
    .preferredColorScheme(.light)
}

#Preview("深色") {
    NavigationStack {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                UsageSummaryCard(totalTokens: 128_540, promptTokens: 96_300, completionTokens: 32_240, estimatedCost: 1.0823)
                BBSectionHeader(title: "消耗明细")
                UsageHistoryRow(entry: .preview(taskType: "main_chat", model: "gpt-5.6-terra", totalTokens: 1234, cost: 0.0123))
                UsageHistoryRow(entry: .preview(taskType: "diary", model: "claude-sonnet-4", totalTokens: 860, cost: 0.004))
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 20)
        }
        .bbPaperBackdrop()
        .navigationTitle("用量统计")
        .navigationBarTitleDisplayMode(.inline)
    }
    .preferredColorScheme(.dark)
}

#Preview("空态") {
    BBEmptyState(
        title: "还没有消耗记录",
        message: "和 TA 聊过几句后，这里会出现用量"
    )
    .preferredColorScheme(.light)
}

private extension Components.Schemas.TokenUsageEntry {
    static func preview(taskType: String, model: String, totalTokens: Int32, cost: Double) -> Self {
        let effectiveConfig = (try? JSONDecoder().decode(
            OpenAPIValueContainer.self,
            from: Data(#"{"provider":"openai","model":"\#(model)","max_output_tokens":4096,"thinking_mode":"auto"}"#.utf8)
        )) ?? nil
        return .init(
            cacheReadPromptTokens: 0,
            cacheWritePromptTokens: 0,
            completionTokens: totalTokens / 2,
            createdAt: .now,
            effectiveConfig: effectiveConfig,
            estimatedCost: cost,
            id: UUID().uuidString,
            model: model,
            promptTokens: totalTokens / 2,
            provider: "openai",
            taskType: taskType,
            totalTokens: totalTokens
        )
    }
}
