import SwiftUI
import Networking
import DesignSystem

/// 身份删除引导里的一行：该身份绑定的一段对话。
struct BoundConversation: Identifiable, Equatable, Hashable {
    let id: String
    let characterName: String
    let characterAvatarUrl: String?
    let messageCount: Int

    var displayName: String { characterName.isEmpty ? "伙伴" : characterName }
}

/// 删身份前置检查：不级联，仍绑对话时后端 409，UI 引导清空后再删身份。
enum IdentityDeletionFlow {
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

    private static func fetchAllConversations(
        client: BlackBoxClient
    ) async throws -> [Components.Schemas.ConversationResponse] {
        var all: [Components.Schemas.ConversationResponse] = []
        var cursor: String?
        var seenCursors: Set<String> = []
        while true {
            let page = try await client.listConversations(cursor: cursor, limit: 50)
            all.append(contentsOf: page.items)
            guard page.hasMore, let next = page.nextCursor, seenCursors.insert(next).inserted else { break }
            cursor = next
        }
        return all
    }
}

/// 删除身份引导页：支持一键清空全部关联对话（或逐条删除），清空后出现永久删除身份入口。
struct DeleteIdentityGuideView: View {
    let identity: IdentityStore.Identity
    let initialConversations: [BoundConversation]
    var onDeleted: () -> Void

    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss

    @State private var conversations: [BoundConversation]
    @State private var deleteTarget: BoundConversation?
    @State private var showBatchDeleteConfirm = false
    @State private var isBatchDeleting = false
    @State private var batchDeletedCount = 0
    @State private var batchTotalCount = 0
    @State private var showFinalDeleteConfirm = false
    @State private var isDeletingIdentity = false
    @State private var toast: BBToastMessage?
    @State private var warningHaptic = 0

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
            .alert("删除对话？", isPresented: Binding(
                get: { deleteTarget != nil },
                set: { if !$0 { deleteTarget = nil } }
            ), presenting: deleteTarget) { conversation in
                Button("删除", role: .destructive) {
                    warningHaptic += 1
                    Task { await deleteConversation(conversation) }
                    deleteTarget = nil
                }
                Button("取消", role: .cancel) { deleteTarget = nil }
            } message: { _ in
                Text("删除后，TA 会忘掉以「\(identity.username)」身份共度的这段经历。")
            }
            .alert("清空全部 \(conversations.count) 段对话？", isPresented: $showBatchDeleteConfirm) {
                Button("全部删除", role: .destructive) {
                    warningHaptic += 1
                    Task { await deleteAllConversations() }
                }
                Button("取消", role: .cancel) {}
            } message: {
                Text("删除后，TA 会忘掉以「\(identity.username)」身份共度的全部经历，操作不可撤销。")
            }
            .alert("确认删除身份？", isPresented: $showFinalDeleteConfirm) {
                Button("永久删除身份", role: .destructive) {
                    warningHaptic += 1
                    Task { await deleteIdentity() }
                }
                Button("取消", role: .cancel) {}
            } message: {
                Text("删除「\(identity.username)」后不可恢复。")
            }
            .bbToast($toast)
            .sensoryFeedback(.warning, trigger: warningHaptic)
    }

    @ViewBuilder
    private var content: some View {
        if conversations.isEmpty {
            VStack(spacing: 20) {
                Spacer()
                BBEmptyState(
                    title: "这段经历已经清空",
                    message: "「\(identity.username)」下已经没有对话"
                )
                Button(role: .destructive) {
                    showFinalDeleteConfirm = true
                } label: {
                    ZStack {
                        Text("永久删除这个身份")
                            .font(.headline)
                            .opacity(isDeletingIdentity ? 0 : 1)
                        if isDeletingIdentity {
                            ProgressView()
                                .tint(Color.bbOnAccent)
                        }
                    }
                    .padding(.horizontal, 20)
                    .padding(.vertical, 13)
                    .frame(maxWidth: .infinity, minHeight: 50)
                    .foregroundStyle(Color.bbOnAccent)
                    .background(Color.bbDanger, in: Capsule())
                }
                .buttonStyle(.plain)
                .disabled(isDeletingIdentity)
                .padding(.horizontal, 24)
                .bbReadableWidth(520)
                Spacer()
            }
        } else {
            List {
                Section {
                    Button(role: .destructive) {
                        showBatchDeleteConfirm = true
                    } label: {
                        HStack(spacing: 10) {
                            if isBatchDeleting {
                                ProgressView()
                                    .controlSize(.small)
                                    .tint(Color.bbDanger)
                                Text("正在清空（\(batchDeletedCount)/\(batchTotalCount)）…")
                                    .font(.bbListTitle)
                                    .monospacedDigit()
                                    .foregroundStyle(Color.bbDanger)
                            } else {
                                Image(systemName: "trash")
                                    .font(.body)
                                    .foregroundStyle(Color.bbDanger)
                                    .accessibilityHidden(true)
                                Text("一键清空全部 \(conversations.count) 段对话")
                                    .font(.bbListTitle)
                                    .monospacedDigit()
                                    .foregroundStyle(Color.bbDanger)
                            }
                        }
                        .frame(maxWidth: .infinity, minHeight: 44)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .disabled(isBatchDeleting)
                    .listRowBackground(Color.bbCard)
                    .listRowSeparatorTint(Color.bbSeparator)
                } header: {
                    Text("「\(identity.username)」还有 \(conversations.count) 段对话，删除身份前需要先清空它们。")
                        .font(.bbCaption)
                        .monospacedDigit()
                        .foregroundStyle(Color.bbSubtext)
                        .textCase(nil)
                }

                Section {
                    ForEach(conversations) { conversation in
                        HStack(spacing: 12) {
                            CharacterAvatarView(
                                name: conversation.displayName,
                                avatarUrl: conversation.characterAvatarUrl,
                                size: 40
                            )
                            .accessibilityHidden(true)
                            VStack(alignment: .leading, spacing: 2) {
                                Text(conversation.displayName)
                                    .font(.bbListTitle)
                                    .foregroundStyle(Color.bbInk)
                                Text("\(conversation.messageCount) 条消息")
                                    .font(.bbCaption)
                                    .monospacedDigit()
                                    .foregroundStyle(Color.bbSubtext)
                            }
                            Spacer()
                            Button(role: .destructive) {
                                deleteTarget = conversation
                            } label: {
                                Image(systemName: "trash")
                                    .font(.body)
                                    .foregroundStyle(isBatchDeleting ? Color.bbSubtext : Color.bbDanger)
                                    .frame(width: 44, height: 44)
                                    .contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)
                            .disabled(isBatchDeleting)
                            .accessibilityLabel("删除与 \(conversation.displayName) 的对话")
                        }
                        .padding(.vertical, 2)
                        .listRowBackground(Color.bbCard)
                        .listRowSeparatorTint(Color.bbSeparator)
                        .swipeActions(edge: .trailing) {
                            if !isBatchDeleting {
                                Button(role: .destructive) { deleteTarget = conversation } label: {
                                    Label("删除", systemImage: "trash")
                                }
                                .tint(Color.bbDanger)
                            }
                        }
                        .contextMenu {
                            if !isBatchDeleting {
                                Button(role: .destructive) { deleteTarget = conversation } label: {
                                    Label("删除对话", systemImage: "trash")
                                }
                            }
                        }
                    }
                }
            }
            .listStyle(.insetGrouped)
            .scrollContentBackground(.hidden)
        }
    }

    private func deleteConversation(_ conversation: BoundConversation) async {
        guard !isBatchDeleting else { return }
        do {
            try await appState.client.deleteConversation(id: conversation.id)
            conversations.removeAll { $0.id == conversation.id }
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("没删掉，稍后再试", isError: true)
        }
    }

    private func deleteAllConversations() async {
        guard !isBatchDeleting, !conversations.isEmpty else { return }
        let targets = conversations
        isBatchDeleting = true
        batchTotalCount = targets.count
        batchDeletedCount = 0
        defer {
            isBatchDeleting = false
            batchTotalCount = 0
            batchDeletedCount = 0
        }

        var failedCount = 0
        for conversation in targets {
            do {
                try await appState.client.deleteConversation(id: conversation.id)
                conversations.removeAll { $0.id == conversation.id }
                batchDeletedCount += 1
            } catch APIError.unauthenticated {
                appState.noteSessionExpired()
                return
            } catch {
                failedCount += 1
            }
        }
        if failedCount > 0 {
            toast = BBToastMessage("有 \(failedCount) 段对话没删掉，请重试", isError: true)
        }
    }

    private func deleteIdentity() async {
        guard !isDeletingIdentity else { return }
        isDeletingIdentity = true
        defer { isDeletingIdentity = false }
        do {
            try await appState.identity.deleteIdentity(id: identity.id)
            onDeleted()
            dismiss()
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch let error as APIError {
            if case .http(409, _, _, _) = error {
                await reloadBoundConversations()
            } else {
                toast = BBToastMessage("没删掉，稍后再试", isError: true)
            }
        } catch {
            toast = BBToastMessage("没删掉，稍后再试", isError: true)
        }
    }

    private func reloadBoundConversations() async {
        do {
            conversations = try await IdentityDeletionFlow.boundConversations(
                client: appState.client,
                profileId: identity.id
            )
            if !conversations.isEmpty {
                toast = BBToastMessage("还有对话没清空", isError: true)
            }
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("没删掉，稍后再试", isError: true)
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
