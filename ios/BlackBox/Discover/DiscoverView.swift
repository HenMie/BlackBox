import SwiftUI
import Networking
import DesignSystem

/// 发现页(三期):功能聚合入口,底部 Tab 保持 4 个不随功能膨胀。
/// 现有:动态(全部伙伴混合流,带新内容红点)+ 日记(单伙伴直进,
/// 多伙伴弹选择 sheet)。后续新功能(贴纸 / 日历 / 相册等)也落这里。
/// 入口图标一律 SF Symbols,不用 emoji 当文案。
struct DiscoverView: View {
    @Environment(AppState.self) private var appState
    @ScaledMetric(relativeTo: .body) private var iconColumnWidth: CGFloat = 28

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
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbAccent)
                            .frame(minHeight: 44)
                    } else if store == nil || (store?.phase == .loading && store?.canOpenHistory != true) {
                        ProgressView("正在加载伙伴")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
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
                            .padding(.leading, 14 + iconColumnWidth + 12)
                        entryRow(
                            title: "日记",
                            systemImage: "book",
                            isDisabled: store?.canOpenHistory != true
                        ) {
                            openDiary()
                        }
                        Divider()
                            .overlay(Color.bbSeparator)
                            .padding(.leading, 14 + iconColumnWidth + 12)
                        entryRow(
                            title: "日历",
                            systemImage: "calendar",
                            isDisabled: store?.canOpenHistory != true
                        ) {
                            openCalendar()
                        }
                    }
                    .bbCardSurface(cornerRadius: 16)

                    if store?.phase == .loaded, store?.characters.isEmpty == true {
                        HStack(spacing: 8) {
                            Text("还没有伙伴，创建后就能看 TA 的日记和日历")
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbSubtext)
                                .fixedSize(horizontal: false, vertical: true)
                            Spacer(minLength: 8)
                            Button("去伙伴页") {
                                appState.selectedTab = .characters
                            }
                            .font(.bbCaption.weight(.medium))
                            .foregroundStyle(Color.bbAccent)
                            .frame(minWidth: 44, minHeight: 44)
                            .contentShape(Rectangle())
                            .buttonStyle(.plain)
                        }
                        .padding(.horizontal, 14)
                        .padding(.vertical, 6)
                        .bbCardSurface(cornerRadius: 16)
                    }
                }
                .padding(.horizontal, 16)
                .padding(.vertical, 20)
                .bbReadableWidth(760)
            }
            .refreshable { await store?.load() }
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
    }

    // MARK: - 入口行

    private func entryRow(
        title: String,
        systemImage: String,
        showDot: Bool = false,
        isDisabled: Bool = false,
        action: @escaping () -> Void
    ) -> some View {
        Button(action: action) {
            HStack(spacing: 12) {
                // 工具页保持安静:入口图标用灰褐,不占主色装饰预算。
                Image(systemName: systemImage)
                    .font(.bbMessage)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(width: iconColumnWidth)
                    .accessibilityHidden(true)
                Text(title)
                    .font(.bbListTitle)
                    .foregroundStyle(isDisabled ? Color.bbSubtext : Color.bbInk)
                if showDot {
                    // 新内容红点(轻量语义,不做精确未读数):视觉红点 + 按钮 accessibilityValue 双通道。
                    Circle()
                        .fill(Color.bbDanger)
                        .frame(width: 7, height: 7)
                        .accessibilityHidden(true)
                }
                Spacer()
                Image(systemName: "chevron.right")
                    .font(.caption)
                    .foregroundStyle(Color.bbSubtext)
                    .accessibilityHidden(true)
            }
            .padding(.horizontal, 14)
            .padding(.vertical, 12)
            .frame(minHeight: 44)
            .opacity(isDisabled ? 0.5 : 1)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .disabled(isDisabled)
        .accessibilityValue(showDot ? "有新动态" : "")
    }

    // MARK: - 动作

    /// 日记入口：单伙伴直进（个人产品常态），多伙伴弹选择，没有伙伴给轻提示。
    private func openDiary() {
        guard let store, store.canOpenHistory else { return }
        let characters = store.characters
        switch characters.count {
        case 0:
            toast = BBToastMessage("还没有伙伴，先去伙伴页创建一个吧")
        case 1:
            diaryTarget = characters[0]
        default:
            showCharacterPicker = true
        }
    }

    /// 日历入口：与日记同款单/多伙伴分派。
    private func openCalendar() {
        guard let store, store.canOpenHistory else { return }
        let characters = store.characters
        switch characters.count {
        case 0:
            toast = BBToastMessage("还没有伙伴，先去伙伴页创建一个吧")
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
            await store?.load()
        } else if store?.phase == .failed {
            await store?.load()
        } else if store?.phase == .loaded, store?.characters.isEmpty == true {
            await store?.refreshSilently()
        }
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
