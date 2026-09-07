import SwiftUI
import Networking
import DesignSystem

/// 身份删除引导(§7)里的一行:该身份绑定的一个会话窗口。
struct BoundConversation: Identifiable, Equatable, Hashable {
    let id: String // conversation id
    let characterName: String
    let characterAvatarUrl: String?
    let messageCount: Int

    var displayName: String { characterName.isEmpty ? "伙伴" : characterName }
}

/// 删身份前置检查(§7:不级联,仍绑会话时后端 409,UI 引导逐个删)。
enum IdentityDeletionFlow {
    /// 该身份绑定的全部会话(不过滤 status,与后端 409 计数口径一致)。
    static func boundConversations(
        client: BlackBoxClient,
        profileId: String
    ) async throws -> [BoundConversation] {
        async let conversationsTask = fetchAllConversations(client: client)
        async let charactersTask = client.listCharacters()
        let (conversations, characters) = try await (conversationsTask, charactersTask)
        let characterById = Dictionary(uniqueKeysWithValues: characters.map { ($0.id, $0) })
        return conversations
            .filter { $0.userProfileId == profileId }
            .sorted { $0.updatedAt > $1.updatedAt }
            .map { conversation in
                let character = characterById[conversation.characterId]
                return BoundConversation(
                    id: conversation.id,
                    characterName: character?.name ?? "",
                    characterAvatarUrl: character?.avatarUrl,
                    messageCount: Int(conversation.messageCount)
                )
            }
    }

    /// 拉全量会话(游标分页,封顶 10 页防御,与 ConversationListStore 同口径)。
    private static func fetchAllConversations(
        client: BlackBoxClient
    ) async throws -> [Components.Schemas.ConversationResponse] {
        var all: [Components.Schemas.ConversationResponse] = []
        var cursor: String?
        for _ in 0 ..< 10 {
            let page = try await client.listConversations(cursor: cursor, limit: 50)
            all.append(contentsOf: page.items)
            guard page.hasMore, let next = page.nextCursor else { break }
            cursor = next
        }
        return all
    }
}

/// 删除身份引导页(§7):该身份下还有会话窗口时不让直接删,
/// 逐条删窗口(文案「删除后,TA 会忘掉以 X 身份共度的这段经历」),
/// 清空后出现「现在可以删除身份了」按钮。
struct DeleteIdentityGuideView: View {
    let identity: IdentityStore.Identity
    let initialConversations: [BoundConversation]
    /// 身份删除成功:父级(身份管理页)弹 toast。
    var onDeleted: () -> Void

    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss

    @State private var conversations: [BoundConversation]
    @State private var deleteTarget: BoundConversation?
    @State private var isDeletingIdentity = false
    @State private var toast: BBToastMessage?

    init(
        identity: IdentityStore.Identity,
        initialConversations: [BoundConversation],
        onDeleted: @escaping () -> Void
    ) {
        self.identity = identity
        self.initialConversations = initialConversations
        self.onDeleted = onDeleted
        _conversations = State(initialValue: initialConversations)
    }

    var body: some View {
        content
            .bbPaperBackdrop()
            .navigationTitle("删除「\(identity.username)」")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar(.hidden, for: .tabBar)
            .alert("删除会话?", isPresented: Binding(
                get: { deleteTarget != nil },
                set: { if !$0 { deleteTarget = nil } }
            ), presenting: deleteTarget) { conversation in
                Button("删除", role: .destructive) {
                    Task { await deleteConversation(conversation) }
                    deleteTarget = nil
                }
                Button("取消", role: .cancel) { deleteTarget = nil }
            } message: { _ in
                // §7 删除语义文案(定稿原文)。
                Text("删除后,TA 会忘掉以 \(identity.username) 身份共度的这段经历")
            }
            .bbToast($toast)
    }

    @ViewBuilder
    private var content: some View {
        if conversations.isEmpty {
            // 窗口已清空:放行删除身份。
            VStack(spacing: 20) {
                Spacer()
                BBEmptyState(
                    title: "这段经历已经清空",
                    message: "「\(identity.username)」下已经没有会话窗口"
                )
                BBPrimaryButton("现在可以删除身份了", isLoading: isDeletingIdentity) {
                    Task { await deleteIdentity() }
                }
                .padding(.horizontal, 48)
                Spacer()
            }
        } else {
            List {
                Section {
                    ForEach(conversations) { conversation in
                        HStack(spacing: 12) {
                            CharacterAvatarView(
                                name: conversation.displayName,
                                avatarUrl: conversation.characterAvatarUrl,
                                size: 40
                            )
                            VStack(alignment: .leading, spacing: 2) {
                                Text(conversation.displayName)
                                    .font(.bbListTitle)
                                    .foregroundStyle(Color.bbInk)
                                Text("\(conversation.messageCount) 条消息")
                                    .font(.bbCaption)
                                    .foregroundStyle(Color.bbSubtext)
                            }
                            Spacer()
                        }
                        .padding(.vertical, 4)
                        .swipeActions(edge: .trailing) {
                            Button(role: .destructive) { deleteTarget = conversation } label: {
                                Label("删除", systemImage: "trash")
                            }
                            .tint(Color.bbDanger)
                        }
                        .contextMenu {
                            Button(role: .destructive) { deleteTarget = conversation } label: {
                                Label("删除会话", systemImage: "trash")
                            }
                        }
                    }
                } header: {
                    Text("「\(identity.username)」还有 \(conversations.count) 个会话窗口。删除身份前,需要逐个删掉它们:")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .textCase(nil)
                }
            }
            .listStyle(.insetGrouped)
            .listRowBackground(Color.bbCard)
            .listRowSeparatorTint(Color.bbSeparator)
            .scrollContentBackground(.hidden)
        }
    }

    private func deleteConversation(_ conversation: BoundConversation) async {
        do {
            try await appState.client.deleteConversation(id: conversation.id)
            conversations.removeAll { $0.id == conversation.id }
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("没删掉,稍后再试", isError: true)
        }
    }

    private func deleteIdentity() async {
        guard !isDeletingIdentity else { return }
        isDeletingIdentity = true
        defer { isDeletingIdentity = false }
        do {
            // 删的是当前身份时,IdentityStore 自动切回默认身份(回落逻辑)。
            try await appState.identity.deleteIdentity(id: identity.id)
            onDeleted()
            dismiss()
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch let error as APIError {
            // 409 兜底:删除期间别的端又开了窗口;重新拉一遍让用户接着删。
            if case .http(409, _, _, _) = error {
                await reloadBoundConversations()
            } else {
                toast = BBToastMessage("没删掉,稍后再试", isError: true)
            }
        } catch {
            toast = BBToastMessage("没删掉,稍后再试", isError: true)
        }
    }

    private func reloadBoundConversations() async {
        do {
            conversations = try await IdentityDeletionFlow.boundConversations(
                client: appState.client,
                profileId: identity.id
            )
            if !conversations.isEmpty {
                toast = BBToastMessage("还有会话窗口没删完", isError: true)
            }
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("没删掉,稍后再试", isError: true)
        }
    }
}

#Preview("浅色-待删窗口") {
    NavigationStack {
        DeleteIdentityGuideView(
            identity: IdentityStore.Identity(id: "b", username: "夜行者", avatarUrl: nil, isDefault: false),
            initialConversations: [
                BoundConversation(id: "c1", characterName: "小满", characterAvatarUrl: nil, messageCount: 42),
                BoundConversation(id: "c2", characterName: "阿灿", characterAvatarUrl: nil, messageCount: 3),
            ]
        ) {}
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.light)
}

#Preview("深色-可删除") {
    NavigationStack {
        DeleteIdentityGuideView(
            identity: IdentityStore.Identity(id: "b", username: "夜行者", avatarUrl: nil, isDefault: false),
            initialConversations: []
        ) {}
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.dark)
}
