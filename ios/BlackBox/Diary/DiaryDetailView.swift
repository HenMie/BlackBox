import SwiftUI
import MarkdownUI
import DesignSystem

/// A1 日记详情页(只读):日期 + 完整 Markdown 正文。
/// 不提供任何编辑/删除——TA 的日记只能看(二期决策,互动三期再议)。
struct DiaryDetailView: View {
    let entry: DiaryEntrySummary
    let characterName: String

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                Text(entry.displayDate)
                    .font(.bbCaption)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbSubtext)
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
