import SwiftUI
import DesignSystem

/// A1 日记列表页(只读):按日期倒序的卡片流,每张卡 = 日期 + 正文摘要,
/// 点进详情看完整 Markdown 正文。三态:骨架 / 失败重试 / 空态。
/// 月历打点端点(listDiaryDates)刻意没用:这里是倒序卡片流而不是月历视图,
/// 日期本身已直接可见,加小圆点只是噪音。
struct DiaryListView: View {
    let character: CharacterSummary

    @Environment(AppState.self) private var appState

    @State private var store: DiaryStore?
    @State private var detailTarget: DiaryEntrySummary?

    var body: some View {
        content
            .background(Color.bbBackground)
            .navigationTitle("TA 的日记")
            .navigationBarTitleDisplayMode(.inline)
            // 二级页:push 进来时隐藏底部 Tab 栏(返回时 SwiftUI 自动恢复)。
            .toolbar(.hidden, for: .tabBar)
            .task { await prepareAndLoad() }
            .refreshable { await store?.load() }
            .navigationDestination(item: $detailTarget) { entry in
                DiaryDetailView(
                    entry: entry,
                    characterName: character.name,
                    memoryEnabled: character.memoryEnabled,
                    store: store
                )
            }
    }

    @ViewBuilder
    private var content: some View {
        switch store?.phase ?? .loading {
        case .loading:
            skeleton
        case .failed:
            BBEmptyState(
                title: "日记没加载出来",
                message: "稍后再试",
                actionTitle: "重试"
            ) { Task { await store?.load() } }
        case .loaded:
            if let store, !store.diaryEnabled {
                BBEmptyState(symbol: "book.closed", title: "日记已关闭", message: "可以在编辑里打开")
            } else if store?.entries.isEmpty ?? true {
                BBEmptyState(symbol: "book.closed", title: "TA 还没有写日记", message: "聊过几天后,TA 会开始记下你们的事")
            } else {
                entryList(store!)
            }
        }
    }

    private var skeleton: some View {
        ScrollView {
            VStack(spacing: 12) {
                ForEach(0 ..< 3, id: \.self) { _ in
                    VStack(alignment: .leading, spacing: 8) {
                        RoundedRectangle(cornerRadius: 5, style: .continuous)
                            .fill(Color.bbSeparator)
                            .frame(width: 110, height: 13)
                        RoundedRectangle(cornerRadius: 5, style: .continuous)
                            .fill(Color.bbSeparator)
                            .frame(height: 15)
                        RoundedRectangle(cornerRadius: 5, style: .continuous)
                            .fill(Color.bbSeparator)
                            .frame(height: 15)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(14)
                    .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
                }
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 20)
        }
        .accessibilityHidden(true)
    }

    private func entryList(_ store: DiaryStore) -> some View {
        ScrollView {
            VStack(spacing: 12) {
                ForEach(store.entries) { entry in
                    Button {
                        detailTarget = entry
                    } label: {
                        HStack(spacing: 10) {
                            VStack(alignment: .leading, spacing: 5) {
                                Text(entry.displayDate)
                                    .font(.bbCaption)
                                    .monospacedDigit()
                                    .foregroundStyle(Color.bbSubtext)
                                Text(entry.excerpt)
                                    .font(.bbMessage)
                                    .foregroundStyle(Color.bbInk)
                                    .lineLimit(3)
                                    .multilineTextAlignment(.leading)
                                    .frame(maxWidth: .infinity, alignment: .leading)
                            }
                            Image(systemName: "chevron.right")
                                .font(.caption)
                                .foregroundStyle(Color.bbSubtext)
                        }
                        .padding(14)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
                }
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 20)
        }
    }

    private func prepareAndLoad() async {
        if store == nil {
            store = DiaryStore(
                client: appState.client,
                characterId: character.id,
                diaryEnabled: character.diaryEnabled,
                memoryEnabled: character.memoryEnabled,
                onSessionExpired: { appState.noteSessionExpired() }
            )
        }
        await store?.load()
    }
}

#Preview("浅色") {
    NavigationStack {
        DiaryListView(character: CharacterSummary(
            id: "b3f6c8d2-0000-4000-8000-000000000003",
            name: "小满",
            avatarUrl: nil,
            memoryEnabled: true,
            createdAt: .now
        ))
    }
    .environment(AppState())
    .preferredColorScheme(.light)
}

#Preview("深色") {
    NavigationStack {
        DiaryListView(character: CharacterSummary(
            id: "b3f6c8d2-0000-4000-8000-000000000003",
            name: "小满",
            avatarUrl: nil,
            memoryEnabled: true,
            createdAt: .now
        ))
    }
    .environment(AppState())
    .preferredColorScheme(.dark)
}
