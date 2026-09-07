import SwiftUI
import DesignSystem

/// A1 日记列表页(只读):按日期倒序的日记行,每行 = 日期 + 正文摘录,
/// 行间发丝分隔线(与伙伴主页日记预览同一笔法),点进详情看完整 Markdown 正文。
/// 三态:骨架 / 失败重试 / 空态。
/// 月历打点端点(listDiaryDates)刻意没用:这里是倒序行流而不是月历视图,
/// 日期本身已直接可见,加小圆点只是噪音。
struct DiaryListView: View {
    let character: CharacterSummary

    @Environment(AppState.self) private var appState
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    @State private var store: DiaryStore?
    @State private var detailTarget: DiaryEntrySummary?
    /// 页面错落入场标记(首次出现时置真,减弱动效下瞬时到位)。
    @State private var appeared = false

    var body: some View {
        content
            .bbPaperBackdrop()
            .navigationTitle("TA 的日记")
            .navigationBarTitleDisplayMode(.inline)
            // 二级页:push 进来时隐藏底部 Tab 栏(返回时 SwiftUI 自动恢复)。
            .toolbar(.hidden, for: .tabBar)
            .onAppear { appeared = true }
            .task(id: appState.timezoneSelection) { await prepareAndLoad() }
            .refreshable { await store?.load() }
            .navigationDestination(item: $detailTarget) { entry in
                DiaryDetailView(
                    entry: entry,
                    characterName: character.name,
                    memoryEnabled: character.memoryEnabled,
                    onRetryMemorySync: { await store?.retryMemorySync(entryId: $0) }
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
            VStack(alignment: .leading, spacing: 0) {
                ForEach(0 ..< 3, id: \.self) { index in
                    VStack(alignment: .leading, spacing: 8) {
                        RoundedRectangle(cornerRadius: 5, style: .continuous)
                            .fill(Color.bbSeparator)
                            .frame(width: 110, height: 13)
                        RoundedRectangle(cornerRadius: 5, style: .continuous)
                            .fill(Color.bbSeparator)
                            .frame(height: 15)
                        RoundedRectangle(cornerRadius: 5, style: .continuous)
                            .fill(Color.bbSeparator.opacity(0.6))
                            .frame(height: 15)
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.vertical, 12)
                    if index < 2 {
                        Divider().overlay(Color.bbSeparator)
                    }
                }
            }
            .padding(.horizontal, 20)
            .padding(.vertical, 20)
        }
        .accessibilityHidden(true)
    }

    private func entryList(_ store: DiaryStore) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                ForEach(store.entries) { entry in
                    Button {
                        detailTarget = entry
                    } label: {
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
                        .padding(.vertical, 12)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    if entry.id != store.entries.last?.id {
                        Divider().overlay(Color.bbSeparator)
                    }
                }
            }
            .padding(.horizontal, 20)
            .padding(.vertical, 20)
        }
        .bbStaggeredEntrance(appeared: appeared, order: 0, reduceMotion: reduceMotion)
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
        await store?.load(timeZone: appState.timezoneSelection.timeZone)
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
