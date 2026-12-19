import SwiftUI
import SwiftData
import Networking
import Persistence
import DesignSystem

/// 已归档对话数据层：拉取 `status_filter=archived`，支持取消归档恢复至活跃列表。
@Observable
@MainActor
final class ArchivedConversationsStore {
    enum Phase: Equatable {
        case loading
        case loaded
        case failed
    }

    private let client: BlackBoxClient
    private let identity: IdentityStore
    private let container: ModelContainer?
    private let onSessionExpired: () -> Void
    private let onRestored: () -> Void
    private var loadGeneration = 0

    private(set) var phase: Phase = .loading
    private(set) var items: [ConversationListStore.Item] = []
    var toast: BBToastMessage?

    init(
        client: BlackBoxClient,
        identity: IdentityStore,
        container: ModelContainer?,
        onSessionExpired: @escaping () -> Void,
        onRestored: @escaping () -> Void
    ) {
        self.client = client
        self.identity = identity
        self.container = container
        self.onSessionExpired = onSessionExpired
        self.onRestored = onRestored
    }

    func load() async {
        loadGeneration &+= 1
        let expected = loadGeneration
        phase = items.isEmpty ? .loading : .loaded
        do {
            async let conversationsTask = fetchArchivedConversations()
            async let charactersTask = client.listCharacters()
            let (conversations, characters) = try await (conversationsTask, charactersTask)
            guard expected == loadGeneration, !Task.isCancelled else { return }
            let charById = Dictionary(uniqueKeysWithValues: characters.map { ($0.id, $0) })
            let currentProfileId = identity.current?.id
            let scoped = currentProfileId.map { id in
                conversations.filter { $0.userProfileId == id }
            } ?? conversations
            items = scoped
                .sorted { $0.updatedAt > $1.updatedAt }
                .map { conv in
                    let character = charById[conv.characterId]
                    return ConversationListStore.Item(
                        id: conv.id,
                        characterId: conv.characterId,
                        characterName: character?.name ?? "",
                        characterAvatarUrl: character?.avatarUrl,
                        userProfileId: conv.userProfileId,
                        userProfileName: conv.userProfileName,
                        title: conv.title,
                        lastMessage: conv.lastMessageContent,
                        updatedAt: conv.updatedAt,
                        messageCount: Int(conv.messageCount),
                        pinnedAt: nil,
                        unreadCount: 0,
                        isStreaming: false
                    )
                }
            phase = .loaded
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard expected == loadGeneration else { return }
            onSessionExpired()
        } catch {
            guard expected == loadGeneration else { return }
            phase = items.isEmpty ? .failed : .loaded
            if !items.isEmpty {
                toast = BBToastMessage("刷新失败，稍后再试", isError: true)
            }
        }
    }

    @discardableResult
    func unarchive(_ item: ConversationListStore.Item) async -> Bool {
        do {
            _ = try await client.updateConversationStatus(id: item.id, status: "active")
            items.removeAll { $0.id == item.id }
            markCachedConversationActive(id: item.id)
            toast = BBToastMessage("已恢复至对话列表")
            onRestored()
            return true
        } catch APIError.unauthenticated {
            onSessionExpired()
            return false
        } catch {
            toast = BBToastMessage("没恢复成功，稍后再试", isError: true)
            return false
        }
    }

    private func fetchArchivedConversations() async throws -> [Components.Schemas.ConversationResponse] {
        var all: [Components.Schemas.ConversationResponse] = []
        var cursor: String?
        for _ in 0 ..< 10 {
            let page = try await client.listConversations(
                cursor: cursor,
                limit: 50,
                statusFilter: "archived"
            )
            all.append(contentsOf: page.items)
            guard page.hasMore, let next = page.nextCursor else { break }
            cursor = next
        }
        return all
    }

    private func markCachedConversationActive(id: String) {
        guard let container else { return }
        let context = ModelContext(container)
        let targetId = id
        if let rows = try? context.fetch(FetchDescriptor<CachedConversation>(
            predicate: #Predicate { $0.id == targetId }
        )) {
            for row in rows {
                row.status = "active"
            }
            try? context.save()
        }
    }
}

/// 已归档对话页面：可点开阅读/继续，或左滑/长按「取消归档」恢复回主对话列表。
struct ArchivedConversationsView: View {
    var onRestored: () -> Void = {}

    @Environment(AppState.self) private var appState
    @State private var store: ArchivedConversationsStore?
    @State private var chatTarget: ChatTarget?

    var body: some View {
        content
            .bbPaperBackdrop()
            .navigationTitle("已归档对话")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar(.hidden, for: .tabBar)
            .refreshable { await store?.load() }
            .task { await prepareAndLoad() }
            .navigationDestination(item: $chatTarget) { target in
                ChatView(target: target)
            }
            .bbToast(Binding(
                get: { store?.toast },
                set: { store?.toast = $0 }
            ))
    }

    @ViewBuilder
    private var content: some View {
        switch store?.phase ?? .loading {
        case .loading:
            VStack(spacing: 0) {
                ForEach(0 ..< 3, id: \.self) { _ in
                    ConversationSkeletonRow()
                        .padding(.horizontal, 16)
                }
                Spacer()
            }
            .padding(.top, 8)
            .bbReadableWidth(760)
        case .failed:
            VStack {
                Spacer()
                Button {
                    Task { await store?.load() }
                } label: {
                    Label("没加载出来，点这里重试", systemImage: "arrow.clockwise")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .padding(.horizontal, 16)
                        .frame(minHeight: 44)
                }
                .buttonStyle(.plain)
                Spacer()
            }
            .frame(maxWidth: .infinity)
        case .loaded:
            if let store, !store.items.isEmpty {
                List {
                    ForEach(store.items) { item in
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
                        .listRowBackground(Color.clear)
                        .listRowSeparatorTint(Color.bbSeparator)
                        .swipeActions(edge: .trailing, allowsFullSwipe: true) {
                            Button {
                                Task { await store.unarchive(item) }
                            } label: {
                                Label("取消归档", systemImage: "tray.and.arrow.up")
                            }
                            .tint(Color.bbAccent)
                        }
                        .contextMenu {
                            Button {
                                Task { await store.unarchive(item) }
                            } label: {
                                Label("取消归档", systemImage: "tray.and.arrow.up")
                            }
                        }
                    }
                }
                .listStyle(.plain)
                .scrollContentBackground(.hidden)
                .bbReadableWidth(760)
            } else {
                BBEmptyState(
                    symbol: "archivebox",
                    title: "还没有归档的对话",
                    message: "在对话列表左滑或长按会话即可归档到这里"
                )
            }
        }
    }

    private func prepareAndLoad() async {
        if store == nil {
            store = ArchivedConversationsStore(
                client: appState.client,
                identity: appState.identity,
                container: appState.modelContainer,
                onSessionExpired: { appState.noteSessionExpired() },
                onRestored: onRestored
            )
        }
        await store?.load()
    }
}
