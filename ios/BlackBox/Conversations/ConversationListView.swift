import SwiftUI
import DesignSystem

/// 会话列表 ←→ 聊天页(P4)的导航载体。
struct ChatTarget: Identifiable, Hashable {
    let conversationId: String
    let characterId: String
    let characterName: String
    let characterAvatarUrl: String?
    /// 进入时服务端消息总数(B5 分页后聊天页拿它做已读标记的基数;没有则 nil)。
    var messageCount: Int? = nil

    var id: String { conversationId }
}

/// P3 会话列表页(默认首页,F6 日常回访入口)。
/// 三态:首屏骨架 / 失败重试行内 / 空态引导创建;缓存优先展示 + 网络刷新。
struct ConversationListView: View {
    @Environment(AppState.self) private var appState

    @State private var store: ConversationListStore?
    @State private var pins = ConversationPinStore()
    @State private var readMarks = ConversationReadMarkStore()

    @State private var showCreateSheet = false
    @State private var chatTarget: ChatTarget?
    @State private var pendingChatTarget: ChatTarget?
    @State private var deleteTarget: ConversationListStore.Item?

    var body: some View {
        NavigationStack {
            content
                .background(Color.bbBackground)
                .navigationTitle("对话")
                .refreshable { await store?.refresh() }
                .task { await prepareAndLoad() }
                .onChange(of: appState.identity.current?.id) { old, new in
                    // 身份切换(§5):流式中也先弹回列表(流式任务后台继续,波 3 已保证),
                    // 列表按新身份重过滤 + 刷新。初次加载(nil → 身份)不算切换。
                    guard old != nil, new != nil, old != new else { return }
                    chatTarget = nil
                    Task { await store?.identityDidChange() }
                }
                .onChange(of: appState.pendingChatOpen) { _, pending in
                    // 「换个身份聊」落点:身份已切换、会话已找/建好,这里推进聊天页。
                    guard let pending else { return }
                    appState.pendingChatOpen = nil
                    chatTarget = pending
                    Task { await store?.refresh() }
                }
                .sheet(isPresented: $showCreateSheet, onDismiss: openPendingChat) {
                    NavigationStack {
                        CharacterFormView(mode: .create) { character, conversationId in
                            pendingChatTarget = ChatTarget(
                                conversationId: conversationId,
                                characterId: character.id,
                                characterName: character.name,
                                characterAvatarUrl: character.avatarUrl
                            )
                            showCreateSheet = false
                        }
                    }
                }
                .navigationDestination(item: $chatTarget) { target in
                    ChatView(
                        target: target,
                        onMarkRead: { messageCount in
                            store?.markRead(conversationId: target.conversationId, messageCount: messageCount)
                        },
                        onStreamingChange: { streaming in
                            store?.setStreaming(target.conversationId, streaming)
                        },
                        onCharacterDeleted: {
                            // 伙伴主页里删了伙伴:会话已连带删除,退出聊天页。
                            chatTarget = nil
                            Task { await store?.refresh() }
                        }
                    )
                }
                .alert(
                    "删除会话?",
                    isPresented: Binding(
                        get: { deleteTarget != nil },
                        set: { if !$0 { deleteTarget = nil } }
                    ),
                    presenting: deleteTarget
                ) { item in
                    Button("删除", role: .destructive) {
                        Task { await store?.delete(item) }
                    }
                    Button("取消", role: .cancel) {}
                } message: { _ in
                    Text("删除后,这段对话和 TA 在这段对话里记住的事都会被清除")
                }
                .bbToast(Binding(
                    get: { store?.toast },
                    set: { store?.toast = $0 }
                ))
        }
    }

    @ViewBuilder
    private var content: some View {
        switch store?.phase ?? .loading {
        case .loading:
            skeletonList
        case .failed:
            failedState
        case .loaded:
            if let store, !store.items.isEmpty {
                conversationList(store)
            } else if let store {
                emptyState(store)
            } else {
                emptyState(nil)
            }
        }
    }

    // MARK: - 状态视图

    private var skeletonList: some View {
        VStack(spacing: 0) {
            ForEach(0 ..< 4, id: \.self) { _ in
                ConversationSkeletonRow()
                    .padding(.horizontal, 16)
            }
            Spacer()
        }
        .padding(.top, 8)
    }

    /// P3 错误态:不弹窗,列表位一行可点重试。
    private var failedState: some View {
        VStack {
            Spacer()
            Button {
                Task { await store?.refresh() }
            } label: {
                Label("没加载出来,点这里重试", systemImage: "arrow.clockwise")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }
            Spacer()
        }
        .frame(maxWidth: .infinity)
    }

    /// P3 空态 + F3 轻引导:[创建你的第一个伙伴] 大按钮。
    /// §4 新身份空态:有伙伴但当前身份无会话 → 引导去伙伴页,不引导创建伙伴。
    private func emptyState(_ store: ConversationListStore?) -> some View {
        if let store, store.hasCharacters, let identityName = appState.identity.current?.username {
            return AnyView(
                VStack(spacing: 0) {
                    BBEmptyState(
                        title: "以 \(identityName) 的身份,去认识 TA 们吧",
                        message: "伙伴们都还在,去伙伴页找 TA 开始聊天"
                    )
                    BBPrimaryButton("去伙伴页") {
                        appState.selectedTab = .characters
                    }
                    .padding(.horizontal, 48)
                    .padding(.bottom, 72)
                }
            )
        }
        return AnyView(
            VStack(spacing: 0) {
                BBEmptyState(
                    title: "这里还空着,TA 在等你",
                    message: "创建伙伴后,TA 会一直在这里陪你"
                )
                BBPrimaryButton("创建你的第一个伙伴") {
                    showCreateSheet = true
                }
                .padding(.horizontal, 48)
                .padding(.bottom, 72)
            }
        )
    }

    private func conversationList(_ store: ConversationListStore) -> some View {
        VStack(spacing: 0) {
            if store.isShowingStaleCache {
                Text("内容可能不是最新")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 6)
            }
            List(store.items) { item in
                Button {
                    chatTarget = ChatTarget(
                        conversationId: item.id,
                        characterId: item.characterId,
                        characterName: item.displayName,
                        characterAvatarUrl: item.characterAvatarUrl,
                        messageCount: item.messageCount
                    )
                } label: {
                    ConversationRowView(item: item)
                }
                .buttonStyle(.plain)
                // 置顶行一抹极淡杏茶(功能性状态,不占主色装饰预算)。
                .listRowBackground(
                    item.isPinned ? Color.bbAccent.opacity(0.06) : Color.clear
                )
                .contextMenu {
                    Button {
                        store.togglePin(item)
                    } label: {
                        Label(item.isPinned ? "取消置顶" : "置顶", systemImage: item.isPinned ? "pin.slash" : "pin")
                    }
                    Button(role: .destructive) {
                        deleteTarget = item
                    } label: {
                        Label("删除会话", systemImage: "trash")
                    }
                }
            }
            .listStyle(.plain)
            .listRowSeparatorTint(Color.bbSeparator)
            .scrollContentBackground(.hidden)
        }
    }

    // MARK: - 动作

    private func prepareAndLoad() async {
        if store == nil {
            store = ConversationListStore(
                client: appState.client,
                container: appState.modelContainer,
                identity: appState.identity,
                pins: pins,
                readMarks: readMarks,
                onSessionExpired: { appState.noteSessionExpired() }
            )
        }
        await store?.load()
    }

    /// 创建伙伴成功(F3 落点):关掉表单后直接进聊天页占位。
    private func openPendingChat() {
        guard let pendingChatTarget else { return }
        chatTarget = pendingChatTarget
        self.pendingChatTarget = nil
        Task { await store?.refresh() }
    }
}

#Preview("浅色") {
    ConversationListView()
        .environment(AppState())
        .environment(AppState().avatarImages)
        .preferredColorScheme(.light)
}

#Preview("深色") {
    ConversationListView()
        .environment(AppState())
        .environment(AppState().avatarImages)
        .preferredColorScheme(.dark)
}
