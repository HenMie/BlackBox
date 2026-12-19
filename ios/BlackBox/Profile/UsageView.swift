import SwiftUI
import Charts
import Networking
import OpenAPIRuntime
import DesignSystem

/// 用量统计页：支持按月切换、按场景分布统计、按场景筛选明细流水，以及缓存读取/写入展示。
/// 数字一律等宽数字样式，不给数值加 `~` 前缀。
struct UsageView: View {
    @State private var store: UsageStore
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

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
            .bbToast(Binding(
                get: { store.toast },
                set: { store.toast = $0 }
            ))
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
                        periodTitle: store.displayedMonthOffset == 0 ? "本月消耗" : "\(store.monthTitle)消耗",
                        totalTokens: store.monthTokens,
                        promptTokens: store.monthPromptTokens,
                        completionTokens: store.monthCompletionTokens,
                        cacheReadTokens: store.monthCacheReadTokens,
                        cacheWriteTokens: store.monthCacheWriteTokens,
                        estimatedCost: store.monthCost
                    )

                    if !store.dailyTrend.isEmpty && store.dailyTrend.contains(where: { $0.totalTokens > 0 }) {
                        BBSectionHeader(title: "每日趋势")
                        UsageDailyTrendChart(
                            points: store.dailyTrend,
                            timeZone: store.timeZone,
                            isCurrentMonth: store.displayedMonthOffset == 0,
                            reduceMotion: reduceMotion
                        )
                    }

                    if !store.taskBreakdown.isEmpty {
                        BBSectionHeader(title: "按场景分布")
                        UsageBreakdownCard(
                            items: store.taskBreakdown,
                            selectedTaskType: store.selectedTaskFilter.apiValue
                        ) { taskType in
                            guard let filter = UsageStore.TaskFilter(rawValue: taskType) else { return }
                            Task { await store.toggleTaskFilter(filter) }
                        }
                        .disabled(store.isRefreshing)
                    }

                    if !store.modelBreakdown.isEmpty {
                        HStack(alignment: .firstTextBaseline) {
                            BBSectionHeader(title: "按模型分布")
                            if !store.historyExhausted {
                                Spacer(minLength: 8)
                                Text("基于已加载记录")
                                    .font(.caption2)
                                    .foregroundStyle(Color.bbSubtext)
                                    .padding(.horizontal, 4)
                            }
                        }
                        UsageModelBreakdownCard(
                            items: store.modelBreakdown,
                            selectedModel: store.selectedModelFilter
                        ) { model in
                            store.toggleModelFilter(model)
                        }
                    }

                    BBSectionHeader(title: "消耗明细")
                    if store.hasActiveFilter {
                        activeFilterBar
                    }
                    taskFilterRibbon

                    if store.displayedHistory.isEmpty && !store.loadMoreFailed {
                        Text(emptyHistoryMessage)
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                            .frame(maxWidth: .infinity, alignment: .center)
                            .padding(.vertical, 24)
                    } else {
                        LazyVStack(spacing: 10) {
                            ForEach(store.displayedHistory, id: \.id) { entry in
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
        .refreshable { await store.refresh() }
        .animation(reduceMotion ? nil : .easeInOut(duration: 0.22), value: store.displayedMonthOffset)
    }

    private var emptyHistoryMessage: String {
        if let model = store.selectedModelFilter {
            return "当前筛选下没有「\(model)」的明细记录"
        }
        return store.selectedTaskFilter == .all
            ? "这个月没有明细记录"
            : "这个月在「\(store.selectedTaskFilter.title)」场景下没有记录"
    }

    private var activeFilterBar: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                if store.selectedTaskFilter != .all {
                    activeFilterChip(title: "场景：\(store.selectedTaskFilter.title)") {
                        Task { await store.selectTaskFilter(.all) }
                    }
                }
                if let model = store.selectedModelFilter {
                    activeFilterChip(title: "模型：\(model)") {
                        store.clearModelFilter()
                    }
                }
                Button {
                    Task { await store.clearAllFilters() }
                } label: {
                    Text("清除筛选")
                        .font(.bbCaption.weight(.medium))
                        .foregroundStyle(Color.bbAccent)
                        .padding(.horizontal, 10)
                        .frame(minHeight: 44)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
            }
        }
        .disabled(store.isRefreshing)
    }

    private func activeFilterChip(title: String, onClear: @escaping () -> Void) -> some View {
        Button(action: onClear) {
            HStack(spacing: 6) {
                Image(systemName: "line.3.horizontal.decrease.circle.fill")
                    .font(.caption)
                    .accessibilityHidden(true)
                Text(title)
                    .font(.bbCaption.weight(.medium))
                    .lineLimit(1)
                Image(systemName: "xmark.circle.fill")
                    .font(.caption)
                    .accessibilityHidden(true)
            }
            .foregroundStyle(Color.bbInk)
            .padding(.horizontal, 12)
            .padding(.vertical, 8)
            .frame(minHeight: 44)
            .background(Color.bbAccent.opacity(0.12), in: Capsule())
            .overlay {
                Capsule().strokeBorder(Color.bbAccent.opacity(0.45), lineWidth: 1)
            }
        }
        .buttonStyle(.plain)
        .accessibilityLabel("已筛选 \(title)，点按清除")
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

            HStack(spacing: 8) {
                Text(store.monthTitle)
                    .font(.bbListTitle)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbInk)
                if store.isRefreshing {
                    ProgressView()
                        .controlSize(.small)
                        .accessibilityLabel("正在加载所选月份用量")
                }
            }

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
        .disabled(store.isRefreshing)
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
            .disabled(store.isRefreshing)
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
            .disabled(store.isRefreshing)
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

/// 每日 Token 趋势柱状图（原生 SwiftUI Charts，暖纸风格）。
struct UsageDailyTrendChart: View {
    let points: [UsageStore.DailyUsagePoint]
    var timeZone: TimeZone = .current
    var isCurrentMonth: Bool = true
    let reduceMotion: Bool

    static func dayLabel(for date: Date, timeZone: TimeZone) -> String {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        return "\(calendar.component(.day, from: date))日"
    }

    static func summaryText(
        points: [UsageStore.DailyUsagePoint],
        isCurrentMonth: Bool
    ) -> String {
        let periodLabel = isCurrentMonth ? "本月" : "该月"
        let activeDayCount = points.filter { $0.totalTokens > 0 }.count
        let total = points.reduce(Int64(0)) { $0 + $1.totalTokens }
        if let peak = points.max(by: { $0.totalTokens < $1.totalTokens }), peak.totalTokens > 0 {
            return "\(periodLabel)共 \(activeDayCount) 天有消耗，总计 \(UsageFormatting.tokenCount(total)) Token，峰值 \(peak.label) 为 \(UsageFormatting.tokenCount(peak.totalTokens)) Token"
        }
        return "\(periodLabel)暂无消耗"
    }

    private var peakPoint: UsageStore.DailyUsagePoint? {
        points.max(by: { $0.totalTokens < $1.totalTokens })
    }

    private var activeDayCount: Int {
        points.filter { $0.totalTokens > 0 }.count
    }

    private var accessibilitySummary: String {
        Self.summaryText(points: points, isCurrentMonth: isCurrentMonth)
    }

    private var chartCalendar: Calendar {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        return calendar
    }

    var body: some View {
        let calendar = chartCalendar
        VStack(alignment: .leading, spacing: 10) {
            Chart(points) { point in
                BarMark(
                    x: .value("日期", point.date, unit: .day, calendar: calendar),
                    y: .value("Token", point.totalTokens)
                )
                .foregroundStyle(Color.bbAccent.opacity(point.totalTokens > 0 ? 0.85 : 0.15))
                .cornerRadius(3)
            }
            .environment(\.calendar, calendar)
            .environment(\.timeZone, timeZone)
            .chartXAxis {
                AxisMarks(
                    values: .stride(
                        by: .day,
                        count: max(1, points.count / 5),
                        calendar: calendar
                    )
                ) { value in
                    AxisGridLine().foregroundStyle(Color.bbSeparator.opacity(0.6))
                    AxisValueLabel {
                        if let date = value.as(Date.self) {
                            Text(Self.dayLabel(for: date, timeZone: timeZone))
                                .font(.caption2)
                                .monospacedDigit()
                                .foregroundStyle(Color.bbSubtext)
                        }
                    }
                }
            }
            .chartYAxis {
                AxisMarks(position: .leading, values: .automatic(desiredCount: 3)) { value in
                    AxisGridLine().foregroundStyle(Color.bbSeparator.opacity(0.5))
                    AxisValueLabel {
                        if let number = value.as(Double.self),
                           number.isFinite,
                           number >= 0,
                           number <= Double(Int64.max / 2)
                        {
                            Text(UsageFormatting.compactAxisTokenCount(Int64(number)))
                                .font(.caption2)
                                .monospacedDigit()
                                .foregroundStyle(Color.bbSubtext)
                        }
                    }
                }
            }
            .frame(height: 164)
            .animation(reduceMotion ? nil : .easeInOut(duration: 0.25), value: points)

            if let peak = peakPoint, peak.totalTokens > 0 {
                HStack {
                    Text("\(activeDayCount) 天有记录")
                    Spacer(minLength: 8)
                    Text("峰值 \(peak.label) · \(UsageFormatting.tokenCount(peak.totalTokens)) Token")
                }
                .font(.caption2)
                .monospacedDigit()
                .foregroundStyle(Color.bbSubtext)
            }
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 14)
        .bbCardSurface(cornerRadius: 16)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("每日 Token 趋势图")
        .accessibilityValue(accessibilitySummary)
    }
}

/// 按场景分布汇总卡：点按行可切换消耗明细的场景筛选（双通道选中态：勾选图标 + 描边 + 「已筛选」文字）。
struct UsageBreakdownCard: View {
    let items: [UsageStore.TaskBreakdownItem]
    var selectedTaskType: String? = nil
    var onSelect: ((String) -> Void)? = nil

    var body: some View {
        VStack(spacing: 0) {
            ForEach(Array(items.enumerated()), id: \.element.id) { index, item in
                let isSelected = selectedTaskType == item.taskType
                let isInteractive = onSelect != nil && UsageStore.TaskFilter(rawValue: item.taskType) != nil
                let rowBody = HStack(spacing: 12) {
                    if isSelected {
                        Image(systemName: "checkmark.circle.fill")
                            .font(.body)
                            .foregroundStyle(Color.bbAccent)
                            .accessibilityHidden(true)
                    }
                    VStack(alignment: .leading, spacing: 2) {
                        Text(item.label)
                            .font(.bbListTitle)
                            .foregroundStyle(Color.bbInk)
                        if isSelected {
                            Text("已筛选")
                                .font(.caption2.weight(.medium))
                                .foregroundStyle(Color.bbAccent)
                        }
                    }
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
                .frame(minHeight: 44)
                .background(isSelected ? Color.bbAccent.opacity(0.08) : Color.clear)
                .overlay {
                    if isSelected {
                        RoundedRectangle(cornerRadius: 10, style: .continuous)
                            .strokeBorder(Color.bbAccent.opacity(0.45), lineWidth: 1)
                            .padding(.horizontal, 4)
                            .padding(.vertical, 2)
                    }
                }
                .contentShape(Rectangle())

                if isInteractive, let onSelect {
                    Button {
                        onSelect(item.taskType)
                    } label: {
                        rowBody
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel("\(item.label)，\(UsageFormatting.tokenCount(item.totalTokens)) Token")
                    .accessibilityValue(isSelected ? "已筛选" : "未筛选")
                    .accessibilityHint(isSelected ? "点按取消筛选" : "点按按此场景筛选明细")
                    .accessibilityAddTraits(isSelected ? .isSelected : [])
                } else {
                    rowBody.accessibilityElement(children: .combine)
                }

                if index < items.count - 1 {
                    BBRowDivider()
                }
            }
        }
        .bbCardSurface(cornerRadius: 14)
    }
}

/// 按模型分布汇总卡（基于已加载明细统计）：点按切换明细的模型筛选。
struct UsageModelBreakdownCard: View {
    let items: [UsageStore.ModelBreakdownItem]
    var selectedModel: String? = nil
    let onSelect: (String) -> Void

    var body: some View {
        VStack(spacing: 0) {
            ForEach(Array(items.enumerated()), id: \.element.id) { index, item in
                let isSelected = selectedModel == item.model
                Button {
                    onSelect(item.model)
                } label: {
                    HStack(spacing: 12) {
                        if isSelected {
                            Image(systemName: "checkmark.circle.fill")
                                .font(.body)
                                .foregroundStyle(Color.bbAccent)
                                .accessibilityHidden(true)
                        }
                        VStack(alignment: .leading, spacing: 2) {
                            Text(item.model)
                                .font(.bbListTitle)
                                .foregroundStyle(Color.bbInk)
                                .lineLimit(1)
                            Text(isSelected ? "已筛选 · \(item.requestCount) 次调用" : "\(item.requestCount) 次调用")
                                .font(.caption2)
                                .monospacedDigit()
                                .foregroundStyle(isSelected ? Color.bbAccent : Color.bbSubtext)
                        }
                        Spacer(minLength: 8)
                        Text("\(UsageFormatting.tokenCount(item.totalTokens)) Token")
                            .font(.bbCaption)
                            .monospacedDigit()
                            .foregroundStyle(Color.bbInk)
                    }
                    .padding(.horizontal, 14)
                    .padding(.vertical, 11)
                    .frame(minHeight: 44)
                    .background(isSelected ? Color.bbAccent.opacity(0.08) : Color.clear)
                    .overlay {
                        if isSelected {
                            RoundedRectangle(cornerRadius: 10, style: .continuous)
                                .strokeBorder(Color.bbAccent.opacity(0.45), lineWidth: 1)
                                .padding(.horizontal, 4)
                                .padding(.vertical, 2)
                        }
                    }
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel("\(item.model)，\(item.requestCount) 次调用，\(UsageFormatting.tokenCount(item.totalTokens)) Token")
                .accessibilityValue(isSelected ? "已筛选" : "未筛选")
                .accessibilityHint(isSelected ? "点按取消筛选" : "点按按此模型筛选明细")
                .accessibilityAddTraits(isSelected ? .isSelected : [])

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

    /// 图表坐标轴紧凑整数（不加 `~` 前缀）。
    static func compactAxisTokenCount(_ value: Int64) -> String {
        if value >= 10_000 {
            let formatted = String(format: "%.1f", Double(value) / 10_000.0)
            let trimmed = formatted.hasSuffix(".0") ? String(formatted.dropLast(2)) : formatted
            return "\(trimmed)万"
        }
        if value >= 1_000 {
            let formatted = String(format: "%.1f", Double(value) / 1_000.0)
            let trimmed = formatted.hasSuffix(".0") ? String(formatted.dropLast(2)) : formatted
            return "\(trimmed)k"
        }
        return "\(value)"
    }

    /// task_type → 中文标签（未识别类型统一兜底「其他」，不泄露原始标识）。
    static func taskTypeLabel(_ taskType: String) -> String {
        switch taskType {
        case "main_chat": return "对话"
        case "diary": return "日记"
        case "moment": return "动态"
        case "moment_reply": return "动态回复"
        case "sticker_auto_tag": return "贴纸标签"
        case "vision": return "识图"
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
        case vision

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
            case .vision: "识图"
            }
        }
    }

    struct DailyUsagePoint: Identifiable, Equatable {
        let dateKey: String
        let date: Date
        let label: String
        let totalTokens: Int64
        let estimatedCost: Double

        var id: String { dateKey }
    }

    struct ModelBreakdownItem: Identifiable, Equatable {
        let model: String
        let totalTokens: Int64
        let estimatedCost: Double
        let requestCount: Int

        var id: String { model }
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
    private(set) var isRefreshing = false
    private(set) var selectedMonthOffset = 0
    private(set) var displayedMonthOffset = 0
    private(set) var selectedTaskFilter: TaskFilter = .all
    private(set) var selectedModelFilter: String?
    private(set) var monthTokens: Int64 = 0
    private(set) var monthPromptTokens: Int64 = 0
    private(set) var monthCompletionTokens: Int64 = 0
    private(set) var monthCacheReadTokens: Int64 = 0
    private(set) var monthCacheWriteTokens: Int64 = 0
    private(set) var monthCost: Double = 0
    private(set) var dailyTrend: [DailyUsagePoint] = []
    private(set) var taskBreakdown: [TaskBreakdownItem] = []
    private(set) var modelBreakdown: [ModelBreakdownItem] = []
    private(set) var history: [Components.Schemas.TokenUsageEntry] = []
    private(set) var historyExhausted = false
    private(set) var isLoadingMore = false
    /// "加载更多"失败（行内重试）；首屏失败走整页 failed。
    private(set) var loadMoreFailed = false
    var toast: BBToastMessage?
    private var loadGeneration = 0

    var canGoNextMonth: Bool { selectedMonthOffset < 0 }

    var hasActiveFilter: Bool {
        selectedTaskFilter != .all || selectedModelFilter != nil
    }

    var displayedHistory: [Components.Schemas.TokenUsageEntry] {
        guard let selectedModelFilter else { return history }
        return history.filter { $0.model == selectedModelFilter }
    }

    var monthTitle: String {
        let offset = (phase == .loaded) ? displayedMonthOffset : selectedMonthOffset
        return Self.monthRange(monthOffset: offset, timeZone: timeZone).title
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
        await load(preserveLoadedOnError: true)
    }

    func selectNextMonth() async {
        guard canGoNextMonth else { return }
        selectedMonthOffset += 1
        await load(preserveLoadedOnError: true)
    }

    func refresh() async {
        await load(preserveLoadedOnError: true)
    }

    func selectTaskFilter(_ filter: TaskFilter) async {
        guard !isRefreshing, filter != selectedTaskFilter else { return }
        selectedTaskFilter = filter
        await reloadHistoryOnly()
    }

    func toggleTaskFilter(_ filter: TaskFilter) async {
        let next: TaskFilter = (selectedTaskFilter == filter) ? .all : filter
        await selectTaskFilter(next)
    }

    func toggleModelFilter(_ model: String) {
        selectedModelFilter = (selectedModelFilter == model) ? nil : model
    }

    func clearModelFilter() {
        selectedModelFilter = nil
    }

    func clearAllFilters() async {
        selectedModelFilter = nil
        if selectedTaskFilter != .all {
            await selectTaskFilter(.all)
        }
    }

    func load(preserveLoadedOnError: Bool = false) async {
        loadGeneration &+= 1
        let generation = loadGeneration
        let targetMonthOffset = selectedMonthOffset
        let hadLoaded = (phase == .loaded)
        // 已有已加载数据时保持当前内容可见，仅展示行内加载指示，避免整页骨架屏闪烁。
        if hadLoaded {
            isRefreshing = true
        } else {
            phase = .loading
            isRefreshing = false
        }
        defer {
            if generation == loadGeneration {
                isRefreshing = false
            }
        }
        isLoadingMore = false
        loadMoreFailed = false
        let month = Self.monthRange(monthOffset: targetMonthOffset, timeZone: timeZone)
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
            displayedMonthOffset = targetMonthOffset
            monthTokens = summary.reduce(0) { $0 + $1.totalTokens }
            monthPromptTokens = summary.reduce(0) { $0 + $1.promptTokens }
            monthCompletionTokens = summary.reduce(0) { $0 + $1.completionTokens }
            monthCacheReadTokens = summary.reduce(0) { $0 + $1.cacheReadPromptTokens }
            monthCacheWriteTokens = summary.reduce(0) { $0 + $1.cacheWritePromptTokens }
            monthCost = summary.reduce(0) { $0 + $1.estimatedCost }
            dailyTrend = Self.aggregateByDay(summary, from: month.from, to: month.to, timeZone: timeZone)
            taskBreakdown = Self.aggregateByTaskType(summary)
            modelBreakdown = Self.aggregateByModel(history)
            if let selectedModelFilter, !modelBreakdown.contains(where: { $0.model == selectedModelFilter }) {
                self.selectedModelFilter = nil
            }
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
            if preserveLoadedOnError && hadLoaded {
                selectedMonthOffset = displayedMonthOffset
                toast = BBToastMessage("没加载出来，请稍后再试", isError: true)
            } else {
                phase = .failed
            }
        }
    }

    private func reloadHistoryOnly() async {
        loadGeneration &+= 1
        let generation = loadGeneration
        isRefreshing = false
        let targetOffset = (phase == .loaded) ? displayedMonthOffset : selectedMonthOffset
        if phase == .loaded {
            selectedMonthOffset = displayedMonthOffset
        }
        let month = Self.monthRange(monthOffset: targetOffset, timeZone: timeZone)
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
            modelBreakdown = Self.aggregateByModel(page)
            if let selectedModelFilter, !modelBreakdown.contains(where: { $0.model == selectedModelFilter }) {
                self.selectedModelFilter = nil
            }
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
        guard !isLoadingMore, !isRefreshing, !historyExhausted else { return }
        let generation = loadGeneration
        let targetOffset = displayedMonthOffset
        let month = Self.monthRange(monthOffset: targetOffset, timeZone: timeZone)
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
            guard generation == loadGeneration, !isRefreshing, targetOffset == displayedMonthOffset else { return }
            history.append(contentsOf: page)
            modelBreakdown = Self.aggregateByModel(history)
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

    /// 按日期聚合当月每日用量并补齐空日，保证柱状图横轴时间间距一致。
    static func aggregateByDay(
        _ summary: [Components.Schemas.TokenUsageSummary],
        from: String,
        to: String,
        timeZone: TimeZone = .current
    ) -> [DailyUsagePoint] {
        var totals: [String: (tokens: Int64, cost: Double)] = [:]
        for item in summary {
            let current = totals[item.date] ?? (0, 0)
            totals[item.date] = (current.tokens + item.totalTokens, current.cost + item.estimatedCost)
        }
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        let formatter = DateFormatter()
        formatter.calendar = calendar
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.timeZone = timeZone
        formatter.dateFormat = "yyyy-MM-dd"

        guard let startDate = formatter.date(from: from),
              let endDate = formatter.date(from: to),
              startDate <= endDate else {
            return totals.keys.sorted().compactMap { key in
                guard let date = formatter.date(from: key), let value = totals[key] else { return nil }
                let parts = calendar.dateComponents([.month, .day], from: date)
                return DailyUsagePoint(
                    dateKey: key,
                    date: date,
                    label: "\(parts.month ?? 0)/\(parts.day ?? 0)",
                    totalTokens: value.tokens,
                    estimatedCost: value.cost
                )
            }
        }

        var points: [DailyUsagePoint] = []
        var cursor = startDate
        while cursor <= endDate {
            let key = formatter.string(from: cursor)
            let parts = calendar.dateComponents([.month, .day], from: cursor)
            let value = totals[key] ?? (0, 0)
            points.append(DailyUsagePoint(
                dateKey: key,
                date: cursor,
                label: "\(parts.month ?? 0)/\(parts.day ?? 0)",
                totalTokens: value.tokens,
                estimatedCost: value.cost
            ))
            guard let next = calendar.date(byAdding: .day, value: 1, to: cursor) else { break }
            cursor = next
        }
        return points
    }

    /// 按模型聚合明细条目，按总 Token 降序排列。
    static func aggregateByModel(_ entries: [Components.Schemas.TokenUsageEntry]) -> [ModelBreakdownItem] {
        var totals: [String: (tokens: Int64, cost: Double, count: Int)] = [:]
        for entry in entries {
            let modelName = entry.model.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !modelName.isEmpty else { continue }
            let current = totals[modelName] ?? (0, 0, 0)
            totals[modelName] = (
                current.tokens + Int64(entry.totalTokens),
                current.cost + entry.estimatedCost,
                current.count + 1
            )
        }
        return totals
            .map { model, value in
                ModelBreakdownItem(
                    model: model,
                    totalTokens: value.tokens,
                    estimatedCost: value.cost,
                    requestCount: value.count
                )
            }
            .sorted { ($0.totalTokens, $0.requestCount, $0.model) > ($1.totalTokens, $1.requestCount, $1.model) }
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
