import SwiftUI
import MarkdownUI
import DesignSystem

/// A1 日记详情页(只读):日期 + 完整 Markdown 正文。
/// 不提供任何编辑/删除——TA 的日记只能看(二期决策,互动三期再议)。
/// 五期:记忆同步失败时在日期下方给出克制的状态行与重试入口
/// (memoryEnabled=false 时不展示,避免把恒 pending 误导成同步中)。
struct DiaryDetailView: View {
    let characterName: String
    let memoryEnabled: Bool
    let store: DiaryStore?

    @State private var entry: DiaryEntrySummary
    @State private var retryingMemorySync = false

    init(
        entry: DiaryEntrySummary,
        characterName: String,
        memoryEnabled: Bool = false,
        store: DiaryStore? = nil
    ) {
        _entry = State(initialValue: entry)
        self.characterName = characterName
        self.memoryEnabled = memoryEnabled
        self.store = store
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
                    .textSelection(.enabled)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, 20)
            .padding(.vertical, 20)
        }
        .background(Color.bbBackground)
        .navigationTitle("\(characterName)的日记")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar(.hidden, for: .tabBar)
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
            .accessibilityElement(children: .combine)
            .accessibilityLabel("记忆同步未完成")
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
        guard let store, !retryingMemorySync else { return }
        retryingMemorySync = true
        Task {
            if let updated = await store.retryMemorySync(entryId: entry.id) {
                entry = updated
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
            characterName: "小满"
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
            memoryEnabled: true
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
            characterName: "小满"
        )
    }
    .preferredColorScheme(.dark)
}
