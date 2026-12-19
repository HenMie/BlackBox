import SwiftUI
import Networking
import DesignSystem

/// P7 记忆列表页（F5 信任闭环 + Transparent Memory 2.0）：
/// 关系画像入口、问问 TA（语义回忆）、来源/类型轻筛选、准确计数、异步整理状态与已遗忘记忆恢复箱。
struct MemoryListView: View {
    let character: CharacterSummary
    /// 就地重新开启记忆后的回调（供上层伙伴主页同步状态）。
    var onMemoryEnabled: ((CharacterSummary) -> Void)?

    @Environment(AppState.self) private var appState
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    @State private var store: MemoryListStore?
    @State private var askStore: MemoryAskStore?
    @State private var deleteTarget: MemoryItem?
    @State private var editTarget: MemoryItem?
    @State private var showManualMemorySheet = false
    @State private var showAskSheet = false
    @State private var showForgottenSheet = false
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
                    ToolbarItem(placement: .topBarTrailing) {
                        Button {
                            if askStore == nil {
                                askStore = MemoryAskStore(
                                    client: appState.client,
                                    characterId: character.id,
                                    onSessionExpired: { appState.noteSessionExpired() }
                                )
                            }
                            showAskSheet = true
                        } label: {
                            Label("问问 TA", systemImage: "text.magnifyingglass")
                        }
                        .accessibilityLabel("问问 TA 记得什么")
                    }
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
            .sheet(isPresented: $showAskSheet) {
                if let askStore {
                    MemoryAskSheet(characterName: character.name, store: askStore)
                }
            }
            .sheet(isPresented: $showForgottenSheet) {
                if let store {
                    ForgottenMemoriesSheet(store: store)
                }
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
            .onDisappear {
                store?.cancelPendingTasks()
            }
            .task(id: searchText) {
                guard let store, store.phase == .loaded, !store.isMemoryDisabled else { return }
                let trimmed = searchText.trimmingCharacters(in: .whitespacesAndNewlines)
                if !trimmed.isEmpty {
                    try? await Task.sleep(for: .milliseconds(280))
                    guard !Task.isCancelled else { return }
                }
                await store.search(trimmed)
            }
            .alert("遗忘这条记忆？", isPresented: Binding(
                get: { deleteTarget != nil },
                set: { if !$0 { deleteTarget = nil } }
            )) {
                Button("遗忘", role: .destructive) {
                    if let deleteTarget {
                        deleteHaptic += 1
                        Task { await store?.delete(deleteTarget) }
                    }
                    deleteTarget = nil
                }
                Button("取消", role: .cancel) { deleteTarget = nil }
            } message: {
                Text("移入「已遗忘的记忆」后 TA 将不再回忆这件事，你随时可以恢复。")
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
            } else if let store {
                if !store.items.isEmpty
                    || !store.activeQuery.isEmpty
                    || store.activeFacet != .all
                    || store.isSearching
                    || store.searchError != nil
                    || store.pendingOperation != nil
                    || store.lastDeletedItem != nil
                {
                    memoryList(store)
                } else {
                    ScrollView {
                        VStack(spacing: 20) {
                            mentalModelsEntryCard
                            BBEmptyState(
                                title: "TA 还没有记住什么",
                                message: "多聊聊，或主动告诉 TA 重要的小事",
                                actionTitle: "告诉 TA 一件事"
                            ) { showManualMemorySheet = true }
                            forgottenEntryButton
                        }
                        .padding(16)
                        .bbReadableWidth(760)
                    }
                    .refreshable {
                        await store.load()
                    }
                }
            }
        }
    }

    private var mentalModelsEntryCard: some View {
        NavigationLink {
            MentalModelsView(character: character)
        } label: {
            HStack(spacing: 12) {
                Image(systemName: "person.text.rectangle")
                    .font(.title3.weight(.light))
                    .foregroundStyle(Color.bbAccent)
                    .frame(width: 32, height: 32)
                    .accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 2) {
                    Text("TA 眼中的我")
                        .font(.bbListTitle)
                        .foregroundStyle(Color.bbInk)
                    Text("关系画像 · 持续更新对你的理解")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                }
                Spacer(minLength: 8)
                Image(systemName: "chevron.right")
                    .font(.footnote.weight(.medium))
                    .foregroundStyle(Color.bbSubtext)
                    .accessibilityHidden(true)
            }
            .padding(14)
            .frame(minHeight: 44)
            .containerShape(.rect(cornerRadius: 16, style: .continuous))
            .bbCardSurface(cornerRadius: 16)
        }
        .buttonStyle(.plain)
    }

    private var forgottenEntryButton: some View {
        Button {
            showForgottenSheet = true
        } label: {
            HStack(spacing: 8) {
                Image(systemName: "clock.arrow.circlepath")
                    .font(.footnote)
                Text("查看已遗忘的记忆")
                    .font(.bbCaption)
                Spacer()
                Image(systemName: "chevron.right")
                    .font(.caption2)
                    .accessibilityHidden(true)
            }
            .foregroundStyle(Color.bbSubtext)
            .padding(.horizontal, 12)
            .frame(minHeight: 44)
        }
        .buttonStyle(.plain)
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
            mentalModelsEntryCard
                .listRowSeparator(.hidden)
                .listRowBackground(Color.clear)
                .listRowInsets(EdgeInsets(top: 8, leading: 16, bottom: 6, trailing: 16))

            if let pending = store.pendingOperation {
                pendingOperationBanner(pending, store: store)
                    .listRowSeparator(.hidden)
                    .listRowBackground(Color.clear)
                    .listRowInsets(EdgeInsets(top: 4, leading: 16, bottom: 4, trailing: 16))
            }

            if let lastDeleted = store.lastDeletedItem {
                undoDeleteBanner(lastDeleted, store: store)
                    .listRowSeparator(.hidden)
                    .listRowBackground(Color.clear)
                    .listRowInsets(EdgeInsets(top: 4, leading: 16, bottom: 4, trailing: 16))
            }

            facetFilterRibbon(store)
                .listRowSeparator(.hidden)
                .listRowBackground(Color.clear)
                .listRowInsets(EdgeInsets(top: 4, leading: 0, bottom: 4, trailing: 0))

            HStack(spacing: 6) {
                Text("✦")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbAccent)
                    .accessibilityHidden(true)
                Text(countLabel(store: store, isSearchMode: isSearchMode))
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

            if appState.identity.showsIdentityUI, !isSearchMode, store.activeFacet == .all {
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
                        Task { await store.retryLastFailedCriteria() }
                    }
                    .font(.bbCaption.weight(.medium))
                    .foregroundStyle(Color.bbAccent)
                    .frame(minHeight: 44)
                    .buttonStyle(.plain)
                }
                .listRowSeparator(.hidden)
                .listRowBackground(Color.clear)
            } else if store.items.isEmpty, !store.isSearching {
                Text(
                    isSearchMode
                        ? "没找到包含「\(store.activeQuery)」的记忆"
                        : "当前筛选下还没有记忆"
                )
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
                                Label("遗忘", systemImage: "trash")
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
                                Label("遗忘", systemImage: "trash")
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

            forgottenEntryButton
                .listRowSeparator(.hidden)
                .listRowBackground(Color.clear)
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

    private func facetFilterRibbon(_ store: MemoryListStore) -> some View {
        let currentProfileId = appState.identity.current?.id
        let facets = MemoryFacet.visibleFacets(
            showsIdentityUI: appState.identity.showsIdentityUI,
            currentProfileId: currentProfileId
        )
        return ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                ForEach(facets) { facet in
                    let isSelected = store.activeFacet == facet
                    Button {
                        let profileId = facet == .currentIdentity ? currentProfileId : nil
                        Task { await store.selectFacet(facet, currentProfileId: profileId) }
                    } label: {
                        HStack(spacing: 4) {
                            if store.pendingFacet == facet {
                                ProgressView()
                                    .controlSize(.mini)
                            }
                            Text(facet.label)
                        }
                        .font(.bbCaption.weight(isSelected ? .semibold : .regular))
                        .foregroundStyle(isSelected ? Color.bbAccent : Color.bbSubtext)
                        .padding(.horizontal, 12)
                        .padding(.vertical, 7)
                        .frame(minHeight: 44)
                        .background(
                            isSelected ? Color.bbAccent.opacity(0.12) : Color.bbCard,
                            in: Capsule()
                        )
                        .overlay {
                            Capsule()
                                .strokeBorder(isSelected ? Color.bbAccent.opacity(0.45) : Color.bbSeparator, lineWidth: isSelected ? 1 : 0.5)
                        }
                    }
                    .buttonStyle(.plain)
                    .accessibilityAddTraits(isSelected ? [.isSelected] : [])
                }
            }
            .padding(.horizontal, 16)
        }
    }

    @ViewBuilder
    private func pendingOperationBanner(_ op: PendingMemoryOperation, store: MemoryListStore) -> some View {
        switch op.status {
        case .processing:
            HStack(spacing: 10) {
                ProgressView()
                    .controlSize(.small)
                Text("TA 正在整理刚刚记住的事…")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbInk)
                Spacer()
                Button("取消") {
                    store.dismissPendingOperation()
                }
                .font(.bbCaption)
                .foregroundStyle(Color.bbSubtext)
                .frame(minHeight: 44)
                .buttonStyle(.plain)
            }
            .padding(.leading, 12)
            .padding(.trailing, 8)
            .bbCardSurface(cornerRadius: 12)
        case .timedOut:
            HStack(spacing: 10) {
                Image(systemName: "clock")
                    .foregroundStyle(Color.bbSubtext)
                Text("已提交，TA 正在整理这段记忆")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbInk)
                Spacer()
                Button("知道了") {
                    store.dismissPendingOperation()
                }
                .font(.bbCaption.weight(.medium))
                .foregroundStyle(Color.bbAccent)
                .frame(minHeight: 44)
                .buttonStyle(.plain)
            }
            .padding(.horizontal, 12)
            .bbCardSurface(cornerRadius: 12)
        case let .failed(message):
            VStack(alignment: .leading, spacing: 6) {
                BBInlineError(message)
                HStack(spacing: 16) {
                    Button("重试") {
                        Task { await store.retryPendingOperation() }
                    }
                    .font(.bbCaption.weight(.medium))
                    .foregroundStyle(Color.bbAccent)
                    .frame(minHeight: 44)
                    .buttonStyle(.plain)
                    Button("关闭") {
                        store.dismissPendingOperation()
                    }
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(minHeight: 44)
                    .buttonStyle(.plain)
                }
            }
        }
    }

    private func undoDeleteBanner(_ item: MemoryItem, store: MemoryListStore) -> some View {
        HStack(spacing: 10) {
            Image(systemName: "arrow.uturn.backward.circle")
                .foregroundStyle(Color.bbSubtext)
            Text("已移入已遗忘的记忆")
                .font(.bbCaption)
                .foregroundStyle(Color.bbInk)
            Spacer()
            Button("撤销") {
                Task { _ = await store.restore(item) }
            }
            .font(.bbCaption.weight(.semibold))
            .foregroundStyle(Color.bbAccent)
            .frame(minHeight: 44)
            .buttonStyle(.plain)
            Button {
                store.dismissUndoBanner()
            } label: {
                Image(systemName: "xmark")
                    .font(.caption)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(minWidth: 44, minHeight: 44)
            }
            .buttonStyle(.plain)
            .accessibilityLabel("关闭撤销提示")
        }
        .padding(.leading, 12)
        .padding(.trailing, 4)
        .bbCardSurface(cornerRadius: 12)
    }

    private func countLabel(store: MemoryListStore, isSearchMode: Bool) -> String {
        if isSearchMode {
            return "找到 \(store.visibleCount) 条相关记忆"
        }
        if store.activeFacet == .all {
            return "共同记忆 \(store.visibleCount) 条"
        }
        return "\(store.activeFacet.label) \(store.visibleCount) 条"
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
            if let sourceLabel = item.source?.label {
                Text(sourceLabel)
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

/// 已遗忘的记忆恢复箱弹层（`status: "invalidated"` → 一键恢复）。
struct ForgottenMemoriesSheet: View {
    let store: MemoryListStore
    @Environment(\.dismiss) private var dismiss
    @State private var restoringIDs: Set<String> = []

    var body: some View {
        NavigationStack {
            Group {
                if store.isLoadingForgotten && store.forgottenItems.isEmpty {
                    ProgressView("正在加载…")
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                } else if let error = store.forgottenError, store.forgottenItems.isEmpty {
                    VStack(spacing: 12) {
                        BBInlineError(error)
                        Button("重试") {
                            Task { await store.loadForgottenMemories() }
                        }
                        .font(.bbCaption.weight(.medium))
                        .foregroundStyle(Color.bbAccent)
                        .frame(minHeight: 44)
                        .buttonStyle(.plain)
                    }
                    .padding(16)
                } else if store.forgottenItems.isEmpty {
                    BBEmptyState(
                        symbol: "clock.arrow.circlepath",
                        title: "没有已遗忘的记忆",
                        message: "你主动遗忘的记忆会暂存在这里，随时可以恢复"
                    )
                } else {
                    List {
                        ForEach(store.forgottenItems) { item in
                            VStack(alignment: .leading, spacing: 8) {
                                Text(item.text)
                                    .bbMessageTextStyle()
                                    .foregroundStyle(Color.bbInk)
                                    .frame(maxWidth: .infinity, alignment: .leading)
                                HStack {
                                    if let formedAt = item.formedAt {
                                        Text(formedAt, format: .dateTime.year().month().day())
                                            .font(.bbCaption)
                                            .monospacedDigit()
                                            .foregroundStyle(Color.bbSubtext)
                                    }
                                    Spacer()
                                    Button {
                                        guard !restoringIDs.contains(item.id) else { return }
                                        restoringIDs.insert(item.id)
                                        Task {
                                            _ = await store.restore(item)
                                            restoringIDs.remove(item.id)
                                        }
                                    } label: {
                                        if restoringIDs.contains(item.id) {
                                            ProgressView()
                                                .controlSize(.mini)
                                        } else {
                                            Text("恢复记忆")
                                                .font(.bbCaption.weight(.semibold))
                                                .foregroundStyle(Color.bbAccent)
                                        }
                                    }
                                    .frame(minHeight: 44)
                                    .buttonStyle(.plain)
                                }
                            }
                            .padding(.vertical, 6)
                            .listRowBackground(Color.clear)
                            .listRowSeparatorTint(Color.bbSeparator)
                        }
                    }
                    .listStyle(.plain)
                    .scrollContentBackground(.hidden)
                    .refreshable {
                        await store.loadForgottenMemories()
                    }
                }
            }
            .navigationTitle("已遗忘的记忆")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) {
                        dismiss()
                    }
                    .accessibilityLabel("关闭")
                }
            }
            .task {
                await store.loadForgottenMemories()
            }
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .presentationDetents([.medium, .large])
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
