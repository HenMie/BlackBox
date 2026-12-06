import SwiftUI
import Networking
import OpenAPIRuntime
import DesignSystem

/// 用量统计页：本月 Token 消耗 + 参考费用（为 0 时隐藏），下方挂明细流水。
/// 数字一律等宽数字样式，不给数值加 `~` 前缀。
struct UsageView: View {
    let store: UsageStore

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
                BBEmptyState(
                    title: "没加载出来",
                    actionTitle: "点这里重试"
                ) {
                    Task { await store.load() }
                }
                .containerRelativeFrame(.vertical)
            }
            .refreshable { await store.load() }
        case .loaded:
            if store.isEmpty {
                ScrollView {
                    BBEmptyState(
                        title: "还没有消耗记录",
                        message: "和 TA 聊过几句后，这里会出现用量"
                    )
                    .containerRelativeFrame(.vertical)
                }
                .refreshable { await store.load() }
            } else {
                loaded
            }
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
                UsageSummaryCard(
                    totalTokens: store.monthTokens,
                    promptTokens: store.monthPromptTokens,
                    completionTokens: store.monthCompletionTokens,
                    estimatedCost: store.monthCost
                )

                if !store.history.isEmpty || store.loadMoreFailed {
                    BBSectionHeader(title: "消耗明细")
                    LazyVStack(spacing: 10) {
                        ForEach(store.history, id: \.id) { entry in
                            UsageHistoryRow(entry: entry)
                        }
                        loadMoreRow
                    }
                }
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 20)
            .bbReadableWidth(760)
        }
        .refreshable { await store.load() }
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

/// 本月总览卡:tokens 总数(输入/输出拆分)+ 估算费用。
/// 费用为后端按 preset 定价折算的估算值,币种未提供,故不带币种符号。
struct UsageSummaryCard: View {
    let totalTokens: Int64
    let promptTokens: Int64
    let completionTokens: Int64
    let estimatedCost: Double

    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("本月消耗")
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

/// 明细行:任务类型 · 模型 / 时间 + 右侧 tokens 与估算费用。
struct UsageHistoryRow: View {
    let entry: Components.Schemas.TokenUsageEntry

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

    private var titleBlock: some View {
        VStack(alignment: .leading, spacing: 3) {
            Text("\(UsageFormatting.taskTypeLabel(entry.taskType)) · \(entry.model)")
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
                .lineLimit(2)
            Text(ConversationTimeFormatter.string(for: entry.createdAt))
                .font(.bbCaption)
                .monospacedDigit()
                .foregroundStyle(Color.bbSubtext)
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

/// 用量数据层：本月汇总（按用户时区计算）+ 明细流水（offset 分页）。
@Observable
@MainActor
final class UsageStore {
    enum Phase: Equatable {
        case loading
        case loaded
        case failed
    }

    private static let historyPageSize: Int32 = 20

    private let client: BlackBoxClient
    private let timeZone: TimeZone
    private let onSessionExpired: () -> Void

    private(set) var phase: Phase = .loading
    private(set) var monthTokens: Int64 = 0
    private(set) var monthPromptTokens: Int64 = 0
    private(set) var monthCompletionTokens: Int64 = 0
    private(set) var monthCost: Double = 0
    private(set) var history: [Components.Schemas.TokenUsageEntry] = []
    private(set) var historyExhausted = false
    private(set) var isLoadingMore = false
    /// "加载更多"失败（行内重试）；首屏失败走整页 failed。
    private(set) var loadMoreFailed = false

    /// 空态：本月没有汇总且没有任何明细。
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

    func load() async {
        phase = .loading
        let month = Self.currentMonthRange(timeZone: timeZone)
        do {
            async let summaryResult = client.tokenUsageSummary(fromDate: month.from, toDate: month.to)
            async let historyResult = client.tokenUsageHistory(
                limit: Self.historyPageSize,
                offset: 0
            )
            let (summary, history) = try await (summaryResult, historyResult)
            monthTokens = summary.reduce(0) { $0 + $1.totalTokens }
            monthPromptTokens = summary.reduce(0) { $0 + $1.promptTokens }
            monthCompletionTokens = summary.reduce(0) { $0 + $1.completionTokens }
            monthCost = summary.reduce(0) { $0 + $1.estimatedCost }
            self.history = history
            historyExhausted = history.count < Self.historyPageSize
            loadMoreFailed = false
            phase = .loaded
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            phase = .failed
        }
    }

    func loadMoreHistory() async {
        guard !isLoadingMore, !historyExhausted else { return }
        isLoadingMore = true
        loadMoreFailed = false
        defer { isLoadingMore = false }
        do {
            let page = try await client.tokenUsageHistory(
                limit: Self.historyPageSize,
                offset: Int32(history.count)
            )
            history.append(contentsOf: page)
            historyExhausted = page.count < Self.historyPageSize
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            loadMoreFailed = true
        }
    }

    /// 本月 YYYY-MM-DD 闭区间（按所选时区日历计算）。
    static func currentMonthRange(now: Date = .now, timeZone: TimeZone = .current) -> (from: String, to: String) {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        let formatter = DateFormatter()
        formatter.calendar = calendar
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.timeZone = timeZone
        formatter.dateFormat = "yyyy-MM-dd"
        let start = calendar.date(from: calendar.dateComponents([.year, .month], from: now)) ?? now
        return (formatter.string(from: start), formatter.string(from: now))
    }
}

#Preview("浅色") {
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
        // effective_config 是服务端记录的实际生效配置(provider / model + 本次请求的
        // 参数快照,见 backend_runtime text_streaming);预览按同一形状给一份。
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
