import SwiftUI
import UIKit
import SwiftData
import Networking
import Persistence
import DesignSystem

/// 聊天页导航栏主副标题与无障碍标签的纯解析逻辑（重命名标题与角色名配对，流式状态优先提示）。
struct ChatHeaderDisplay: Equatable, Sendable {
    let title: String
    let subtitle: String?
    let accessibilityLabel: String

    static func resolve(
        characterName: String,
        conversationTitle: String?,
        isStreaming: Bool,
        activeIdentityName: String?
    ) -> Self {
        let trimmedCharacter = characterName.trimmingCharacters(in: .whitespacesAndNewlines)
        let trimmedTitle = conversationTitle?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        let hasDistinctCustomTitle = !trimmedTitle.isEmpty && trimmedTitle != trimmedCharacter

        let primaryTitle: String
        if hasDistinctCustomTitle {
            primaryTitle = trimmedTitle
        } else if !trimmedCharacter.isEmpty {
            primaryTitle = trimmedCharacter
        } else {
            primaryTitle = "伙伴"
        }

        let subtitle: String?
        if isStreaming {
            subtitle = "正在输入…"
        } else if hasDistinctCustomTitle {
            if !trimmedCharacter.isEmpty, let activeIdentityName, !activeIdentityName.isEmpty {
                subtitle = "\(trimmedCharacter) · 以 \(activeIdentityName) 的身份"
            } else if !trimmedCharacter.isEmpty {
                subtitle = trimmedCharacter
            } else if let activeIdentityName, !activeIdentityName.isEmpty {
                subtitle = "以 \(activeIdentityName) 的身份"
            } else {
                subtitle = nil
            }
        } else if let activeIdentityName, !activeIdentityName.isEmpty {
            subtitle = "以 \(activeIdentityName) 的身份"
        } else {
            subtitle = nil
        }

        let accessibilityLabel: String
        if hasDistinctCustomTitle && !trimmedCharacter.isEmpty {
            accessibilityLabel = "\(primaryTitle)，\(trimmedCharacter)"
        } else {
            accessibilityLabel = primaryTitle
        }

        return Self(title: primaryTitle, subtitle: subtitle, accessibilityLabel: accessibilityLabel)
    }
}

/// 聊天滚动位置计算辅助（用于「回到最新」浮层胶囊显隐判定）。
enum ChatScrollMetrics {
    static let jumpButtonThreshold: CGFloat = 240

    static func distanceFromBottom(
        contentHeight: CGFloat,
        contentOffsetY: CGFloat,
        containerHeight: CGFloat,
        bottomInset: CGFloat
    ) -> CGFloat {
        max(0, (contentHeight + bottomInset) - (contentOffsetY + containerHeight))
    }

    static func shouldShowJumpButton(distance: CGFloat) -> Bool {
        distance > jumpButtonThreshold
    }
}

/// P4 聊天页(核心页)。
/// 对齐 iOS 27 HIG:原生 Liquid Glass 导航栏(无废弃 toolbarBackground)、
/// 顶栏唯一伙伴主页入口(.principal + zoom 共享转场)、
/// 通过 `.safeAreaInset(edge: .bottom)` 悬浮挂载 Liquid Glass 输入栏与贴纸推荐条,
/// 让消息流自然从输入栏后方滚过,并在 iPad / 宽窗口下约束 760pt 可读宽度。
struct ChatView: View {
    let target: ChatTarget
    var onMarkRead: (Int) -> Void = { _ in }
    var onStreamingChange: (Bool) -> Void = { _ in }
    var onTitleChanged: (String?) -> Void = { _ in }
    var onCharacterEdited: (CharacterSummary) -> Void = { _ in }
    var onCharacterDeleted: () -> Void = {}

    @Environment(AppState.self) private var appState
    @Environment(\.scenePhase) private var scenePhase
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    @State private var store: ChatStore?
    @State private var modelSelector: ModelSelectorStore?
    @State private var promptContext: ConversationPromptStore?
    @State private var suggestionStore: StickerSuggestionStore?
    @State private var chatDrafts: ChatDraftStore?
    @State private var draftCacheGeneration: Int?
    @State private var draftSaveTask: Task<Void, Never>?
    @State private var didRestoreDraft = false
    @State private var currentCharacterName: String
    @State private var currentCharacterAvatarUrl: String?
    @Namespace private var partnerZoom
    @State private var draft = ""
    @State private var sendHaptic = 0
    @State private var deleteHaptic = 0
    @State private var modelSwitchHaptic = 0
    @State private var scrollToBottomHaptic = 0
    @State private var scrollToBottomTrigger = 0
    @State private var isScrolledAwayFromBottom = false
    @State private var hasUnreadWhileScrolledUp = false
    @State private var previewImage: ChatStore.PendingImage?
    @State private var fullscreenImage: ChatMessage.ImageRef?
    @State private var showStickerPicker = false
    @State private var editTarget: ChatMessage?
    @State private var inPlaceEditTarget: ChatMessage?
    @State private var detailTarget: ChatMessage?
    @State private var deleteTarget: ChatMessage?
    @State private var deleteFromTarget: ChatMessage?
    @State private var showRenameSheet = false
    @State private var showImportSheet = false
    @State private var showSearchSheet = false
    @State private var showBookmarksSheet = false
    @State private var showExportSheet = false
    @State private var showTuningSheet = false
    @State private var highlightedMessageId: String?
    @State private var highlightClearTask: Task<Void, Never>?
    @State private var jumpRequest: JumpRequest?
    @State private var jumpNonce = 0
    @State private var jumpGeneration = 0
    @State private var recallCount: Int?

    private struct JumpRequest: Equatable {
        let messageId: String
        let nonce: Int
    }
    @State private var pendingOpenMemories = false
    @State private var memoryListCharacter: CharacterSummary?
    @State private var detailCharacter: CharacterSummary?
    @State private var isOpeningDetail = false
    @AppStorage("bb.showTokenUsage") private var showTokenUsage = false
    @State private var emptyAppeared = false

    private static let icebreakers = ["今天过得怎么样？", "给我讲讲你吧", "最近有什么开心的事？"]
    private static let bottomAnchorID = "chat-bottom-anchor"

    init(
        target: ChatTarget,
        onMarkRead: @escaping (Int) -> Void = { _ in },
        onStreamingChange: @escaping (Bool) -> Void = { _ in },
        onTitleChanged: @escaping (String?) -> Void = { _ in },
        onCharacterEdited: @escaping (CharacterSummary) -> Void = { _ in },
        onCharacterDeleted: @escaping () -> Void = {}
    ) {
        self.target = target
        self.onMarkRead = onMarkRead
        self.onStreamingChange = onStreamingChange
        self.onTitleChanged = onTitleChanged
        self.onCharacterEdited = onCharacterEdited
        self.onCharacterDeleted = onCharacterDeleted
        _currentCharacterName = State(initialValue: target.characterName)
        _currentCharacterAvatarUrl = State(initialValue: target.characterAvatarUrl)
    }

    var body: some View {
        sheetStack
    }

    private var chromeLayers: some View {
        Group {
            if let store {
                content(store)
            } else {
                skeletonBubbles
            }
        }
        .safeAreaInset(edge: .top, spacing: 0) {
            if let store {
                connectionBanner(store)
            }
        }
        .safeAreaInset(edge: .bottom, spacing: 0) {
            bottomComposerCluster
        }
        .bbPaperBackdrop()
        .navigationBarTitleDisplayMode(.inline)
        .toolbar(.hidden, for: .tabBar)
        .toolbar { toolbarContent }
        .task { await prepareAndLoad() }
        .onDisappear {
            flushDraft()
            highlightClearTask?.cancel()
            highlightClearTask = nil
        }
        .onChange(of: scenePhase) { _, phase in
            switch phase {
            case .active:
                guard let store else { return }
                Task { await store.handleBecameActive() }
            case .inactive, .background:
                flushDraft()
                store?.handleBecameInactive()
            @unknown default:
                break
            }
        }
        .onChange(of: appState.isNetworkReachable) { _, reachable in
            guard let store else { return }
            if reachable {
                Task { await store.handleNetworkRecovered() }
            } else {
                store.handleNetworkBecameUnavailable()
            }
        }
        .onChange(of: store?.readCount) { _, count in
            if let count { onMarkRead(count) }
        }
        .onChange(of: draft) { _, text in
            suggestionStore?.update(draft: text)
            scheduleDraftSave(text)
        }
        .onChange(of: appState.authState) { _, auth in
            if auth != .authenticated {
                detachDraftStore()
            }
        }
        .onChange(of: appState.cacheGeneration) { _, newGeneration in
            if let expected = draftCacheGeneration, expected != newGeneration {
                detachDraftStore()
            }
        }
        .onChange(of: latestAssistantKey) { old, new in
            guard old != nil, let new, old != new else { return }
            if isScrolledAwayFromBottom {
                hasUnreadWhileScrolledUp = true
            }
        }
        .animation(reduceMotion ? nil : .spring(duration: 0.25), value: suggestionStore?.suggestion)
        .animation(reduceMotion ? nil : .spring(duration: 0.25), value: isScrolledAwayFromBottom)
    }

    private var latestAssistantKey: String? {
        guard let last = store?.displayedMessages.last, !last.isMine else { return nil }
        return "\(last.id):\(last.text.count)"
    }

    /// 悬浮底栏簇:回到最新浮层胶囊 + 智能贴纸推荐条 + Liquid Glass 输入栏。
    private var bottomComposerCluster: some View {
        VStack(spacing: 6) {
            if isScrolledAwayFromBottom, store?.phase == .loaded, store?.activePath.isEmpty == false {
                Button {
                    scrollToBottomHaptic += 1
                    hasUnreadWhileScrolledUp = false
                    scrollToBottomTrigger += 1
                } label: {
                    HStack(spacing: 6) {
                        Image(systemName: "arrow.down")
                            .font(.caption.weight(.semibold))
                            .accessibilityHidden(true)
                        Text(hasUnreadWhileScrolledUp ? "有新回复" : "回到最新")
                            .font(.bbCaption.weight(.medium))
                    }
                    .foregroundStyle(hasUnreadWhileScrolledUp ? Color.bbAccent : Color.bbInk)
                    .padding(.horizontal, 14)
                    .frame(minHeight: 44)
                    .contentShape(Capsule())
                    .bbFloatingGlassCapsule(interactive: true)
                }
                .buttonStyle(.plain)
                .accessibilityLabel(hasUnreadWhileScrolledUp ? "有新回复，点按回到最新" : "回到最新消息")
                .transition(reduceMotion ? .opacity : .opacity.combined(with: .scale(scale: 0.92, anchor: .bottom)))
            }

            if let store, let suggestionStore, let suggestion = suggestionStore.suggestion {
                StickerSuggestionStrip(
                    sticker: suggestion,
                    onPick: {
                        store.send(stickerMediaId: suggestion.mediaId)
                        suggestionStore.notePicked()
                        scrollToBottomTrigger += 1
                        sendHaptic += 1
                    },
                    onDismiss: { suggestionStore.dismiss() }
                )
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.horizontal, 14)
                .transition(reduceMotion ? .opacity : .opacity.combined(with: .scale(scale: 0.95, anchor: .bottom)))
            }

            ChatInputBar(
                text: $draft,
                isStreaming: store?.isStreaming == true,
                isCancelling: store?.isCancelling == true
            ) { image in
                previewImage = image
            } onSend: {
                guard let store else { return }
                let textToSend = draft
                clearDraft()
                store.send(text: textToSend)
                scrollToBottomTrigger += 1
                sendHaptic += 1
            } onStop: {
                guard let store else { return }
                sendHaptic += 1
                Task { await store.stopStreaming() }
            } onSticker: {
                showStickerPicker = true
            }
        }
        .bbReadableWidth(760)
    }

    private var sheetStack: some View {
        chromeLayers
            .navigationDestination(item: $detailCharacter) { character in
                CharacterDetailView(
                    character: character,
                    client: appState.client,
                    onSessionExpired: { appState.noteSessionExpired() },
                    onEdited: { updated in
                        currentCharacterName = updated.name
                        currentCharacterAvatarUrl = updated.avatarUrl
                        updateCachedCharacter(updated)
                        onCharacterEdited(updated)
                    },
                    onDeleted: {
                        clearDraft()
                        detailCharacter = nil
                        onCharacterDeleted()
                    },
                    onOpenChat: {
                        detailCharacter = nil
                    },
                    zoomNamespace: partnerZoom,
                    zoomSourceID: "partnerAvatar"
                )
            }
            .navigationDestination(item: $memoryListCharacter) { character in
                MemoryListView(character: character)
            }
            .sheet(item: $previewImage) { image in
                ImagePreviewSheet(image: image, initialCaption: draft) { caption in
                    previewImage = nil
                    clearDraft()
                    store?.send(text: caption, image: image)
                    scrollToBottomTrigger += 1
                    sendHaptic += 1
                } onCancel: {
                    previewImage = nil
                }
            }
            .sheet(item: $editTarget) { message in
                EditMessageSheet(originalText: message.text) { newText in
                    editTarget = nil
                    Task { await store?.editAndRegenerate(message, newText: newText) }
                } onCancel: {
                    editTarget = nil
                }
            }
            .sheet(item: $inPlaceEditTarget) { message in
                EditMessageSheet(
                    originalText: message.text,
                    title: "仅修正文本",
                    submitTitle: "保存",
                    accessibilityTitle: "修正消息文本"
                ) { newText in
                    inPlaceEditTarget = nil
                    Task { await store?.editMessageInPlace(message, newText: newText) }
                } onCancel: {
                    inPlaceEditTarget = nil
                }
            }
            .sheet(isPresented: $showSearchSheet) {
                ChatSearchSheet(
                    characterName: currentCharacterName,
                    timeZone: appState.timezoneSelection.timeZone,
                    searchAction: { query in
                        guard let store else {
                            return .init(items: [], totalMatches: 0)
                        }
                        return try await store.searchMessages(q: query)
                    },
                    onSessionExpired: { appState.noteSessionExpired() },
                    onSelectHit: { messageId in
                        Task { await jumpToMessage(id: messageId) }
                    }
                )
            }
            .sheet(isPresented: $showBookmarksSheet) {
                ChatBookmarksSheet(
                    characterName: currentCharacterName,
                    timeZone: appState.timezoneSelection.timeZone,
                    loadBookmarks: {
                        guard let store else { return [] }
                        return try await store.loadBookmarks()
                    },
                    onRemoveBookmark: { messageId in
                        guard let store else { return false }
                        return await store.removeBookmark(messageId: messageId)
                    },
                    onSessionExpired: { appState.noteSessionExpired() },
                    onSelectMessage: { messageId in
                        Task { await jumpToMessage(id: messageId) }
                    }
                )
            }
            .sheet(isPresented: $showExportSheet) {
                ChatExportSheet(
                    exportAction: { format in
                        try await appState.client.exportConversation(
                            conversationId: target.conversationId,
                            format: format
                        )
                    },
                    onSessionExpired: { appState.noteSessionExpired() }
                )
            }
            .sheet(isPresented: $showTuningSheet) {
                ChatTuningSheet(
                    preset: modelSelector?.currentPreset,
                    existingConfig: modelSelector?.currentGenerationConfig
                ) { config in
                    guard let modelSelector else { return "模型配置尚未加载完成，请稍后重试" }
                    return await modelSelector.updateGenerationConfig(config)
                }
            }
            .sheet(item: $detailTarget) { message in
                MessageDetailSheet(
                    isMine: message.isMine,
                    promptInspect: store?.promptInspectByMessage[message.id] ?? message.promptInspect,
                    tokenUsage: resolvedTokenUsage(for: message, store: store),
                    promptContext: promptContext
                )
            }
            .sheet(
                isPresented: Binding(
                    get: { recallCount != nil },
                    set: { if !$0 { recallCount = nil } }
                ),
                onDismiss: openPendingMemories
            ) {
                MemoryRecallSheet(count: recallCount ?? 0) {
                    pendingOpenMemories = true
                }
            }
            .sheet(isPresented: $showStickerPicker) {
                StickerPickerView { mediaId in
                    store?.send(stickerMediaId: mediaId)
                    scrollToBottomTrigger += 1
                    sendHaptic += 1
                }
            }
            .sheet(isPresented: $showRenameSheet) {
                RenameConversationSheet(
                    initialTitle: activeConversationTitle,
                    characterName: currentCharacterName
                ) { newTitle in
                    await renameConversation(to: newTitle)
                }
            }
            .sheet(isPresented: $showImportSheet) {
                ChatImportSheet { format, data, filename in
                    await importChatHistory(format: format, data: data, filename: filename)
                }
            }
            .fullScreenCover(item: $fullscreenImage) { image in
                FullscreenImageView(image: image) { fullscreenImage = nil }
            }
            .alert(
                "删除这条消息？",
                isPresented: Binding(
                    get: { deleteTarget != nil },
                    set: { if !$0 { deleteTarget = nil } }
                ),
                presenting: deleteTarget
            ) { message in
                Button("删除", role: .destructive) {
                    deleteHaptic += 1
                    Task { await store?.delete(message) }
                }
                Button("取消", role: .cancel) {}
            } message: { _ in
                Text("删除后无法恢复。")
            }
            .alert(
                "删除此条及之后的消息？",
                isPresented: Binding(
                    get: { deleteFromTarget != nil },
                    set: { if !$0 { deleteFromTarget = nil } }
                ),
                presenting: deleteFromTarget
            ) { message in
                Button("全部删除", role: .destructive) {
                    deleteHaptic += 1
                    Task { await store?.deleteFrom(message) }
                }
                Button("取消", role: .cancel) {}
            } message: { _ in
                Text("会删除这条消息及之后延伸出的全部对话，删除后无法恢复。")
            }
            .bbToast(Binding(
                get: { store?.toast },
                set: { store?.toast = $0 }
            ))
            .sensoryFeedback(.impact(weight: .light), trigger: sendHaptic)
            .sensoryFeedback(.impact(weight: .light), trigger: scrollToBottomHaptic)
            .sensoryFeedback(.warning, trigger: deleteHaptic)
            .sensoryFeedback(.selection, trigger: modelSwitchHaptic)
            .sensoryFeedback(.success, trigger: store?.completedStreamCount ?? 0) { old, new in
                new > old
            }
    }

    // MARK: - 三态

    @ViewBuilder
    private func content(_ store: ChatStore) -> some View {
        switch store.phase {
        case .loading:
            skeletonBubbles
        case .failed:
            failedState(store)
        case .loaded:
            if store.activePath.isEmpty, store.queue.isEmpty, store.streamPhase == .idle {
                emptyState(store)
            } else {
                messageList(store)
            }
        }
    }

    private var skeletonBubbles: some View {
        VStack(spacing: 14) {
            skeletonBubble(width: 180, mine: false)
            skeletonBubble(width: 220, mine: true)
            skeletonBubble(width: 150, mine: false)
            Spacer()
        }
        .padding(.top, 24)
        .bbReadableWidth(760)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("正在加载消息")
    }

    private func skeletonBubble(width: CGFloat, mine: Bool) -> some View {
        HStack {
            if mine { Spacer() }
            RoundedRectangle(cornerRadius: 18, style: .continuous)
                .fill(Color.bbSeparator)
                .frame(width: width, height: 44)
            if !mine { Spacer() }
        }
        .padding(.horizontal, 12)
    }

    private func failedState(_ store: ChatStore) -> some View {
        VStack {
            Spacer()
            Button {
                Task { await store.load() }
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

    private func emptyState(_ store: ChatStore) -> some View {
        ScrollView {
            VStack(spacing: 14) {
                Text("✦")
                    .font(.title2)
                    .foregroundStyle(Color.bbAccent.opacity(0.18))
                    .accessibilityHidden(true)
                    .opacity(reduceMotion || emptyAppeared ? 1 : 0)
                    .animation(reduceMotion ? nil : .spring(duration: 0.45), value: emptyAppeared)
                CharacterAvatarView(
                    name: currentCharacterName,
                    avatarUrl: currentCharacterAvatarUrl,
                    size: 64
                )
                .accessibilityHidden(true)
                .opacity(reduceMotion || emptyAppeared ? 1 : 0)
                .offset(y: reduceMotion || emptyAppeared ? 0 : 10)
                .animation(reduceMotion ? nil : .spring(duration: 0.45).delay(0.06), value: emptyAppeared)
                Text("和 \(currentCharacterName) 说点什么吧")
                    .font(.bbListTitle)
                    .foregroundStyle(Color.bbInk)
                    .opacity(reduceMotion || emptyAppeared ? 1 : 0)
                    .offset(y: reduceMotion || emptyAppeared ? 0 : 10)
                    .animation(reduceMotion ? nil : .spring(duration: 0.45).delay(0.12), value: emptyAppeared)
                VStack(spacing: 10) {
                    ForEach(Array(Self.icebreakers.enumerated()), id: \.element) { index, prompt in
                        Button {
                            store.send(text: prompt)
                            scrollToBottomTrigger += 1
                            sendHaptic += 1
                        } label: {
                            Text(prompt)
                                .font(.bbMessage)
                                .foregroundStyle(Color.bbInk)
                                .padding(.horizontal, 16)
                                .padding(.vertical, 11)
                                .frame(minHeight: 44)
                                .background(
                                    Color.bbCard,
                                    in: RoundedRectangle(cornerRadius: 18, style: .continuous)
                                )
                                .overlay {
                                    RoundedRectangle(cornerRadius: 18, style: .continuous)
                                        .strokeBorder(Color.bbSeparator, lineWidth: 0.5)
                                }
                        }
                        .buttonStyle(.plain)
                        .opacity(reduceMotion || emptyAppeared ? 1 : 0)
                        .offset(y: reduceMotion || emptyAppeared ? 0 : 12)
                        .animation(
                            reduceMotion ? nil : .spring(duration: 0.45).delay(0.18 + Double(index) * 0.06),
                            value: emptyAppeared
                        )
                    }
                }
                .padding(.top, 8)
            }
            .padding(.vertical, 48)
            .bbReadableWidth(760)
            .containerRelativeFrame(.vertical, alignment: .center)
        }
        .scrollDismissesKeyboard(.interactively)
        .onAppear { emptyAppeared = true }
    }

    // MARK: - 消息流

    private func messageList(_ store: ChatStore) -> some View {
        ScrollViewReader { proxy in
            ScrollView {
                LazyVStack(spacing: 0) {
                    if store.isShowingStaleCache {
                        Text("内容可能不是最新")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 4)
                    }
                    if store.hasMoreAbove {
                        ProgressView()
                            .padding(.vertical, 8)
                            .onAppear { Task { await store.loadEarlierIfNeeded() } }
                    }
                    messageRows(store)
                    queuedRows(store)
                    streamingTail(store)
                    Color.clear
                        .frame(height: 1)
                        .id(Self.bottomAnchorID)
                        .accessibilityHidden(true)
                }
                .padding(.vertical, 12)
                .bbReadableWidth(760)
                .containerRelativeFrame(.vertical, alignment: .top)
            }
            .defaultScrollAnchor(.bottom)
            .scrollDismissesKeyboard(.interactively)
            .onScrollGeometryChange(for: Bool.self) { geo in
                let distance = ChatScrollMetrics.distanceFromBottom(
                    contentHeight: geo.contentSize.height,
                    contentOffsetY: geo.contentOffset.y,
                    containerHeight: geo.containerSize.height,
                    bottomInset: geo.contentInsets.bottom
                )
                return ChatScrollMetrics.shouldShowJumpButton(distance: distance)
            } action: { _, away in
                if isScrolledAwayFromBottom != away {
                    isScrolledAwayFromBottom = away
                    if !away {
                        hasUnreadWhileScrolledUp = false
                    }
                }
            }
            .onChange(of: scrollToBottomTrigger) { _, _ in
                hasUnreadWhileScrolledUp = false
                if reduceMotion {
                    proxy.scrollTo(Self.bottomAnchorID, anchor: .bottom)
                } else {
                    withAnimation(.spring(duration: 0.3)) {
                        proxy.scrollTo(Self.bottomAnchorID, anchor: .bottom)
                    }
                }
            }
            .onChange(of: jumpRequest) { _, request in
                guard let request else { return }
                if reduceMotion {
                    proxy.scrollTo(request.messageId, anchor: .center)
                } else {
                    withAnimation(.spring(duration: 0.32)) {
                        proxy.scrollTo(request.messageId, anchor: .center)
                    }
                }
            }
            .animation(reduceMotion ? nil : .spring(duration: 0.3), value: store.displayedMessages.count)
        }
    }

    @ViewBuilder
    private func messageRows(_ store: ChatStore) -> some View {
        let displayed = store.displayedMessages
        ForEach(Array(displayed.enumerated()), id: \.element.id) { index, message in
            let gapBefore = index > 0
                && message.createdAt.timeIntervalSince(displayed[index - 1].createdAt) > 5 * 60
            let sameSideAsPrev = index > 0 && displayed[index - 1].isMine == message.isMine
            let groupedWithPrev = sameSideAsPrev && !gapBefore
            let gapAfter = index < displayed.count - 1
                && displayed[index + 1].createdAt.timeIntervalSince(message.createdAt) > 5 * 60
            let isClusterTail = index == displayed.count - 1
                || displayed[index + 1].isMine != message.isMine
                || gapAfter
            if gapBefore {
                timeMark(message.createdAt)
            }
            let isLatest = index == displayed.count - 1
            if isLatest {
                row(for: message, store: store, showsAvatar: message.isMine || isClusterTail)
                    .id(message.id)
                    .padding(.top, index == 0 ? 0 : (groupedWithPrev ? 3 : 12))
                    .transition(reduceMotion ? .opacity :
                        .move(edge: .bottom)
                        .combined(with: .opacity)
                        .combined(with: .scale(
                            scale: 0.92,
                            anchor: message.isMine ? .bottomTrailing : .bottomLeading
                        )))
            } else {
                row(for: message, store: store, showsAvatar: message.isMine || isClusterTail)
                    .id(message.id)
                    .padding(.top, index == 0 ? 0 : (groupedWithPrev ? 3 : 12))
            }
        }
    }

    private func resolvedTokenUsage(
        for message: ChatMessage,
        store: ChatStore?
    ) -> (prompt: Int, completion: Int)? {
        store?.tokenUsageByMessage[message.id]
            ?? message.promptTokens.flatMap { prompt in
                message.completionTokens.map { (prompt: prompt, completion: $0) }
            }
    }

    private func row(for message: ChatMessage, store: ChatStore, showsAvatar: Bool) -> some View {
        let isStreamingThis = store.streamingAssistantId == message.id && store.isStreaming
        let modelError = store.streamingAssistantId == message.id ? store.lastModelError : nil
        let usage = resolvedTokenUsage(for: message, store: store)
        let usageText = usage.map { "本次消耗 \($0.prompt + $0.completion) Token" }
            ?? (message.usageStatus == "unknown" ? "用量未知" : nil)
        return MessageRowView(
            message: message,
            characterName: currentCharacterName,
            characterAvatarUrl: currentCharacterAvatarUrl,
            branch: store.branchInfo(of: message),
            isStreaming: isStreamingThis,
            recallCount: store.recallCountByMessage[message.id] ?? message.recallCount,
            tokenUsageText: showTokenUsage ? usageText : nil,
            modelError: modelError,
            showsAvatar: showsAvatar,
            isHighlighted: highlightedMessageId == message.id,
            onSwitchBranch: { delta in store.switchBranch(of: message, delta: delta) },
            onCopy: {
                UIPasteboard.general.string = message.text
                store.toast = BBToastMessage("已复制")
            },
            onRetry: { message.isMine ? store.retryFailed() : store.retryReply(to: message) },
            onRegenerate: { Task { await store.regenerate(assistantMessage: message) } },
            onEdit: { editTarget = message },
            onEditInPlace: { inPlaceEditTarget = message },
            onToggleBookmark: { Task { await store.toggleBookmark(message) } },
            onDelete: { deleteTarget = message },
            onDeleteFrom: { deleteFromTarget = message },
            onReopenBranch: { Task { await store.reopenBranch(from: message) } },
            onShowDetail: { detailTarget = message },
            onShowRecall: { showRecall(for: message, store: store) },
            onTapImage: { fullscreenImage = $0 }
        )
    }

    private func queuedRows(_ store: ChatStore) -> some View {
        ForEach(store.queue) { queued in
            QueuedMessageRow(queued: queued) {
                store.cancelQueued(queued)
            }
            .padding(.top, 12)
        }
    }

    @ViewBuilder
    private func streamingTail(_ store: ChatStore) -> some View {
        if store.streamPhase == .awaitingReply || store.streamPhase == .reconnecting {
            HStack {
                CharacterAvatarView(name: currentCharacterName, avatarUrl: currentCharacterAvatarUrl, size: 30)
                    .accessibilityHidden(true)
                BreathingDot().padding(.leading, 4)
                Spacer()
            }
            .padding(.horizontal, 12)
            .padding(.top, 12)
        }
    }

    private func timeMark(_ date: Date) -> some View {
        Text(ChatTimestampFormatter.string(
            for: date,
            format: ChatTimestampFormat.from(raw: appState.displaySettings.chatTimestampFormat),
            timeZone: appState.timezoneSelection.timeZone
        ))
            .font(.bbCaption)
            .monospacedDigit()
            .foregroundStyle(Color.bbSubtext)
            .padding(.horizontal, 10)
            .padding(.vertical, 4)
            .background(Color.bbCard, in: Capsule())
            .overlay {
                Capsule().strokeBorder(Color.bbSeparator, lineWidth: 0.5)
            }
            .frame(maxWidth: .infinity)
            .padding(.top, 12)
            .padding(.bottom, 2)
    }

    // MARK: - 断线横幅

    @ViewBuilder
    private func connectionBanner(_ store: ChatStore) -> some View {
        switch store.streamPhase {
        case .reconnecting:
            HStack(spacing: 6) {
                ProgressView().controlSize(.mini)
                Text("连接中…")
                    .font(.bbCaption)
            }
            .foregroundStyle(Color.bbSubtext)
            .padding(.horizontal, 14)
            .padding(.vertical, 7)
            .bbFloatingGlassCapsule()
            .padding(.top, 6)
        case .failed:
            Button {
                store.retryFailed()
            } label: {
                Label(store.recoveryFailureReason ?? "连接失败，点这里重试", systemImage: "arrow.clockwise")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbAccent)
                    .multilineTextAlignment(.center)
                    .lineLimit(2)
                    .padding(.horizontal, 14)
                    .padding(.vertical, 8)
                    .frame(minHeight: 44)
                    .bbFloatingGlassCapsule(interactive: true)
            }
            .buttonStyle(.plain)
            .padding(.top, 6)
        default:
            EmptyView()
        }
    }

    // MARK: - 顶部栏（唯一入口，避免与右侧 info 按钮重复）

    private var activeConversationTitle: String? {
        modelSelector != nil ? modelSelector?.conversationTitle : target.conversationTitle
    }

    private var headerDisplay: ChatHeaderDisplay {
        let activeIdentityName: String?
        if appState.identity.showsIdentityUI,
           let current = appState.identity.current,
           !current.isDefault {
            activeIdentityName = current.username
        } else {
            activeIdentityName = nil
        }
        return ChatHeaderDisplay.resolve(
            characterName: currentCharacterName,
            conversationTitle: activeConversationTitle,
            isStreaming: store?.isStreaming == true,
            activeIdentityName: activeIdentityName
        )
    }

    @ToolbarContentBuilder
    private var toolbarContent: some ToolbarContent {
        let header = headerDisplay
        ToolbarItem(placement: .principal) {
            Button {
                Task { await openCharacterDetail() }
            } label: {
                HStack(spacing: 8) {
                    CharacterAvatarView(name: currentCharacterName, avatarUrl: currentCharacterAvatarUrl, size: 30)
                        .matchedTransitionSource(id: "partnerAvatar", in: partnerZoom)
                        .accessibilityHidden(true)
                    VStack(alignment: .leading, spacing: 1) {
                        HStack(spacing: 4) {
                            Text(header.title)
                                .font(.body.weight(.semibold))
                                .foregroundStyle(Color.bbInk)
                                .lineLimit(1)
                            if isOpeningDetail {
                                ProgressView()
                                    .controlSize(.mini)
                            } else {
                                Image(systemName: "chevron.right")
                                    .font(.caption2.weight(.medium))
                                    .foregroundStyle(Color.bbSubtext)
                                    .accessibilityHidden(true)
                            }
                        }
                        if let subtitle = header.subtitle {
                            Text(subtitle)
                                .font(.caption)
                                .foregroundStyle(Color.bbSubtext)
                                .lineLimit(1)
                        }
                    }
                }
                .padding(.horizontal, 6)
                .frame(minHeight: 44)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .disabled(isOpeningDetail)
            .accessibilityElement(children: .combine)
            .accessibilityLabel(header.accessibilityLabel)
            .accessibilityHint("点按打开伙伴主页")
        }

        ToolbarItem(placement: .topBarTrailing) {
            Menu {
                if let modelSelector, modelSelector.presets.count > 1 {
                    Section("对话模型") {
                        ForEach(modelSelector.presets, id: \.id) { preset in
                            Button {
                                Task {
                                    if await modelSelector.select(preset) {
                                        modelSwitchHaptic += 1
                                    } else if let error = modelSelector.selectionError {
                                        store?.toast = BBToastMessage(error, isError: true)
                                    }
                                }
                            } label: {
                                if preset.id == modelSelector.currentPresetId {
                                    Label(preset.name, systemImage: "checkmark")
                                } else {
                                    Text(preset.name)
                                }
                            }
                            .disabled(modelSelector.isSwitching)
                        }
                    }
                }
                Section("查找与珍藏") {
                    Button {
                        showSearchSheet = true
                    } label: {
                        Label("搜索聊天记录", systemImage: "magnifyingglass")
                    }
                    Button {
                        showBookmarksSheet = true
                    } label: {
                        Label("珍藏的消息", systemImage: "bookmark")
                    }
                }
                Section("对话管理") {
                    Button {
                        showTuningSheet = true
                    } label: {
                        Label("对话参数微调", systemImage: "slider.horizontal.3")
                    }
                    Button {
                        showRenameSheet = true
                    } label: {
                        Label("重命名对话", systemImage: "pencil")
                    }
                    Button {
                        showExportSheet = true
                    } label: {
                        Label("导出对话", systemImage: "square.and.arrow.up")
                    }
                    Button {
                        showImportSheet = true
                    } label: {
                        Label("导入聊天记录", systemImage: "square.and.arrow.down")
                    }
                    .disabled(store?.isStreaming == true)
                }
            } label: {
                if modelSelector?.isSwitching == true {
                    ProgressView()
                        .controlSize(.small)
                } else {
                    Image(systemName: "ellipsis.circle")
                }
            }
            .accessibilityLabel("更多操作")
            .accessibilityValue(modelSelector?.currentPresetName ?? "")
        }
    }

    // MARK: - ✦ 召回

    private func showRecall(for message: ChatMessage, store: ChatStore) {
        recallCount = store.recallCountByMessage[message.id] ?? message.recallCount
    }

    private func openPendingMemories() {
        guard pendingOpenMemories else { return }
        pendingOpenMemories = false
        memoryListCharacter = fallbackCharacterSummary()
    }

    // MARK: - 杂项

    private func fallbackCharacterSummary() -> CharacterSummary {
        if let container = appState.modelContainer {
            let context = ModelContext(container)
            let id = target.characterId
            let descriptor = FetchDescriptor<CachedCharacter>(
                predicate: #Predicate { $0.id == id }
            )
            if let cached = try? context.fetch(descriptor).first {
                return CharacterSummary(cached)
            }
        }
        return CharacterSummary(
            id: target.characterId,
            name: currentCharacterName,
            avatarUrl: currentCharacterAvatarUrl,
            memoryEnabled: true,
            createdAt: .now
        )
    }

    private func updateCachedCharacter(_ updated: CharacterSummary) {
        guard let container = appState.modelContainer else { return }
        let context = ModelContext(container)
        let id = updated.id
        if let rows = try? context.fetch(FetchDescriptor<CachedCharacter>(
            predicate: #Predicate { $0.id == id }
        )), !rows.isEmpty {
            for row in rows {
                row.name = updated.name
                row.avatarUrl = updated.avatarUrl
                row.memoryEnabled = updated.memoryEnabled
                row.diaryEnabled = updated.diaryEnabled
            }
            try? context.save()
        }
    }

    private var canPersistDraft: Bool {
        guard let expectedGeneration = draftCacheGeneration else { return false }
        return appState.authState == .authenticated
            && appState.modelContainer != nil
            && appState.cacheGeneration == expectedGeneration
    }

    private func detachDraftStore() {
        draftSaveTask?.cancel()
        draftSaveTask = nil
        chatDrafts = nil
        draftCacheGeneration = nil
    }

    private func scheduleDraftSave(_ text: String) {
        draftSaveTask?.cancel()
        guard let chatDrafts, let expectedGeneration = draftCacheGeneration, canPersistDraft else { return }
        let conversationId = target.conversationId
        draftSaveTask = Task { @MainActor in
            do { try await Task.sleep(for: .milliseconds(300)) } catch { return }
            self.draftSaveTask = nil
            guard appState.authState == .authenticated,
                  appState.modelContainer != nil,
                  appState.cacheGeneration == expectedGeneration else { return }
            chatDrafts.save(text: text, conversationId: conversationId)
        }
    }

    private func flushDraft() {
        draftSaveTask?.cancel()
        draftSaveTask = nil
        guard canPersistDraft else { return }
        chatDrafts?.save(text: draft, conversationId: target.conversationId)
    }

    private func clearDraft() {
        draftSaveTask?.cancel()
        draftSaveTask = nil
        draft = ""
        guard canPersistDraft else { return }
        chatDrafts?.remove(conversationId: target.conversationId)
    }

    private func isOfflineOrTransportError(_ error: Error) -> Bool {
        if !appState.isNetworkReachable { return true }
        if case APIError.transport = error { return true }
        return error is URLError
    }

    private func openCharacterDetail() async {
        guard !isOpeningDetail else { return }
        if !appState.isNetworkReachable {
            detailCharacter = fallbackCharacterSummary()
            return
        }
        isOpeningDetail = true
        defer { isOpeningDetail = false }
        do {
            let character = try await appState.client.getCharacter(id: target.characterId)
            detailCharacter = CharacterSummary(character)
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            if isOfflineOrTransportError(error) {
                detailCharacter = fallbackCharacterSummary()
            } else {
                store?.toast = BBToastMessage("没打开，稍后再试", isError: true)
            }
        }
    }

    private func renameConversation(to newTitle: String) async -> String? {
        do {
            let updated = try await appState.client.updateConversationTitle(
                id: target.conversationId,
                title: newTitle.isEmpty ? nil : newTitle,
                clearTitle: newTitle.isEmpty
            )
            modelSelector?.noteConversationTitle(updated.title)
            updateCachedConversationTitle(updated.title)
            onTitleChanged(updated.title)
            store?.toast = BBToastMessage(newTitle.isEmpty ? "已恢复默认标题" : "对话已重命名")
            return nil
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
            return "登录已失效，请重新登录"
        } catch let apiError as APIError {
            return apiError.userFacingMessage
        } catch {
            return "没保存成功，稍后再试"
        }
    }

    private func updateCachedConversationTitle(_ title: String?) {
        guard let container = appState.modelContainer else { return }
        let context = ModelContext(container)
        let id = target.conversationId
        if let cached = try? context.fetch(FetchDescriptor<CachedConversation>(
            predicate: #Predicate { $0.id == id }
        )), !cached.isEmpty {
            for row in cached {
                row.title = title
            }
            try? context.save()
        }
    }

    private func jumpToMessage(id: String) async {
        guard let store else { return }
        jumpGeneration &+= 1
        let expectedGeneration = jumpGeneration
        let loaded = await store.ensureMessageLoaded(messageId: id)
        guard jumpGeneration == expectedGeneration else { return }
        guard loaded else {
            store.toast = BBToastMessage("未能在当前分支定位到这条消息", isError: true)
            return
        }
        highlightClearTask?.cancel()
        highlightedMessageId = id
        jumpNonce &+= 1
        // Allow LazyVStack to materialize newly expanded older pages before scrolling.
        await Task.yield()
        guard jumpGeneration == expectedGeneration else { return }
        jumpRequest = JumpRequest(messageId: id, nonce: jumpNonce)
        highlightClearTask = Task { @MainActor in
            do { try await Task.sleep(for: .milliseconds(1800)) } catch { return }
            if jumpGeneration == expectedGeneration, highlightedMessageId == id {
                highlightedMessageId = nil
            }
        }
    }

    private func importChatHistory(format: String, data: Data, filename: String) async -> String? {
        do {
            let result = try await appState.client.importChatHistory(
                conversationId: target.conversationId,
                format: format,
                data: data,
                filename: filename
            )
            await store?.reloadAfterImport()
            if result.skippedCount > 0 {
                store?.toast = BBToastMessage("已导入 \(result.importedCount) 条消息（跳过 \(result.skippedCount) 条）")
            } else {
                store?.toast = BBToastMessage("已导入 \(result.importedCount) 条消息")
            }
            return nil
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
            return "登录已失效，请重新登录"
        } catch let apiError as APIError {
            return apiError.userFacingMessage
        } catch {
            return "导入未成功，请检查文件格式后重试"
        }
    }

    private func prepareAndLoad() async {
        if store == nil {
            let transport = BlackBoxChatTransport(client: appState.client)
            let cache: (any ChatMessageCaching)?
            let pendingRuns: any PendingRunPersisting
            if let container = appState.modelContainer {
                cache = SwiftDataChatMessageCache(container: container)
                pendingRuns = SwiftDataPendingRunStore(container: container)
            } else {
                cache = nil
                pendingRuns = UnavailablePendingRunStore()
            }
            store = ChatStore(
                transport: transport,
                cache: cache,
                pendingRuns: pendingRuns,
                ownerUserId: { [weak appState] in appState?.identity.userId },
                conversationId: target.conversationId,
                serverMessageCount: target.messageCount,
                onSessionExpired: { appState.noteSessionExpired() },
                onStreamingChange: onStreamingChange
            )
        }
        if modelSelector == nil {
            modelSelector = ModelSelectorStore(
                client: appState.client,
                conversationId: target.conversationId,
                initialTitle: target.conversationTitle,
                onSessionExpired: { appState.noteSessionExpired() },
                onToast: { [store] message in store?.toast = message }
            )
        }
        if promptContext == nil {
            let selector = modelSelector
            promptContext = ConversationPromptStore(
                client: appState.client,
                characterId: target.characterId,
                modelPresetIdProvider: { [weak selector] in selector?.currentPresetId },
                onSessionExpired: { appState.noteSessionExpired() }
            )
        }
        if suggestionStore == nil {
            suggestionStore = StickerSuggestionStore(
                client: appState.client,
                onSessionExpired: { appState.noteSessionExpired() }
            )
        }
        if chatDrafts == nil || draftCacheGeneration != appState.cacheGeneration {
            chatDrafts = appState.chatDraftStore()
            draftCacheGeneration = chatDrafts != nil ? appState.cacheGeneration : nil
        }
        if !didRestoreDraft, let chatDrafts {
            didRestoreDraft = true
            let saved = chatDrafts.load(conversationId: target.conversationId)
            if draft.isEmpty && !saved.isEmpty {
                draft = saved
            }
        }
        guard let store else { return }
        if !appState.isNetworkReachable {
            store.handleNetworkBecameUnavailable()
        }
        let selectorTask = Task { await modelSelector?.loadIfNeeded() }
        await store.load()
        await selectorTask.value
        if let count = store.readCount { onMarkRead(count) }
    }
}

extension ChatStore.PendingImage: Identifiable {
    var id: String { "\(data.count)-\(filename)" }
}

extension ChatMessage.ImageRef: Identifiable {
    var id: String { url }
}

#Preview("浅色") {
    NavigationStack {
        ChatView(target: ChatTarget(
            conversationId: "b3f6c8d2-0000-4000-8000-000000000001",
            characterId: "b3f6c8d2-0000-4000-8000-000000000003",
            characterName: "小满",
            characterAvatarUrl: nil
        ))
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    NavigationStack {
        ChatView(target: ChatTarget(
            conversationId: "b3f6c8d2-0000-4000-8000-000000000001",
            characterId: "b3f6c8d2-0000-4000-8000-000000000003",
            characterName: "小满",
            characterAvatarUrl: nil
        ))
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.dark)
}
