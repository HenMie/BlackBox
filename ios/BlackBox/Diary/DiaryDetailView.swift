import SwiftUI
import MarkdownUI
import DesignSystem

/// A1 日记详情页(只读):日期 + 完整 Markdown 正文。
/// 阅读页,安静克制:纸面背景 + 正文按消息正文的 1.45 行高排,不加花哨装饰。
/// 不提供任何编辑/删除——TA 的日记只能看(二期决策,互动三期再议)。
/// 五期:记忆同步失败时在日期下方给出克制的状态行与重试入口
/// (memoryEnabled=false 时不展示,避免把恒 pending 误导成同步中)。
struct DiaryDetailView: View {
    let characterName: String
    let memoryEnabled: Bool
    let onRetryMemorySync: (String) async -> DiaryEntrySummary?

    @State private var entry: DiaryEntrySummary
    @State private var retryingMemorySync = false
    @State private var toast: BBToastMessage?

    init(
        entry: DiaryEntrySummary,
        characterName: String,
        memoryEnabled: Bool,
        onRetryMemorySync: @escaping (String) async -> DiaryEntrySummary?
    ) {
        _entry = State(initialValue: entry)
        self.characterName = characterName
        self.memoryEnabled = memoryEnabled
        self.onRetryMemorySync = onRetryMemorySync
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                Text(entry.displayDate)
                    .font(.bbCaption)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbSubtext)
                if memoryEnabled {
                    memorySyncRow
                }
                Markdown(entry.content)
                    .markdownTextStyle(\.text) {
                        FontSize(17)
                        ForegroundColor(Color.bbInk)
                    }
                    .markdownTextStyle(\.strong) {
                        FontWeight(.semibold)
                    }
                    // 正文行高对齐消息正文的 1.45(共享样式,长文阅读舒适的硬指标)。
                    .bbMessageTextStyle()
                    .textSelection(.enabled)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, 20)
            .padding(.vertical, 20)
        }
        .bbPaperBackdrop()
        .navigationTitle("\(characterName)的日记")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar(.hidden, for: .tabBar)
        .bbToast($toast)
    }

    @ViewBuilder
    private var memorySyncRow: some View {
        switch entry.memorySyncStatus {
        case "failed":
            HStack(spacing: 8) {
                Image(systemName: "arrow.triangle.2.circlepath")
                    .font(.caption)
                Text("记忆同步未完成,不影响日记内容")
                    .font(.bbCaption)
                Spacer()
                Button(retryingMemorySync ? "同步中…" : "重试") {
                    retryMemorySync()
                }
                .font(.bbCaption)
                .disabled(retryingMemorySync)
            }
            .foregroundStyle(Color.bbSubtext)
            .accessibilityElement(children: .contain)
        case "pending", "processing":
            HStack(spacing: 8) {
                Image(systemName: "arrow.triangle.2.circlepath")
                    .font(.caption)
                Text("记忆同步中…")
                    .font(.bbCaption)
            }
            .foregroundStyle(Color.bbSubtext)
        default:
            EmptyView()
        }
    }

    private func retryMemorySync() {
        guard !retryingMemorySync else { return }
        retryingMemorySync = true
        Task {
            if let updated = await onRetryMemorySync(entry.id) {
                entry = updated
            } else {
                toast = BBToastMessage("记忆同步未成功，请稍后重试", isError: true)
            }
            retryingMemorySync = false
        }
    }
}

#Preview("浅色") {
    NavigationStack {
        DiaryDetailView(
            entry: DiaryEntrySummary(
                id: "d1",
                date: "2026-08-20",
                content: "# 今天\n\n她问我最近**有没有开心的事**。我想了想,说:\n\n> 下午阳光很好,晒了一会儿太阳。\n\n- 聊了咖啡\n- 聊了周末的安排"
            ),
            characterName: "小满", memoryEnabled: false, onRetryMemorySync: { _ in nil }
        )
    }
    .preferredColorScheme(.light)
}

#Preview("同步失败") {
    NavigationStack {
        DiaryDetailView(
            entry: DiaryEntrySummary(
                id: "d1",
                date: "2026-08-20",
                content: "下午阳光很好,晒了一会儿太阳。",
                memorySyncStatus: "failed"
            ),
            characterName: "小满",
            memoryEnabled: true, onRetryMemorySync: { _ in nil }
        )
    }
    .preferredColorScheme(.light)
}

#Preview("深色") {
    NavigationStack {
        DiaryDetailView(
            entry: DiaryEntrySummary(
                id: "d1",
                date: "2026-08-20",
                content: "# 今天\n\n她问我最近**有没有开心的事**。我想了想,说:\n\n> 下午阳光很好,晒了一会儿太阳。"
            ),
            characterName: "小满", memoryEnabled: false, onRetryMemorySync: { _ in nil }
        )
    }
    .preferredColorScheme(.dark)
}
