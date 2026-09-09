import SwiftUI
import Networking
import DesignSystem

/// 发现页(三期):功能聚合入口,底部 Tab 保持 4 个不随功能膨胀。
/// 现有:动态(全部伙伴混合流,带新内容红点)+ 日记(单伙伴直进,
/// 多伙伴弹选择 sheet)。后续新功能(贴纸 / 日历 / 相册等)也落这里。
/// 入口图标一律 SF Symbols,不用 emoji 当文案。
struct DiscoverView: View {
    @Environment(AppState.self) private var appState

    @State private var showMoments = false
    @State private var diaryTarget: CharacterSummary?
    @State private var showCharacterPicker = false
    @State private var calendarTarget: CharacterSummary?
    @State private var showCalendarPicker = false
    @State private var store: DiscoverStore?
    @State private var toast: BBToastMessage?

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 12) {
                    if let error = store?.errorMessage {
                        BBInlineError(error)
                        Button("重新加载伙伴") { Task { await store?.load() } }
                            .frame(minHeight: 44)
                    } else if store?.phase == .loading || store == nil {
                        ProgressView("正在加载伙伴")
                    }
                    VStack(spacing: 0) {
                        entryRow(
                            title: "动态",
                            systemImage: "newspaper",
                            showDot: appState.momentsHasNew
                        ) {
                            showMoments = true
                        }
                        Divider()
                            .overlay(Color.bbSeparator)
                            .padding(.leading, 54)
                        entryRow(title: "日记", systemImage: "book") {
                            openDiary()
                        }
                        .disabled(store?.canOpenHistory != true)
                        Divider()
                            .overlay(Color.bbSeparator)
                            .padding(.leading, 54)
                        entryRow(title: "日历", systemImage: "calendar") {
                            openCalendar()
                        }
                        .disabled(store?.canOpenHistory != true)
                    }
                    .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
                    .overlay {
                        // 暖白分组卡落在纸面上的发丝线(勾边不投影)。
                        RoundedRectangle(cornerRadius: 16, style: .continuous)
                            .stroke(Color.bbSeparator, lineWidth: 0.5)
                    }
                }
                .padding(.horizontal, 16)
                .padding(.vertical, 20)
            }
            .bbPaperBackdrop()
            .navigationTitle("发现")
            .navigationDestination(isPresented: $showMoments) {
                MomentsFeedView(hidesTabBar: true)
            }
            .navigationDestination(item: $diaryTarget) { character in
                DiaryListView(character: character)
            }
            .navigationDestination(item: $calendarTarget) { character in
                CalendarMonthView(character: character)
            }
            .sheet(isPresented: $showCharacterPicker) {
                CharacterPickerSheet(title: "看谁的日记", characters: store?.characters ?? []) { character in
                    showCharacterPicker = false
                    diaryTarget = character
                }
            }
            .sheet(isPresented: $showCalendarPicker) {
                CharacterPickerSheet(title: "看谁的日历", characters: store?.characters ?? []) { character in
                    showCalendarPicker = false
                    calendarTarget = character
                }
            }
            .bbToast($toast)
        }
        .task { await loadCharacters() }
        .onDisappear { store?.invalidate() }
    }

    // MARK: - 入口行

    private func entryRow(
        title: String,
        systemImage: String,
        showDot: Bool = false,
        action: @escaping () -> Void
    ) -> some View {
        Button(action: action) {
            HStack(spacing: 12) {
                // 工具页保持安静:入口图标用灰褐,不占主色装饰预算。
                Image(systemName: systemImage)
                    .font(.bbMessage)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(width: 28)
                Text(title)
                    .font(.bbListTitle)
                    .foregroundStyle(Color.bbInk)
                if showDot {
                    // 新内容红点(轻量语义,不做精确未读数):形状 + 位置双通道。
                    Circle()
                        .fill(Color.bbDanger)
                        .frame(width: 7, height: 7)
                        .accessibilityLabel("有新动态")
                }
                Spacer()
                Image(systemName: "chevron.right")
                    .font(.caption)
                    .foregroundStyle(Color.bbSubtext)
            }
            .padding(.horizontal, 14)
            .padding(.vertical, 12)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }

    // MARK: - 动作

    /// 日记入口:单伙伴直进(个人产品常态),多伙伴弹选择,没有伙伴给引导。
    private func openDiary() {
        guard let store, store.canOpenHistory else { return }
        let characters = store.characters
        switch characters.count {
        case 0:
            toast = BBToastMessage("先去伙伴页创建一个伙伴吧")
        case 1:
            diaryTarget = characters[0]
        default:
            showCharacterPicker = true
        }
    }

    /// 日历入口(三期):与日记同款单/多伙伴分派。
    private func openCalendar() {
        guard let store, store.canOpenHistory else { return }
        let characters = store.characters
        switch characters.count {
        case 0:
            toast = BBToastMessage("先去伙伴页创建一个伙伴吧")
        case 1:
            calendarTarget = characters[0]
        default:
            showCalendarPicker = true
        }
    }

    private func loadCharacters() async {
        if store == nil {
            let client = appState.client
            store = DiscoverStore(fetchCharacters: {
                try await client.listCharacters().map(CharacterSummary.init)
            }, onSessionExpired: { appState.noteSessionExpired() })
        }
        await store?.load()
    }
}

#Preview("浅色") {
    DiscoverView()
        .environment(AppState())
        .preferredColorScheme(.light)
}

#Preview("深色") {
    DiscoverView()
        .environment(AppState())
        .preferredColorScheme(.dark)
}
