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
    /// 首屏卡片错落入场标记(只置真一次,刷新插入的卡片不重播)。
    @State private var appeared = false

    var body: some View {
        content
            .bbPaperBackdrop()
            .navigationTitle(title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar(hidesTabBar ? .hidden : .automatic, for: .tabBar)
            .task(id: scenePhase) {
                if scenePhase == .active { await prepareAndLoad() }
                else { store?.cancelPendingRefreshes() }
            }
            .refreshable { await store?.load() }
            .onDisappear { store?.cancelPendingRefreshes() }
    }

    @ViewBuilder
    private var content: some View {
        switch store?.phase ?? .loading {
        case .loading:
            skeleton
        case .failed:
            BBEmptyState(
                title: "动态没加载出来",
                message: "稍后再试",
                actionTitle: "重试"
            ) { Task { await store?.load() } }
        case .loaded:
            if store?.items.isEmpty ?? true {
                emptyState
            } else {
                feedList
            }
        }
    }

    /// 空态分流:混合流引导去伙伴主页催更;单伙伴流提示回主页发。
    @ViewBuilder
    private var emptyState: some View {
        if characterFilter == nil {
            BBEmptyState(
                symbol: "newspaper",
                title: "还没有动态",
                message: "去伙伴主页,让 TA 发一条动态吧",
                actionTitle: "去伙伴页"
            ) {
                appState.selectedTab = .characters
            }
        } else {
            BBEmptyState(
                symbol: "newspaper",
                title: "TA 还没有发过动态",
                message: "回到 TA 的主页,让 TA 发一条吧"
            )
        }
    }

    private var feedList: some View {
        ScrollView {
            LazyVStack(spacing: 12) {
                if let error = store?.errorMessage {
                    BBInlineError(error)
                    Button("重新加载") { Task { await store?.load() } }
                }
                ForEach(Array(store!.items.enumerated()), id: \.element.id) { index, card in
                    MomentCardView(
                        card: card,
                        character: character(for: card),
                        showsIdentityUI: appState.identity.showsIdentityUI,
                        isLiking: store?.likingIds.contains(card.id) == true,
                        onLike: { await store?.toggleLike(card) },
                        draftStore: commentScope(for: card).flatMap { drafts[$0.key] },
                        replyTasks: store?.replyTasks ?? [:],
                        replyErrors: store?.replyErrors ?? [:],
                        retryingReplyIds: store?.retryingReplyIds ?? [],
                        onRetryReply: { await store?.retryReply(id: $0) },
                        onRefreshReply: { store?.refreshReplyStatus() },
                        memoryError: store?.memoryErrors[card.id],
                        isSyncingMemory: store?.syncingMemoryIds.contains(card.id) == true,
                        onRetryMemory: { await store?.retryMemorySync(momentId: card.id) },
                        onRefreshMemory: { store?.refreshMemoryStatus() }
                    )
                    .task(id: commentScope(for: card)?.key) { prepareDraft(for: card) }
                    .task(id: ReplyObservationKey(active: scenePhase == .active,
                        ids: [card.id], revision: store?.memoryObservationRevision ?? 0)) {
                        guard scenePhase == .active else { return }
                        await store?.observeMemory(momentId: card.id)
                    }
                    .task(id: ReplyObservationKey(active: scenePhase == .active,
                        ids: card.comments.compactMap(\.replyTaskId), revision: store?.replyObservationRevision ?? 0)) {
                        guard scenePhase == .active else { return }
                        await store?.observeReplies(momentId: card.id)
                    }
                    // 首屏错落入场:appeared 只置真一次,后续刷新/分页插入的卡片不播。
                    .bbStaggeredEntrance(appeared: appeared, order: min(index, 6), reduceMotion: reduceMotion)
                    .onAppear {
                        // 滚到最后一卡预取下一页。
                        if index == store!.items.count - 1 {
                            Task { await store?.loadMoreIfAvailable() }
                        }
                    }
                }
                if store?.isLoadingMore == true {
                    ProgressView()
                        .controlSize(.small)
                        .padding(.vertical, 8)
                }
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 20)
            .frame(maxWidth: 760)
            .frame(maxWidth: .infinity)
        }
        .onAppear { appeared = true }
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
                    .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
                    .overlay {
                        // 与真实卡片同款发丝线,骨架不跳材质。
                        RoundedRectangle(cornerRadius: 16, style: .continuous)
                            .stroke(Color.bbSeparator, lineWidth: 0.5)
                    }
                }
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 20)
        }
        .accessibilityHidden(true)
    }

    private func character(for card: MomentCard) -> CharacterSummary? {
        if let character { return character }
        return store?.characters[card.characterId]
    }

    private func prepareAndLoad() async {
        if store == nil {
            store = MomentsFeedStore(
                client: appState.client,
                characterFilter: characterFilter,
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
