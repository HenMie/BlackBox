import SwiftUI
import DesignSystem
import Networking

/// 动态 feed 页(三期):动态 Tab(全部伙伴混合流)与伙伴主页「查看全部」
/// (单伙伴过滤流)复用同一页面。卡片内展开评论/互动,无详情页层级;
/// 下拉刷新兜底 TA 的异步回复,滚到底加载下一页。
struct MomentsFeedView: View {
    /// nil = 动态 Tab 混合流;伙伴 id = 主页单伙伴流。
    var characterFilter: String? = nil
    /// 单伙伴流由调用方(伙伴主页)直接传入,卡片名册不必额外拉取。
    var character: CharacterSummary? = nil
    /// 伙伴主页推入时的二级页语义(隐藏 Tab 栏);Tab 场景保持 Tab 栏。
    var hidesTabBar = false
    var title = "动态"
    /// Deep Link 指定高亮定位的动态 ID，首屏加载完成后自动滚动到对应卡片。
    var highlightedMomentId: String? = nil

    @Environment(AppState.self) private var appState
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.scenePhase) private var scenePhase

    private struct ReplyObservationKey: Equatable {
        let active: Bool
        let ids: [String]
        let revision: Int
    }

    @State private var store: MomentsFeedStore?
    @State private var drafts: [String: MomentCommentDraftStore] = [:]
    /// 首屏卡片错落入场标记（只置真一次，刷新插入的卡片不重播）。
    @State private var appeared = false
    @State private var characterDetailTarget: CharacterSummary?
    @State private var showGeneratePicker = false
    @State private var isGeneratingMoment = false
    @State private var generationTask: Task<Void, Never>?
    @State private var toast: BBToastMessage?
    @State private var scrolledToMomentId: String?

    private var availableCharacters: [CharacterSummary] {
        guard let store else { return [] }
        return store.characters.values.sorted { lhs, rhs in
            if lhs.createdAt != rhs.createdAt { return lhs.createdAt < rhs.createdAt }
            return lhs.name.localizedCompare(rhs.name) == .orderedAscending
        }
    }

    private var canTriggerGeneration: Bool {
        if isGeneratingMoment { return false }
        if characterFilter != nil { return true }
        return store?.phase == .loaded
    }

    private var resolvedNavigationTitle: String {
        if let characterFilter,
           character == nil,
           title == "TA 的动态",
           let resolved = store?.characters.values.first(where: { $0.id.lowercased() == characterFilter.lowercased() }),
           !resolved.name.isEmpty {
            return "\(resolved.name)的动态"
        }
        return title
    }

    var body: some View {
        content
            .bbPaperBackdrop()
            .navigationTitle(resolvedNavigationTitle)
            .navigationBarTitleDisplayMode(hidesTabBar ? .inline : .large)
            .toolbar(hidesTabBar ? .hidden : .automatic, for: .tabBar)
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        triggerGenerateMoment()
                    } label: {
                        Image(systemName: "square.and.pencil")
                    }
                    .disabled(!canTriggerGeneration)
                    .accessibilityLabel("让 TA 发一条")
                }
            }
            .task(id: scenePhase) {
                if scenePhase == .active { await prepareAndLoad() }
                else { store?.cancelPendingRefreshes() }
            }
            .refreshable { await store?.load() }
            .onChange(of: store?.errorRevision) { _, _ in
                if let message = store?.errorMessage, store?.phase == .loaded {
                    toast = BBToastMessage(message, isError: true)
                }
            }
            .onDisappear {
                store?.cancelPendingRefreshes()
                generationTask?.cancel()
                generationTask = nil
                isGeneratingMoment = false
            }
            .bbToast($toast)
            .navigationDestination(item: $characterDetailTarget) { target in
                CharacterDetailView(
                    character: target,
                    client: appState.client,
                    onSessionExpired: { appState.noteSessionExpired() },
                    onEdited: { updated in
                        store?.updateCharacter(updated)
                    },
                    onDeleted: {
                        characterDetailTarget = nil
                        Task { await store?.load() }
                    }
                )
            }
            .sheet(isPresented: $showGeneratePicker) {
                CharacterPickerSheet(title: "让谁发一条动态", characters: availableCharacters) { selected in
                    showGeneratePicker = false
                    startMomentGeneration(characterId: selected.id)
                }
            }
    }

    @ViewBuilder
    private var content: some View {
        switch store?.phase ?? .loading {
        case .loading:
            skeleton
        case .failed:
            ScrollView {
                BBEmptyState(
                    title: "动态没加载出来",
                    message: "稍后再试",
                    actionTitle: "重试"
                ) { Task { await store?.load() } }
                .containerRelativeFrame(.vertical)
            }
        case .loaded:
            if let store, !store.items.isEmpty {
                feedList(store)
            } else {
                ScrollView {
                    VStack(spacing: 0) {
                        if isGeneratingMoment {
                            generatingPill
                                .padding(.top, 16)
                        }
                        emptyState
                    }
                    .containerRelativeFrame(.vertical)
                }
            }
        }
    }

    /// 空态分流：有伙伴时直接就地触发「让 TA 发一条」，0 伙伴时引导去伙伴页创建。
    @ViewBuilder
    private var emptyState: some View {
        if characterFilter == nil && availableCharacters.isEmpty {
            VStack(spacing: 0) {
                BBEmptyState(
                    symbol: "newspaper",
                    title: "还没有动态",
                    message: "先去创建一个伙伴，TA 就能在这里分享日常"
                )
                BBPrimaryButton("去伙伴页") {
                    appState.selectedTab = .characters
                }
                .padding(.horizontal, 32)
                .bbReadableWidth(520)
                .padding(.bottom, 72)
            }
        } else {
            VStack(spacing: 0) {
                BBEmptyState(
                    symbol: "newspaper",
                    title: characterFilter == nil ? "还没有动态" : "TA 还没有发过动态",
                    message: "让 TA 分享一下此刻的心情吧"
                )
                BBPrimaryButton("让 TA 发一条", isLoading: isGeneratingMoment) {
                    triggerGenerateMoment()
                }
                .padding(.horizontal, 32)
                .bbReadableWidth(520)
                .padding(.bottom, 72)
            }
        }
    }

    private var generatingPill: some View {
        HStack(spacing: 8) {
            ProgressView()
                .controlSize(.small)
                .accessibilityHidden(true)
            Text("TA 正在写动态…")
                .font(.bbCaption)
                .foregroundStyle(Color.bbInk)
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 10)
        .background(Color.bbCard, in: Capsule())
        .overlay {
            Capsule().strokeBorder(Color.bbSeparator, lineWidth: 0.5)
        }
        .accessibilityElement(children: .combine)
        .accessibilityLabel("TA 正在写动态")
    }

    private func feedList(_ store: MomentsFeedStore) -> some View {
        ScrollViewReader { proxy in
            ScrollView {
                LazyVStack(spacing: 12) {
                    if isGeneratingMoment {
                        generatingPill
                            .transition(reduceMotion ? .opacity : .opacity.combined(with: .move(edge: .top)))
                    }
                    ForEach(Array(store.items.enumerated()), id: \.element.id) { index, card in
                        let cardCharacter = character(for: card)
                        let isHighlighted = highlightedMomentId?.lowercased() == card.id.lowercased()
                        MomentCardView(
                            card: card,
                            character: cardCharacter,
                            showsIdentityUI: appState.identity.showsIdentityUI,
                            isLiking: store.likingIds.contains(card.id),
                            onLike: { await store.toggleLike(card) },
                            draftStore: commentScope(for: card).flatMap { drafts[$0.key] },
                            replyTasks: store.replyTasks,
                            replyErrors: store.replyErrors,
                            retryingReplyIds: store.retryingReplyIds,
                            onRetryReply: { await store.retryReply(id: $0) },
                            onRefreshReply: { store.refreshReplyStatus() },
                            memoryError: store.memoryErrors[card.id],
                            isSyncingMemory: store.syncingMemoryIds.contains(card.id),
                            onRetryMemory: { await store.retryMemorySync(momentId: card.id) },
                            onRefreshMemory: { store.refreshMemoryStatus() },
                            onOpenCharacter: characterFilter == nil
                                ? cardCharacter.map { target in { characterDetailTarget = target } }
                                : nil
                        )
                        .overlay {
                            if isHighlighted {
                                RoundedRectangle(cornerRadius: 16, style: .continuous)
                                    .strokeBorder(Color.bbAccent.opacity(0.45), lineWidth: 1.5)
                                    .allowsHitTesting(false)
                            }
                        }
                        .id(card.id.lowercased())
                        .task(id: commentScope(for: card)?.key) { prepareDraft(for: card) }
                        .task(id: ReplyObservationKey(active: scenePhase == .active,
                            ids: card.memorySyncStatus == "completed" && card.memorySyncError == nil ? [] : [card.id],
                            revision: store.memoryObservationRevision)) {
                            guard scenePhase == .active else { return }
                            guard card.memorySyncStatus != "completed" || card.memorySyncError != nil else { return }
                            await store.observeMemory(momentId: card.id)
                        }
                        .task(id: ReplyObservationKey(active: scenePhase == .active,
                            ids: card.comments.compactMap(\.replyTaskId), revision: store.replyObservationRevision)) {
                            guard scenePhase == .active else { return }
                            guard card.comments.contains(where: { $0.replyTaskId != nil }) else { return }
                            await store.observeReplies(momentId: card.id)
                        }
                        // 首屏错落入场：appeared 只置真一次，后续刷新/分页插入的卡片不播。
                        .bbStaggeredEntrance(appeared: appeared, order: min(index, 6), reduceMotion: reduceMotion)
                        .onAppear {
                            // 滚到最后一卡预取下一页。
                            if index == store.items.count - 1 {
                                Task { await store.loadMoreIfAvailable() }
                            }
                        }
                    }
                    if store.isLoadingMore {
                        ProgressView()
                            .controlSize(.small)
                            .padding(.vertical, 8)
                    }
                }
                .padding(.horizontal, 16)
                .padding(.vertical, 20)
                .frame(maxWidth: 760)
                .frame(maxWidth: .infinity)
                .animation(reduceMotion ? nil : .easeOut(duration: 0.2), value: isGeneratingMoment)
            }
            .onAppear {
                appeared = true
                scrollToHighlightedMomentIfNeeded(using: proxy)
            }
            .onChange(of: store.items.count) { _, _ in
                scrollToHighlightedMomentIfNeeded(using: proxy)
            }
        }
    }

    private func scrollToHighlightedMomentIfNeeded(using proxy: ScrollViewProxy) {
        guard let rawTarget = highlightedMomentId?.lowercased(),
              scrolledToMomentId != rawTarget,
              let items = store?.items,
              items.contains(where: { $0.id.lowercased() == rawTarget }) else {
            return
        }
        scrolledToMomentId = rawTarget
        if reduceMotion {
            proxy.scrollTo(rawTarget, anchor: .top)
        } else {
            withAnimation(.easeOut(duration: 0.25)) {
                proxy.scrollTo(rawTarget, anchor: .top)
            }
        }
    }

    private func triggerGenerateMoment() {
        guard !isGeneratingMoment else { return }
        if let characterFilter {
            startMomentGeneration(characterId: characterFilter)
            return
        }
        let roster = availableCharacters
        switch roster.count {
        case 0:
            toast = BBToastMessage("还没有伙伴，先去伙伴页创建一个吧")
        case 1:
            startMomentGeneration(characterId: roster[0].id)
        default:
            showGeneratePicker = true
        }
    }

    private func startMomentGeneration(characterId: String) {
        guard !isGeneratingMoment else { return }
        isGeneratingMoment = true
        generationTask?.cancel()
        generationTask = Task {
            defer {
                isGeneratingMoment = false
                generationTask = nil
            }
            do {
                var task = try await appState.client.generateMoment(
                    characterId: characterId,
                    triggerType: "manual",
                    idempotencyKey: IdempotencyKey.make()
                )
                while !Task.isCancelled, task.status == .queued || task.status == .running {
                    try await Task.sleep(for: .seconds(2))
                    guard !Task.isCancelled else { return }
                    task = try await appState.client.socialTask(id: task.id)
                }
                guard !Task.isCancelled else { return }
                switch task.status {
                case .completed:
                    await store?.load()
                    if characterFilter == nil, store?.phase == .loaded, store?.errorMessage == nil {
                        appState.markMomentsSeen()
                    }
                    toast = BBToastMessage("TA 发了一条新动态")
                case .failed:
                    let message = SocialTaskCopy.errorMessage(message: task.errorMessage, code: task.errorCode)
                    toast = BBToastMessage(message, isError: true)
                case .skipped:
                    toast = BBToastMessage("TA 这次暂时没有想发的内容")
                case .uncertain:
                    toast = BBToastMessage("发布状态暂未确认，下拉刷新看看")
                case .queued, .running:
                    break
                }
            } catch is CancellationError {
                return
            } catch APIError.unauthenticated {
                appState.noteSessionExpired()
            } catch let error as APIError {
                toast = BBToastMessage(error.userFacingMessage, isError: true)
            } catch {
                toast = BBToastMessage("这次没发出来，稍后再试", isError: true)
            }
        }
    }

    private var skeleton: some View {
        ScrollView {
            VStack(spacing: 12) {
                ForEach(0 ..< 3, id: \.self) { _ in
                    VStack(alignment: .leading, spacing: 10) {
                        HStack(spacing: 10) {
                            Circle()
                                .fill(Color.bbSeparator)
                                .frame(width: 40, height: 40)
                            RoundedRectangle(cornerRadius: 5, style: .continuous)
                                .fill(Color.bbSeparator)
                                .frame(width: 88, height: 13)
                        }
                        RoundedRectangle(cornerRadius: 5, style: .continuous)
                            .fill(Color.bbSeparator)
                            .frame(height: 15)
                        RoundedRectangle(cornerRadius: 5, style: .continuous)
                            .fill(Color.bbSeparator)
                            .frame(width: 160, height: 15)
                    }
                    .padding(14)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .bbCardSurface(cornerRadius: 16)
                }
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 20)
            .bbReadableWidth(760)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("正在加载动态")
    }

    private func character(for card: MomentCard) -> CharacterSummary? {
        if let character { return character }
        return store?.characters[card.characterId]
            ?? store?.characters.values.first(where: { $0.id.lowercased() == card.characterId.lowercased() })
    }

    private func prepareAndLoad() async {
        if store == nil {
            store = MomentsFeedStore(
                client: appState.client,
                characterFilter: characterFilter,
                loadsCharacterRoster: character == nil,
                onSessionExpired: { appState.noteSessionExpired() }
            )
        }
        await store?.load()
        // 进入 feed 即视为已读(Tab 红点清除)。
        if characterFilter == nil, store?.phase == .loaded, store?.errorMessage == nil {
            appState.markMomentsSeen()
        }
    }

    private func commentScope(for card: MomentCard) -> MomentCommentScope? {
        guard let userId = appState.identity.userId, let profileId = appState.identity.current?.id else { return nil }
        return MomentCommentScope(server: ServerIdentity.storageKey(for: appState.client.baseURL),
            userId: userId, momentId: card.id, profileId: profileId)
    }

    private func prepareDraft(for card: MomentCard) {
        guard let scope = commentScope(for: card) else { return }
        if let existing = drafts[scope.key] { existing.load(); return }
        guard let container = appState.modelContainer, let store else { return }
        drafts[scope.key] = MomentCommentDraftStore(scope: scope,
            persistence: SwiftDataMomentCommentDrafts(container: container)) { scope, request in
                await store.submitComment(momentId: scope.momentId, content: request.content,
                    profileId: scope.profileId, idempotencyKey: request.id)
            }
    }
}

#Preview("浅色") {
    NavigationStack {
        MomentsFeedView()
    }
    .environment(AppState())
    .preferredColorScheme(.light)
}
