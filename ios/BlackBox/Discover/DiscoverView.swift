import SwiftUI
import Networking
import DesignSystem

/// 发现页 → 动态流路由载荷（保留深链的 `characterId` 与 `momentId`，便于单测验证路由不丢参）。
struct DiscoverMomentsDestination: Identifiable, Hashable {
    let token: UUID
    let characterId: String?
    let character: CharacterSummary?
    let highlightedMomentId: String?

    init(
        token: UUID = UUID(),
        characterId: String? = nil,
        character: CharacterSummary? = nil,
        highlightedMomentId: String? = nil
    ) {
        self.token = token
        self.characterId = characterId
        self.character = character
        self.highlightedMomentId = highlightedMomentId
    }

    var id: UUID { token }

    var title: String {
        if let name = character?.name, !name.isEmpty {
            return "\(name)的动态"
        }
        return characterId == nil ? "动态" : "TA 的动态"
    }

    static func fromDeepLink(
        characterId: String?,
        momentId: String?,
        characters: [CharacterSummary]
    ) -> Self {
        let matchedCharacter = characterId.flatMap { targetId in
            characters.first { $0.id.lowercased() == targetId.lowercased() }
        }
        return Self(
            characterId: matchedCharacter?.id ?? characterId,
            character: matchedCharacter,
            highlightedMomentId: momentId
        )
    }
}

/// 发现页(三期):功能聚合入口,底部 Tab 保持 4 个不随功能膨胀。
/// 现有:动态(全部伙伴混合流,带新内容红点)+ 日记(单伙伴直进,
/// 多伙伴弹选择 sheet)。后续新功能(贴纸 / 日历 / 相册等)也落这里。
/// 入口图标一律 SF Symbols,不用 emoji 当文案。
struct DiscoverView: View {
    private struct DiaryDestination: Identifiable, Hashable {
        let character: CharacterSummary
        let initialDate: String?

        var id: String { "\(character.id)|\(initialDate ?? "")" }
    }

    private struct RefreshKey: Equatable {
        let isSelectedTab: Bool
        let isSceneActive: Bool
        let userId: String?
    }

    @Environment(AppState.self) private var appState
    @Environment(\.scenePhase) private var scenePhase
    @ScaledMetric(relativeTo: .body) private var iconColumnWidth: CGFloat = 28

    @State private var momentsDestination: DiscoverMomentsDestination?
    @State private var diaryTarget: DiaryDestination?
    @State private var showCharacterPicker = false
    @State private var calendarTarget: CharacterSummary?
    @State private var showCalendarPicker = false
    @State private var store: DiscoverStore?
    @State private var storeUserId: String?
    @State private var deepLinkTask: Task<Void, Never>?
    @State private var deepLinkGeneration = 0
    @State private var actionTask: Task<Void, Never>?
    @State private var actionGeneration = 0
    @State private var toast: BBToastMessage?

    private var hidesTabBar: Bool {
        momentsDestination != nil || diaryTarget != nil || calendarTarget != nil
    }

    var body: some View {
        BBTabNavigationStack(hidesTabBar: hidesTabBar) {
            ScrollView {
                VStack(spacing: 12) {
                    if let error = store?.errorMessage {
                        BBInlineError(error)
                        Button("重新加载伙伴") { startTrackedRefresh(silent: false) }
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
                            momentsDestination = DiscoverMomentsDestination(highlightedMomentId: nil)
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
            .navigationDestination(item: $momentsDestination) { target in
                MomentsFeedView(
                    characterFilter: target.characterId,
                    character: target.character,
                    hidesTabBar: true,
                    title: target.title,
                    highlightedMomentId: target.highlightedMomentId
                )
                .id(target.id)
            }
            .navigationDestination(item: $diaryTarget) { target in
                DiaryListView(character: target.character, initialDate: target.initialDate)
            }
            .navigationDestination(item: $calendarTarget) { character in
                CalendarMonthView(character: character)
            }
            .sheet(isPresented: $showCharacterPicker) {
                CharacterPickerSheet(title: "看谁的日记", characters: store?.characters ?? []) { character in
                    showCharacterPicker = false
                    diaryTarget = DiaryDestination(character: character, initialDate: nil)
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
        .task(id: RefreshKey(
            isSelectedTab: appState.selectedTab == .discover,
            isSceneActive: scenePhase == .active,
            userId: appState.identity.userId
        )) {
            guard appState.selectedTab == .discover, scenePhase == .active else { return }
            await loadCharacters()
        }
        .onChange(of: appState.identity.userId) { old, new in
            guard old != new else { return }
            cancelPendingWorkAndInvalidateStore()
        }
        .onChange(of: momentsDestination) { old, new in
            if old != nil && new == nil {
                startTrackedRefresh(silent: true)
            }
        }
        .onChange(of: appState.pendingDeepLink, initial: true) { _, link in
            guard let link else { return }
            switch link {
            case .moments, .diary:
                deepLinkTask?.cancel()
                deepLinkGeneration &+= 1
                let token = deepLinkGeneration
                deepLinkTask = Task {
                    defer {
                        if deepLinkGeneration == token {
                            deepLinkTask = nil
                        }
                    }
                    await consumeDiscoverDeepLink(link)
                }
            case .chat, .settings:
                break
            }
        }
        .onDisappear {
            cancelPendingWorkAndInvalidateStore()
        }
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
            diaryTarget = DiaryDestination(character: characters[0], initialDate: nil)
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

    private func cancelPendingWorkAndInvalidateStore() {
        deepLinkGeneration &+= 1
        deepLinkTask?.cancel()
        deepLinkTask = nil
        actionGeneration &+= 1
        actionTask?.cancel()
        actionTask = nil
        store?.invalidate()
    }

    private func startTrackedRefresh(silent: Bool) {
        actionTask?.cancel()
        actionGeneration &+= 1
        let token = actionGeneration
        actionTask = Task {
            defer {
                if actionGeneration == token {
                    actionTask = nil
                }
            }
            if silent {
                await store?.refreshSilently()
            } else {
                await store?.load()
            }
        }
    }

    private func loadCharacters() async {
        let userId = appState.identity.userId
        if store == nil || storeUserId != userId {
            store?.invalidate()
            let client = appState.client
            storeUserId = userId
            store = DiscoverStore(fetchCharacters: {
                try await client.listCharacters().map(CharacterSummary.init)
            }, onSessionExpired: { appState.noteSessionExpired() })
            await store?.load()
        } else {
            await store?.refreshForAppear()
        }
    }

    private func consumeDiscoverDeepLink(_ link: BlackBoxDeepLink) async {
        switch link {
        case let .moments(characterId, momentId):
            appState.pendingDeepLink = nil
            diaryTarget = nil
            calendarTarget = nil
            if let characterId {
                let hasMatch = store?.characters.contains(where: {
                    $0.id.lowercased() == characterId.lowercased()
                }) ?? false
                if !hasMatch {
                    await loadCharacters()
                }
                guard !Task.isCancelled else { return }
            }
            momentsDestination = DiscoverMomentsDestination.fromDeepLink(
                characterId: characterId,
                momentId: momentId,
                characters: store?.characters ?? []
            )
        case let .diary(characterId, date):
            appState.pendingDeepLink = nil
            momentsDestination = nil
            calendarTarget = nil
            if store == nil || store?.characters.isEmpty == true {
                await loadCharacters()
            }
            guard !Task.isCancelled else { return }
            if let character = store?.characters.first(where: { $0.id.lowercased() == characterId.lowercased() }) {
                diaryTarget = DiaryDestination(character: character, initialDate: date)
            } else {
                await store?.load()
                guard !Task.isCancelled else { return }
                if let character = store?.characters.first(where: { $0.id.lowercased() == characterId.lowercased() }) {
                    diaryTarget = DiaryDestination(character: character, initialDate: date)
                } else {
                    toast = BBToastMessage("未找到对应伙伴的日记")
                }
            }
        case .chat, .settings:
            break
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
