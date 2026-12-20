import SwiftUI
import Networking
import DesignSystem

/// 会话列表 ←→ 聊天页(P4)的导航载体。
struct ChatTarget: Identifiable, Hashable {
    let conversationId: String
    let characterId: String
    let characterName: String
    let characterAvatarUrl: String?
    var conversationTitle: String? = nil
    var messageCount: Int? = nil

    var id: String { conversationId }
}

/// P3 会话列表页(默认首页,F6 日常回访入口)。
/// 支持原生左右轻扫(置顶 / 删除)、搜索过滤、顶栏新建伙伴入口与宽屏可读宽度约束。
struct ConversationListView: View {
    @Environment(AppState.self) private var appState

    @State private var store: ConversationListStore?
    @State private var storeScope: String?

    @State private var showCreateSheet = false
    @State private var showArchivedView = false
    @State private var chatTarget: ChatTarget?
    @State private var pendingChatTarget: ChatTarget?
    @State private var deleteTarget: ConversationListStore.Item?
    @State private var searchText = ""
    @State private var pinHaptic = 0
    @State private var deleteHaptic = 0

    private var hidesTabBar: Bool {
        showArchivedView || chatTarget != nil
    }

    var body: some View {
        BBTabNavigationStack(hidesTabBar: hidesTabBar) {
            content
                .bbPaperBackdrop()
                .navigationTitle("对话")
                .toolbar {
                    if appState.identity.showsIdentityUI {
                        ToolbarItem(placement: .topBarLeading) {
                            identitySwitcherMenu
                        }
                    }
                    ToolbarItem(placement: .topBarTrailing) {
                        Menu {
                            Button {
                                showArchivedView = true
                            } label: {
                                Label("已归档对话", systemImage: "archivebox")
                            }
                        } label: {
                            Image(systemName: "ellipsis.circle")
                        }
                        .accessibilityLabel("更多")
                    }
                    ToolbarItem(placement: .primaryAction) {
                        Button {
                            showCreateSheet = true
                        } label: {
                            Label("新建伙伴", systemImage: "person.badge.plus")
                        }
                        .accessibilityLabel("新建伙伴")
                        .keyboardShortcut("n", modifiers: .command)
                    }
                }
                .refreshable { await store?.refresh() }
                .task { await prepareAndLoad() }
                .onChange(of: appState.identity.userId) { old, new in
                    guard old != new else { return }
                    chatTarget = nil
                    Task { await prepareAndLoad() }
                }
                .onChange(of: appState.identity.current?.id) { old, new in
                    guard old != nil, new != nil, old != new else { return }
                    chatTarget = nil
                    Task { await store?.identityDidChange() }
                }
                .onChange(of: appState.pendingChatOpen) { _, pending in
                    guard let pending else { return }
                    appState.pendingChatOpen = nil
                    chatTarget = pending
                    Task { await store?.refresh() }
                }
                .onChange(of: chatTarget) { old, new in
                    if old != nil && new == nil {
                        store?.reloadDrafts()
                        Task { await store?.refresh() }
                    }
                }
                .onChange(of: appState.selectedTab) { _, tab in
                    if tab == .conversations, store != nil {
                        store?.reloadDrafts()
                        Task { await store?.refresh() }
                    }
                }
                .task(id: appState.pendingDeepLink) {
                    await consumeChatDeepLinkIfNeeded()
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
                    .presentationSizing(.form)
                }
                .navigationDestination(isPresented: $showArchivedView) {
                    ArchivedConversationsView {
                        Task { await store?.refresh() }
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
                        onTitleChanged: { title in
                            store?.updateTitle(conversationId: target.conversationId, title: title)
                        },
                        onCharacterEdited: { updated in
                            store?.updateCharacter(id: updated.id, name: updated.name, avatarUrl: updated.avatarUrl)
                        },
                        onCharacterDeleted: {
                            chatTarget = nil
                            Task { await store?.refresh() }
                        }
                    )
                }
                .alert(
                    "删除对话？",
                    isPresented: Binding(
                        get: { deleteTarget != nil },
                        set: { if !$0 { deleteTarget = nil } }
                    ),
                    presenting: deleteTarget
                ) { item in
                    Button("删除", role: .destructive) {
                        deleteHaptic += 1
                        Task { await store?.delete(item) }
                    }
                    Button("取消", role: .cancel) {}
                } message: { _ in
                    Text("删除后，这段对话和 TA 在这段对话里记住的事都会被清除。")
                }
                .bbToast(Binding(
                    get: { store?.toast },
                    set: { store?.toast = $0 }
                ))
                .sensoryFeedback(.selection, trigger: pinHaptic)
                .sensoryFeedback(.warning, trigger: deleteHaptic)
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

    /// 多身份快捷切换胶囊（仅在 identities.count > 1 时显示）。
    private var identitySwitcherMenu: some View {
        let current = appState.identity.current
        return Menu {
            ForEach(appState.identity.identities) { identity in
                Button {
                    guard identity.id != current?.id else { return }
                    appState.identity.switchTo(identity)
                    store?.toast = BBToastMessage("已切换到 \(identity.username)")
                } label: {
                    let title = identity.isDefault ? "\(identity.username)（默认）" : identity.username
                    if identity.id == current?.id {
                        Label(title, systemImage: "checkmark")
                    } else {
                        Text(title)
                    }
                }
            }
        } label: {
            HStack(spacing: 6) {
                Image(systemName: "person.2")
                    .font(.caption)
                    .foregroundStyle(Color.bbAccent)
                    .accessibilityHidden(true)
                Text(current?.username ?? "身份")
                    .font(.bbCaption.weight(.medium))
                    .foregroundStyle(Color.bbInk)
                    .lineLimit(1)
                Image(systemName: "chevron.down")
                    .font(.caption2)
                    .foregroundStyle(Color.bbSubtext)
                    .accessibilityHidden(true)
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 6)
            .frame(minHeight: 44)
            .contentShape(Rectangle())
            .background(Color.bbCard, in: Capsule())
            .overlay {
                Capsule().strokeBorder(Color.bbSeparator, lineWidth: 0.5)
            }
        }
        .accessibilityLabel("切换身份")
        .accessibilityValue(current?.username ?? "未选择")
        .accessibilityHint("点按切换当前聊天的身份")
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
        .bbReadableWidth(760)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("正在加载对话列表")
    }

    private var failedState: some View {
        VStack {
            Spacer()
            Button {
                Task { await store?.refresh() }
            } label: {
                Label("没加载出来，点这里重试", systemImage: "arrow.clockwise")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .padding(.horizontal, 16)
                    .frame(minHeight: 44)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            Spacer()
        }
        .frame(maxWidth: .infinity)
    }

    @ViewBuilder
    private func emptyState(_ store: ConversationListStore?) -> some View {
        if let store, store.hasCharacters {
            let identityName = appState.identity.showsIdentityUI ? appState.identity.current?.username : nil
            let title = identityName.map { "以 \($0) 的身份，去认识 TA 们吧" } ?? "还没有进行中的对话"
            let message = identityName != nil
                ? "伙伴们都还在，去伙伴页找 TA 开始聊天"
                : "去伙伴页找 TA 开始聊天"
            VStack(spacing: 0) {
                BBEmptyState(
                    title: title,
                    message: message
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
                    title: "这里还空着，TA 在等你",
                    message: "创建伙伴后，TA 会一直在这里陪你"
                )
                BBPrimaryButton("创建你的第一个伙伴") {
                    showCreateSheet = true
                }
                .padding(.horizontal, 32)
                .bbReadableWidth(520)
                .padding(.bottom, 72)
            }
        }
    }

    private func filteredItems(in store: ConversationListStore) -> [ConversationListStore.Item] {
        store.filteredItems(matching: searchText)
    }

    private func conversationList(_ store: ConversationListStore) -> some View {
        let displayed = filteredItems(in: store)
        return VStack(spacing: 0) {
            if store.isShowingStaleCache {
                Text("内容可能不是最新")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 6)
            }
            List {
                if displayed.isEmpty, !searchText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                    Text("没有找到与「\(searchText)」相关的对话")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .frame(maxWidth: .infinity, alignment: .center)
                        .padding(.vertical, 28)
                        .listRowBackground(Color.clear)
                        .listRowSeparator(.hidden)
                }
                ForEach(displayed) { item in
                    Button {
                        chatTarget = ChatTarget(
                            conversationId: item.id,
                            characterId: item.characterId,
                            characterName: item.resolvedCharacterName,
                            characterAvatarUrl: item.characterAvatarUrl,
                            conversationTitle: item.title,
                            messageCount: item.messageCount
                        )
                    } label: {
                        ConversationRowView(
                            item: item,
                            timeZone: appState.timezoneSelection.timeZone
                        )
                    }
                    .buttonStyle(.plain)
                    .listRowBackground(
                        item.isPinned ? Color.bbAccent.opacity(0.06) : Color.clear
                    )
                    .listRowSeparatorTint(Color.bbSeparator)
                    .swipeActions(edge: .leading, allowsFullSwipe: true) {
                        Button {
                            pinHaptic += 1
                            store.togglePin(item)
                        } label: {
                            Label(item.isPinned ? "取消置顶" : "置顶", systemImage: item.isPinned ? "pin.slash" : "pin")
                        }
                        .tint(Color.bbAccent)
                    }
                    .swipeActions(edge: .trailing, allowsFullSwipe: false) {
                        Button(role: .destructive) {
                            deleteTarget = item
                        } label: {
                            Label("删除", systemImage: "trash")
                        }
                        .tint(Color.bbDanger)
                        Button {
                            Task { await store.archive(item) }
                        } label: {
                            Label("归档", systemImage: "archivebox")
                        }
                        .tint(Color.bbSubtext)
                    }
                    .contextMenu {
                        Button {
                            pinHaptic += 1
                            store.togglePin(item)
                        } label: {
                            Label(item.isPinned ? "取消置顶" : "置顶", systemImage: item.isPinned ? "pin.slash" : "pin")
                        }
                        Button {
                            Task { await store.archive(item) }
                        } label: {
                            Label("归档对话", systemImage: "archivebox")
                        }
                        Button(role: .destructive) {
                            deleteTarget = item
                        } label: {
                            Label("删除对话", systemImage: "trash")
                        }
                    }
                }
            }
            .listStyle(.plain)
            .scrollContentBackground(.hidden)
            .bbReadableWidth(760)
            .searchable(text: $searchText, prompt: "搜索对话")
        }
    }

    // MARK: - 动作

    private var currentScope: String {
        let serverKey = ServerIdentity.storageKey(for: appState.client.baseURL)
        let userPart = appState.identity.userId ?? "anonymous"
        return "\(serverKey).\(userPart)"
    }

    private func prepareAndLoad() async {
        let scope = currentScope
        if store == nil || storeScope != scope {
            storeScope = scope
            store = ConversationListStore(
                client: appState.client,
                container: appState.modelContainer,
                identity: appState.identity,
                pins: ConversationPinStore(scope: scope),
                readMarks: ConversationReadMarkStore(scope: scope),
                onSessionExpired: { appState.noteSessionExpired() }
            )
        }
        await store?.load()
    }

    private func openPendingChat() {
        guard let pendingChatTarget else { return }
        chatTarget = pendingChatTarget
        self.pendingChatTarget = nil
        Task { await store?.refresh() }
    }

    private func consumeChatDeepLinkIfNeeded() async {
        guard case let .chat(conversationId) = appState.pendingDeepLink else { return }
        appState.pendingDeepLink = nil
        if store == nil {
            await prepareAndLoad()
        }
        if let existing = store?.items.first(where: { $0.id.lowercased() == conversationId.lowercased() }) {
            chatTarget = ChatTarget(
                conversationId: existing.id,
                characterId: existing.characterId,
                characterName: existing.resolvedCharacterName,
                characterAvatarUrl: existing.characterAvatarUrl,
                conversationTitle: existing.title,
                messageCount: existing.messageCount
            )
            return
        }
        do {
            let conversation = try await appState.client.getConversation(id: conversationId)
            let characters = (try? await appState.client.listCharacters()) ?? []
            let matchedCharacter = characters.first { $0.id.lowercased() == conversation.characterId.lowercased() }
            let target = ChatTarget(
                conversationId: conversation.id,
                characterId: conversation.characterId,
                characterName: matchedCharacter?.name ?? conversation.title ?? "伙伴",
                characterAvatarUrl: matchedCharacter?.avatarUrl,
                conversationTitle: conversation.title,
                messageCount: Int(conversation.messageCount)
            )
            if let currentId = appState.identity.current?.id,
               currentId.lowercased() != conversation.userProfileId.lowercased(),
               let matchingIdentity = appState.identity.identities.first(where: {
                   $0.id.lowercased() == conversation.userProfileId.lowercased()
               }) {
                appState.identity.switchTo(matchingIdentity)
                appState.pendingChatOpen = target
            } else {
                chatTarget = target
                Task { await store?.refresh() }
            }
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch APIError.http(let status, _, _, _) where status == 404 {
            store?.toast = BBToastMessage("找不到这段对话，可能已被删除")
        } catch {
            store?.toast = BBToastMessage("暂时无法打开这段对话，请稍后再试", isError: true)
        }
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
