import SwiftUI
import Networking
import DesignSystem

/// P7 记忆列表页（F5 信任闭环：记忆永远可见、可删、可搜）。
struct MemoryListView: View {
    let character: CharacterSummary
    /// 就地重新开启记忆后的回调（供上层伙伴主页同步状态）。
    var onMemoryEnabled: ((CharacterSummary) -> Void)?

    @Environment(AppState.self) private var appState
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    @State private var store: MemoryListStore?
    @State private var deleteTarget: MemoryItem?
    @State private var editTarget: MemoryItem?
    @State private var showManualMemorySheet = false
    @State private var isEnablingMemory = false
    @State private var searchText = ""
    @State private var deleteHaptic = 0

    init(
        character: CharacterSummary,
        onMemoryEnabled: ((CharacterSummary) -> Void)? = nil
    ) {
        self.character = character
        self.onMemoryEnabled = onMemoryEnabled
    }

    var body: some View {
        content
            .bbPaperBackdrop()
            .navigationTitle("TA 的记忆")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar(.hidden, for: .tabBar)
            .toolbar {
                if let store, !store.isMemoryDisabled {
                    ToolbarItem(placement: .primaryAction) {
                        Button {
                            showManualMemorySheet = true
                        } label: {
                            Label("告诉 TA 要记住的事", systemImage: "square.and.pencil")
                        }
                        .accessibilityLabel("告诉 TA 要记住的事")
                        .keyboardShortcut("n", modifiers: .command)
                    }
                }
            }
            .sheet(isPresented: $showManualMemorySheet) {
                ManualMemorySheet(onSubmitResult: { content in
                    guard let profileId = appState.identity.current?.id else {
                        return .failed("身份信息尚未准备好，请稍后再试")
                    }
                    guard let store else {
                        return .failed("记忆列表还在加载中，请稍后再试")
                    }
                    let accepted = await store.addManualMemory(content: content, userProfileId: profileId)
                    return accepted ? .accepted : .failed("没记下来，请检查网络后再试")
                })
            }
            .sheet(item: $editTarget) { item in
                EditMemorySheet(originalText: item.text) { updatedText in
                    guard let store else {
                        return .failed("记忆列表还在加载中，请稍后再试")
                    }
                    return await store.edit(item, newText: updatedText)
                }
            }
            .task { await prepareAndLoad() }
            .task(id: searchText) {
                guard let store, store.phase == .loaded, !store.isMemoryDisabled else { return }
                let trimmed = searchText.trimmingCharacters(in: .whitespacesAndNewlines)
                if !trimmed.isEmpty {
                    try? await Task.sleep(for: .milliseconds(280))
                    guard !Task.isCancelled else { return }
                }
                await store.search(trimmed)
            }
            .alert("删除这条记忆？", isPresented: Binding(
                get: { deleteTarget != nil },
                set: { if !$0 { deleteTarget = nil } }
            )) {
                Button("删除", role: .destructive) {
                    if let deleteTarget {
                        deleteHaptic += 1
                        Task { await store?.delete(deleteTarget) }
                    }
                    deleteTarget = nil
                }
                Button("取消", role: .cancel) { deleteTarget = nil }
            } message: {
                Text("删除后 TA 将不再记得这件事。")
            }
            .bbToast(Binding(
                get: { store?.toast },
                set: { store?.toast = $0 }
            ))
            .sensoryFeedback(.warning, trigger: deleteHaptic)
    }

    @ViewBuilder
    private var content: some View {
        switch store?.phase ?? .loading {
        case .loading:
            skeleton
        case .unavailable:
            VStack {
                Spacer()
                BBEmptyState(
                    title: "记忆暂时加载不出来",
                    message: "请稍后重试",
                    actionTitle: "重试"
                ) { Task { await store?.load() } }
                Spacer()
            }
        case .loaded:
            if let store, store.isMemoryDisabled {
                BBEmptyState(
                    symbol: "moon.zzz",
                    title: "TA 的记忆已关闭",
                    message: "开启后，TA 会在对话中记住你们的经历",
                    actionTitle: isEnablingMemory ? "正在开启…" : "重新开启记忆"
                ) {
                    Task { await enableMemory() }
                }
            } else if let store, !store.items.isEmpty || !store.activeQuery.isEmpty || store.isSearching || store.searchError != nil {
                memoryList(store)
            } else {
                BBEmptyState(
                    title: "TA 还没有记住什么",
                    message: "多聊聊，或主动告诉 TA 重要的小事",
                    actionTitle: "告诉 TA 一件事"
                ) { showManualMemorySheet = true }
            }
        }
    }

    private var skeleton: some View {
        VStack(spacing: 14) {
            ForEach(0 ..< 4, id: \.self) { _ in
                VStack(alignment: .leading, spacing: 8) {
                    RoundedRectangle(cornerRadius: 6, style: .continuous)
                        .fill(Color.bbSeparator)
                        .frame(height: 16)
                    RoundedRectangle(cornerRadius: 6, style: .continuous)
                        .fill(Color.bbSeparator)
                        .frame(width: 120, height: 12)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.horizontal, 16)
            }
            Spacer()
        }
        .padding(.top, 20)
        .bbReadableWidth(760)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("正在加载记忆")
    }

    private func memoryList(_ store: MemoryListStore) -> some View {
        let isSearchMode = !store.activeQuery.isEmpty
        return List {
            HStack(spacing: 6) {
                Text("✦")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbAccent)
                    .accessibilityHidden(true)
                Text(
                    isSearchMode
                        ? "找到 \(max(store.searchResultCount, store.items.count)) 条相关记忆"
                        : "共同记忆 \(max(store.totalCount, store.items.count)) 条"
                )
                .font(.bbCaption)
                .monospacedDigit()
                .foregroundStyle(Color.bbSubtext)
                if store.isSearching {
                    ProgressView()
                        .controlSize(.mini)
                        .accessibilityLabel("正在搜索记忆")
                }
            }
            .listRowSeparator(.hidden)
            .listRowBackground(Color.clear)

            if appState.identity.showsIdentityUI, !isSearchMode {
                Text("TA 记得与你所有身份的共同经历")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .listRowSeparator(.hidden)
                    .listRowBackground(Color.clear)
            }

            if let searchError = store.searchError {
                VStack(alignment: .leading, spacing: 8) {
                    BBInlineError(searchError)
                    Button("重试") {
                        Task { await store.search(searchText, force: true) }
                    }
                    .font(.bbCaption.weight(.medium))
                    .foregroundStyle(Color.bbAccent)
                    .frame(minHeight: 44)
                    .buttonStyle(.plain)
                }
                .listRowSeparator(.hidden)
                .listRowBackground(Color.clear)
            } else if store.items.isEmpty, isSearchMode, !store.isSearching {
                Text("没找到包含「\(store.activeQuery)」的记忆")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .multilineTextAlignment(.center)
                    .padding(.vertical, 24)
                    .frame(maxWidth: .infinity, alignment: .center)
                    .listRowSeparator(.hidden)
                    .listRowBackground(Color.clear)
            }

            ForEach(Array(store.items.enumerated()), id: \.element.id) { index, item in
                memoryRow(item)
                    .padding(.vertical, 6)
                    .listRowBackground(Color.clear)
                    .listRowSeparatorTint(Color.bbSeparator)
                    .onAppear {
                        if index >= store.items.count - 10 {
                            Task { await store.loadMoreIfAvailable() }
                        }
                    }
                    .swipeActions(edge: .trailing) {
                        if !item.isObservation {
                            Button(role: .destructive) { deleteTarget = item } label: {
                                Label("删除", systemImage: "trash")
                            }
                            .tint(Color.bbDanger)
                            Button { editTarget = item } label: {
                                Label("修改", systemImage: "pencil")
                            }
                            .tint(Color.bbAccent)
                        }
                    }
                    .contextMenu {
                        if !item.isObservation {
                            Button { editTarget = item } label: {
                                Label("修改记忆", systemImage: "pencil")
                            }
                            Button(role: .destructive) { deleteTarget = item } label: {
                                Label("删除", systemImage: "trash")
                            }
                        }
                    }
            }

            if store.isLoadingMore {
                HStack {
                    Spacer()
                    ProgressView()
                        .accessibilityLabel("正在加载更多记忆")
                    Spacer()
                }
                .padding(.vertical, 12)
                .listRowSeparator(.hidden)
                .listRowBackground(Color.clear)
            }
        }
        .listStyle(.plain)
        .scrollContentBackground(.hidden)
        .bbReadableWidth(760)
        .searchable(text: $searchText, prompt: "搜索全部记忆")
        .refreshable {
            if store.activeQuery.isEmpty {
                await store.load()
            } else {
                await store.search(store.activeQuery, force: true)
            }
        }
    }

    @ViewBuilder
    private func memoryRow(_ item: MemoryItem) -> some View {
        let body = VStack(alignment: .leading, spacing: 6) {
            Text(item.text)
                .bbMessageTextStyle()
                .foregroundStyle(Color.bbInk)
                .multilineTextAlignment(.leading)
                .frame(maxWidth: .infinity, alignment: .leading)
            metadataRow(for: item)
        }
        if item.isObservation {
            body
        } else {
            Button {
                editTarget = item
            } label: {
                body
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityHint("点按修改这条记忆")
        }
    }

    @ViewBuilder
    private func metadataRow(for item: MemoryItem) -> some View {
        let sourceName: String? = appState.identity.showsIdentityUI
            ? item.profileId.flatMap { pid in appState.identity.identities.first(where: { $0.id == pid })?.username }
            : nil
        let layout = dynamicTypeSize.isAccessibilitySize
            ? AnyLayout(VStackLayout(alignment: .leading, spacing: 4))
            : AnyLayout(HStackLayout(spacing: 8))
        layout {
            if item.isObservation {
                Text("自动归纳")
                    .font(.caption2)
                    .foregroundStyle(Color.bbSubtext)
                    .padding(.horizontal, 6)
                    .padding(.vertical, 2)
                    .background(Color.bbCard, in: Capsule())
                    .overlay {
                        Capsule().strokeBorder(Color.bbSeparator, lineWidth: 0.5)
                    }
            }
            if item.source == .manual {
                Text("你直接告诉 TA 的")
                    .font(.caption2)
                    .foregroundStyle(Color.bbSubtext)
            }
            if let sourceName {
                Text("来自 \(sourceName)")
                    .font(.caption2)
                    .foregroundStyle(Color.bbSubtext)
            }
            if let formedAt = item.formedAt {
                Text(formedAt, format: .dateTime.year().month().day())
                    .font(.bbCaption)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbSubtext)
            }
        }
    }

    private func prepareAndLoad() async {
        if store == nil {
            store = MemoryListStore(
                client: appState.client,
                characterId: character.id,
                onSessionExpired: { appState.noteSessionExpired() }
            )
        }
        await store?.load()
    }

    private func enableMemory() async {
        guard !isEnablingMemory else { return }
        isEnablingMemory = true
        defer { isEnablingMemory = false }
        do {
            let updated = try await appState.client.updateCharacter(id: character.id, memoryEnabled: true)
            let summary = CharacterSummary(updated)
            onMemoryEnabled?(summary)
            await store?.load()
            store?.toast = BBToastMessage("已重新开启记忆")
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            store?.toast = BBToastMessage("没开启成功，请稍后再试", isError: true)
        }
    }
}

#Preview("浅色") {
    NavigationStack {
        MemoryListView(character: CharacterSummary(
            id: "b3f6c8d2-0000-4000-8000-000000000003",
            name: "小满",
            avatarUrl: nil,
            memoryEnabled: true,
            createdAt: .now
        ))
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    NavigationStack {
        MemoryListView(character: CharacterSummary(
            id: "b3f6c8d2-0000-4000-8000-000000000003",
            name: "小满",
            avatarUrl: nil,
            memoryEnabled: true,
            createdAt: .now
        ))
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.dark)
}
