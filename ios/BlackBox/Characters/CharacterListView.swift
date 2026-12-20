import SwiftUI
import Networking
import DesignSystem

/// 伙伴 Tab(简版列表):所有伙伴一行一个,右上角 + 进创建页;
/// 点伙伴进主页(P6);编辑入口在主页右上角(波 4 起,列表不再放长按编辑)。
struct CharacterListView: View {
    /// 同一 NavigationStack 内伙伴主页目的地(编辑表单由主页内部管理)。
    enum Destination: Identifiable, Hashable {
        case detail(CharacterSummary)

        var id: String {
            switch self {
            case let .detail(character): "detail-\(character.id)"
            }
        }
    }

    @Environment(AppState.self) private var appState

    @State private var store: CharacterListStore?
    @State private var searchText = ""
    @State private var showCreateSheet = false
    @State private var destination: Destination?
    @State private var chatTarget: ChatTarget?
    @State private var pendingChatTarget: ChatTarget?
    @State private var startingChatCharacterId: String?

    private var filteredItems: [CharacterSummary] {
        guard let store else { return [] }
        let query = searchText.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !query.isEmpty else { return store.items }
        return store.items.filter { $0.name.localizedCaseInsensitiveContains(query) }
    }

    private var hidesTabBar: Bool {
        destination != nil || chatTarget != nil
    }

    var body: some View {
        BBTabNavigationStack(hidesTabBar: hidesTabBar) {
            content
                .bbPaperBackdrop()
                .navigationTitle("伙伴")
                .toolbar {
                    ToolbarItem(placement: .primaryAction) {
                        Button {
                            showCreateSheet = true
                        } label: {
                            Image(systemName: "plus")
                        }
                        .accessibilityLabel("创建伙伴")
                        .keyboardShortcut("n", modifiers: .command)
                    }
                }
                .refreshable { await store?.refresh() }
                .task { await prepareAndLoad() }
                .onChange(of: appState.identity.current?.id) { old, new in
                    // 身份切换(§5):本 Tab 栈里的聊天页(可能正在流式)一并弹回列表,
                    // 流式任务后台继续(波 3 已保证不随页面取消)。
                    guard old != nil, new != nil, old != new else { return }
                    chatTarget = nil
                }
                .onChange(of: appState.selectedTab) { _, tab in
                    if tab == .characters, store != nil {
                        Task { await store?.refresh() }
                    }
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
                .navigationDestination(item: $destination) { destination in
                    switch destination {
                    case let .detail(character):
                        CharacterDetailView(
                            character: character,
                            client: appState.client,
                            onSessionExpired: { appState.noteSessionExpired() },
                            onEdited: { updated in
                                store?.noteEdited(updated)
                                Task { await store?.refresh() }
                            },
                            onDeleted: {
                                store?.noteDeleted(characterId: character.id)
                                self.destination = nil
                            }
                        )
                    }
                }
                .navigationDestination(item: $chatTarget) { target in
                    ChatView(
                        target: target,
                        onCharacterDeleted: {
                            chatTarget = nil
                            Task { await store?.refresh() }
                        }
                    )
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
            .accessibilityLabel("正在加载伙伴")
        case .failed:
            VStack {
                Spacer()
                Button {
                    Task { await store?.refresh() }
                } label: {
                    Label("没加载出来，点这里重试", systemImage: "arrow.clockwise")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .frame(minHeight: 44)
                        .padding(.horizontal, 16)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                Spacer()
            }
            .bbReadableWidth(760)
        case .loaded:
            if let store, !store.items.isEmpty {
                characterList(store)
            } else {
                emptyState
            }
        }
    }

    private var emptyState: some View {
        VStack(spacing: 0) {
            BBEmptyState(
                title: "这里还空着，TA 在等你",
                message: "创建你的第一个伙伴，开始一段对话"
            )
            BBPrimaryButton("创建你的第一个伙伴") {
                showCreateSheet = true
            }
            .padding(.horizontal, 48)
            .bbReadableWidth(520)
            .padding(.bottom, 72)
        }
    }

    private func characterList(_ store: CharacterListStore) -> some View {
        VStack(spacing: 0) {
            if store.isShowingStaleCache {
                Text("内容可能不是最新")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 6)
            }
            List {
                if filteredItems.isEmpty && !searchText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                    ContentUnavailableView.search(text: searchText)
                        .listRowBackground(Color.clear)
                        .listRowSeparator(.hidden)
                } else {
                    ForEach(filteredItems) { character in
                        HStack(spacing: 8) {
                            Button {
                                destination = .detail(character)
                            } label: {
                                // 与会话列表行同笔法:48 头像 + 名字 + 灰褐摘要。
                                HStack(spacing: 12) {
                                    CharacterAvatarView(name: character.name, avatarUrl: character.avatarUrl, size: 48)
                                        .accessibilityHidden(true)
                                    VStack(alignment: .leading, spacing: 4) {
                                        Text(character.name)
                                            .font(.bbListTitle)
                                            .foregroundStyle(Color.bbInk)
                                            .lineLimit(2)
                                        Text("相识于 \(character.createdAt.formatted(.dateTime.year().month().day()))")
                                            .font(.bbCaption)
                                            .monospacedDigit()
                                            .foregroundStyle(Color.bbSubtext)
                                            .lineLimit(2)
                                    }
                                    Spacer(minLength: 8)
                                    Image(systemName: "chevron.right")
                                        .font(.caption)
                                        .foregroundStyle(Color.bbSubtext)
                                        .accessibilityHidden(true)
                                }
                                .padding(.vertical, 4)
                                .contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)

                            Button {
                                Task { await startQuickChat(character) }
                            } label: {
                                Group {
                                    if startingChatCharacterId == character.id {
                                        ProgressView()
                                            .controlSize(.small)
                                    } else {
                                        Image(systemName: "bubble.left")
                                            .font(.body)
                                            .foregroundStyle(Color.bbAccent)
                                    }
                                }
                                .frame(width: 44, height: 44)
                                .contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)
                            .disabled(startingChatCharacterId != nil)
                            .accessibilityLabel("和 \(character.name) 聊天")
                            .accessibilityHint("直接打开或开始对话")
                        }
                        .listRowBackground(Color.clear)
                        .listRowSeparatorTint(Color.bbSeparator)
                        .swipeActions(edge: .leading, allowsFullSwipe: true) {
                            Button {
                                Task { await startQuickChat(character) }
                            } label: {
                                Label("聊天", systemImage: "bubble.left")
                            }
                            .tint(Color.bbAccent)
                        }
                    }
                }
            }
            .listStyle(.plain)
            .scrollContentBackground(.hidden)
            .bbReadableWidth(760)
            .searchable(text: $searchText, prompt: "搜索伙伴")
        }
    }

    private func prepareAndLoad() async {
        if store == nil {
            store = CharacterListStore(
                client: appState.client,
                container: appState.modelContainer,
                onSessionExpired: { appState.noteSessionExpired() }
            )
        }
        await store?.load()
    }

    /// 从伙伴列表直接进入或新建与 TA 的当前身份会话（后端对同一伙伴×身份幂等）。
    private func startQuickChat(_ character: CharacterSummary) async {
        guard startingChatCharacterId == nil else { return }
        let capturedIdentityId = appState.identity.current?.id
        startingChatCharacterId = character.id
        defer { startingChatCharacterId = nil }
        do {
            let conversation = try await appState.client.createConversation(
                characterId: character.id,
                userProfileId: capturedIdentityId
            )
            guard appState.identity.current?.id == capturedIdentityId, !Task.isCancelled else { return }
            chatTarget = ChatTarget(
                conversationId: conversation.id,
                characterId: character.id,
                characterName: character.name,
                characterAvatarUrl: character.avatarUrl,
                conversationTitle: conversation.title,
                messageCount: Int(conversation.messageCount)
            )
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            store?.toast = BBToastMessage("暂时无法打开对话，请稍后再试", isError: true)
        }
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
    CharacterListView()
        .environment(AppState())
        .environment(AppState().avatarImages)
        .preferredColorScheme(.light)
}

#Preview("深色") {
    CharacterListView()
        .environment(AppState())
        .environment(AppState().avatarImages)
        .preferredColorScheme(.dark)
}
