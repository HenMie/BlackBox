import SwiftUI
import Networking
import DesignSystem

/// P4 聊天页(核心页)。顶部栏(头像+名字+状态行〔流式中"正在输入…";非默认身份
/// 时轮换显示防呆小字"以 X 的身份",§3.3〕+ⓘ 伙伴主页)、
/// 消息流(BBBubble + 时间标 + 分支 ‹ i/n › + 流式逐段淡入)、
/// 玻璃输入栏 + A5 模型选择药丸(输入栏上方,按会话切换)、
/// 破冰空态、骨架/错误三态、断线横幅(F8)、✦ 一次性教学(F4)。
struct ChatView: View {
    let target: ChatTarget
    /// 进入会话 / 新消息落账后标已读(参数为当前消息总数)。
    var onMarkRead: (Int) -> Void = { _ in }
    /// 流式状态同步给会话列表(呼吸圆点)。
    var onStreamingChange: (Bool) -> Void = { _ in }
    /// 从 ⓘ 伙伴主页里删除了该伙伴:上层负责把聊天页也弹出(会话已连带删除)。
    var onCharacterDeleted: () -> Void = {}

    @Environment(AppState.self) private var appState
    @Environment(\.scenePhase) private var scenePhase
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    @State private var store: ChatStore?
    /// A5 模型选择器(按会话切换;药丸 + 底部弹层)。
    @State private var modelSelector: ModelSelectorStore?
    /// A4 查看层:"查看设定与消耗"弹层的 prompt 区(按会话懒加载)。
    @State private var promptContext: ConversationPromptStore?
    @State private var showModelPicker = false
    @State private var draft = ""
    @State private var previewImage: ChatStore.PendingImage?
    @State private var fullscreenImage: ChatMessage.ImageRef?
    @State private var showStickerPicker = false
    @State private var editTarget: ChatMessage?
    @State private var detailTarget: ChatMessage?
    @State private var recallCount: Int?
    /// ⓘ 伙伴主页(P6):点按时先取真实角色资料再推入,保证主页数据真实。
    @State private var detailCharacter: CharacterSummary?
    @State private var isOpeningDetail = false
    /// ✦ 一次性教学(F4,UserDefaults 记录,点掉不再出现)。
    @AppStorage("bb.memoryRecallTeachingDone") private var teachingDone = false
    @State private var showTeaching = false
    /// 显示消耗开关(P8 设置页绑同一个 key,默认关)。
    @AppStorage("bb.showTokenUsage") private var showTokenUsage = false

    /// 写死的破冰提示词(P4 空态,客户端写死 3 条)。
    private static let icebreakers = ["今天过得怎么样?", "给我讲讲你吧", "最近有什么开心的事?"]

    var body: some View {
        sheetStack
    }

    /// 主内容与导航修饰(body 单表达式过大导致类型检查超时,拆两段)。
    private var chromeLayers: some View {
        VStack(spacing: 0) {
            if let store {
                connectionBanner(store)
                content(store)
                // A5 模型选择器入口:输入栏上方左对齐的小药丸。
                if let modelSelector {
                    ModelSelectorPill(
                        title: modelSelector.pillTitle,
                        isDisabled: modelSelector.isSelectionDisabled
                    ) {
                        showModelPicker = true
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.horizontal, 14)
                    .padding(.bottom, 4)
                }
                ChatInputBar(text: $draft) { image in
                    previewImage = image
                } onSend: {
                    store.send(text: draft)
                    draft = ""
                } onSticker: {
                    showStickerPicker = true
                }
            } else {
                Spacer()
            }
        }
        .background(Color.bbBackground)
        .navigationBarTitleDisplayMode(.inline)
        // 二级页:push 进来时隐藏底部 Tab 栏(返回时 SwiftUI 自动恢复)。
        .toolbar(.hidden, for: .tabBar)
        .toolbar { toolbarContent }
        .toolbarBackground(.regularMaterial, for: .navigationBar)
        .task { await prepareAndLoad() }
        .onChange(of: scenePhase) { _, phase in
            guard let store else { return }
            switch phase {
            case .active:
                Task { await store.handleBecameActive() }
            case .inactive, .background:
                store.handleBecameInactive()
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
        .onChange(of: store?.recallCountByMessage.count) { _, count in
            // 首次出现 ✦:一次性教学气泡。
            if let count, count > 0, !teachingDone { showTeaching = true }
        }
    }

    /// 弹层组(sheets / 全屏查看 / toast / 教学气泡),接在 chromeLayers 之后。
    private var sheetStack: some View {
        chromeLayers
            .navigationDestination(item: $detailCharacter) { character in
                CharacterDetailView(
                    character: character,
                    client: appState.client,
                    onSessionExpired: { appState.noteSessionExpired() },
                    onDeleted: {
                        detailCharacter = nil
                        onCharacterDeleted()
                    }
                )
            }
        .sheet(item: $previewImage) { image in
            ImagePreviewSheet(image: image) { caption in
                previewImage = nil
                store?.send(text: caption, image: image)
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
        .sheet(item: $detailTarget) { message in
            MessageDetailSheet(
                isMine: message.isMine,
                promptInspect: store?.promptInspectByMessage[message.id] ?? message.promptInspect,
                tokenUsage: store?.tokenUsageByMessage[message.id],
                promptContext: promptContext
            )
        }
        .sheet(isPresented: Binding(
            get: { recallCount != nil },
            set: { if !$0 { recallCount = nil } }
        )) {
            MemoryRecallSheet(count: recallCount ?? 0)
        }
        .sheet(isPresented: $showModelPicker) {
            if let modelSelector {
                ModelSelectorSheet(store: modelSelector)
            }
        }
        .sheet(isPresented: $showStickerPicker) {
            StickerPickerView { mediaId in
                store?.send(stickerMediaId: mediaId)
            }
        }
        .fullScreenCover(item: $fullscreenImage) { image in
            FullscreenImageView(image: image) { fullscreenImage = nil }
        }
        .bbToast(Binding(
            get: { store?.toast },
            set: { store?.toast = $0 }
        ))
        .overlay { teachingOverlay }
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

    /// 加载态:骨架气泡 3 条(P4)。
    private var skeletonBubbles: some View {
        VStack(spacing: 14) {
            skeletonBubble(width: 180, mine: false)
            skeletonBubble(width: 220, mine: true)
            skeletonBubble(width: 150, mine: false)
            Spacer()
        }
        .padding(.top, 24)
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
        .accessibilityHidden(true)
    }

    /// 错误态:历史加载失败,不弹窗(P4)。
    private func failedState(_ store: ChatStore) -> some View {
        VStack {
            Spacer()
            Button {
                Task { await store.load() }
            } label: {
                Label("没加载出来,点这里重试", systemImage: "arrow.clockwise")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }
            Spacer()
        }
        .frame(maxWidth: .infinity)
    }

    /// 空态:3 条写死破冰提示词气泡,点了就发(F4)。
    private func emptyState(_ store: ChatStore) -> some View {
        VStack(spacing: 14) {
            Spacer()
            Text("✦")
                .font(.system(size: 26))
                .foregroundStyle(Color.bbAccent.opacity(0.18))
            Text("和 \(target.characterName) 说点什么吧")
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
            VStack(spacing: 10) {
                ForEach(Self.icebreakers, id: \.self) { prompt in
                    Button {
                        store.send(text: prompt)
                    } label: {
                        Text(prompt)
                            .font(.bbMessage)
                            .foregroundStyle(Color.bbInk)
                            .padding(.horizontal, 16)
                            .padding(.vertical, 10)
                            .background(
                                Color.bbCard,
                                in: RoundedRectangle(cornerRadius: 18, style: .continuous)
                            )
                    }
                    .buttonStyle(.plain)
                }
            }
            .padding(.top, 8)
            Spacer()
            Spacer()
        }
        .frame(maxWidth: .infinity)
    }

    // MARK: - 消息流

    private func messageList(_ store: ChatStore) -> some View {
        ScrollView {
            LazyVStack(spacing: 10) {
                if store.isShowingStaleCache {
                    Text("内容可能不是最新")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 4)
                }
                if store.hasMoreAbove {
                    // 向上滚动到顶:先揭示内存窗口,窗口用尽拉更早一页(B5 desc 分页)。
                    ProgressView()
                        .padding(.vertical, 8)
                        .onAppear { Task { await store.loadEarlierIfNeeded() } }
                }
                messageRows(store)
                queuedRows(store)
                streamingTail(store)
            }
            .padding(.vertical, 12)
            // 顶排是产品决策(P4):短对话从顶部往下排,不做 iMessage 式置底。
            // 做法是给内容一个"至少一屏高、顶对齐"的框架;滚动锚点仍钉在底部,
            // 因此流式跟随 / 发送落位滚底 / 到顶渐进加载的语义完全不变。
            .containerRelativeFrame(.vertical, alignment: .top)
        }
        .defaultScrollAnchor(.bottom)
        .scrollDismissesKeyboard(.interactively)
        // 发送 / 新消息落位轻轻上浮(减弱动效时关)。
        .animation(reduceMotion ? nil : .spring(duration: 0.3), value: store.displayedMessages.count)
    }

    /// 消息行 + >5 分钟间隔的灰褐时间标(P4)。
    @ViewBuilder
    private func messageRows(_ store: ChatStore) -> some View {
        let displayed = store.displayedMessages
        ForEach(Array(displayed.enumerated()), id: \.element.id) { index, message in
            if index > 0,
               message.createdAt.timeIntervalSince(displayed[index - 1].createdAt) > 5 * 60 {
                timeMark(message.createdAt)
            }
            row(for: message, store: store)
        }
    }

    private func row(for message: ChatMessage, store: ChatStore) -> some View {
        let isStreamingThis = store.streamingAssistantId == message.id && store.isStreaming
        // 模型错误卡锚在本次 run 的 assistant 占位上(重试前 streamingAssistantId 保持)。
        let modelError = store.streamingAssistantId == message.id ? store.lastModelError : nil
        let usage = store.tokenUsageByMessage[message.id]
        return MessageRowView(
            message: message,
            characterName: target.characterName,
            characterAvatarUrl: target.characterAvatarUrl,
            branch: store.branchInfo(of: message),
            streamingSegments: isStreamingThis ? Array(store.streamingSegments.prefix(store.revealedSegmentCount)) : nil,
            recallCount: store.recallCountByMessage[message.id],
            tokenUsageText: showTokenUsage ? usage.map { "消耗 \($0.prompt + $0.completion) tokens" } : nil,
            modelError: modelError,
            onSwitchBranch: { delta in store.switchBranch(of: message, delta: delta) },
            onRetry: { store.retryFailed() },
            onEdit: { editTarget = message },
            onDelete: { Task { await store.delete(message) } },
            onReopenBranch: { Task { await store.reopenBranch(from: message) } },
            onShowDetail: { detailTarget = message },
            onShowRecall: { showRecall(for: message, store: store) },
            onTapImage: { fullscreenImage = $0 }
        )
    }

    /// 排队消息(P4:流尾,半透明 + "等 TA 说完",点按取消)。
    private func queuedRows(_ store: ChatStore) -> some View {
        ForEach(store.queue) { queued in
            QueuedMessageRow(queued: queued) {
                store.cancelQueued(queued)
            }
        }
    }

    /// 等 message_start 时:TA 位置呼吸圆点。
    @ViewBuilder
    private func streamingTail(_ store: ChatStore) -> some View {
        if store.streamPhase == .awaitingReply || store.streamPhase == .reconnecting {
            HStack {
                CharacterAvatarView(name: target.characterName, avatarUrl: target.characterAvatarUrl, size: 30)
                BreathingDot().padding(.leading, 4)
                Spacer()
            }
            .padding(.horizontal, 12)
        }
    }

    private func timeMark(_ date: Date) -> some View {
        Text(ConversationTimeFormatter.string(for: date))
            .font(.bbCaption)
            .monospacedDigit()
            .foregroundStyle(Color.bbSubtext)
            .frame(maxWidth: .infinity)
            .padding(.vertical, 4)
    }

    // MARK: - 断线横幅(F8)

    /// 断线:输入栏上方"连接中…"(自动重放)→ 重放耗尽变"连接失败,点这里重试"。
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
            .frame(maxWidth: .infinity)
            .padding(.vertical, 6)
        case .failed:
            Button {
                store.retryFailed()
            } label: {
                Text(store.recoveryFailureReason ?? "连接失败,点这里重试")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbAccent)
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 6)
                    .multilineTextAlignment(.center)
                    .lineLimit(2)
            }
        default:
            EmptyView()
        }
    }

    // MARK: - 顶部栏

    @ToolbarContentBuilder
    private var toolbarContent: some ToolbarContent {
        ToolbarItem(placement: .principal) {
            HStack(spacing: 8) {
                CharacterAvatarView(name: target.characterName, avatarUrl: target.characterAvatarUrl, size: 30)
                VStack(alignment: .leading, spacing: 1) {
                    Text(target.characterName)
                        .font(.body.weight(.semibold))
                        .foregroundStyle(Color.bbInk)
                        .lineLimit(1)
                    // 状态行只有一行,轮换显示:流式中「正在输入…」优先;
                    // 非默认身份时否则显示防呆小字「以 X 的身份」(§3.3),
                    // 默认身份不显示(单身份 / 默认身份零噪音)。
                    if store?.isStreaming == true {
                        Text("正在输入…")
                            .font(.caption)
                            .foregroundStyle(Color.bbSubtext)
                    } else if let current = appState.identity.current, !current.isDefault {
                        Text("以 \(current.username) 的身份")
                            .font(.caption)
                            .foregroundStyle(Color.bbSubtext)
                    }
                }
            }
            .accessibilityElement(children: .combine)
        }
        ToolbarItem(placement: .topBarTrailing) {
            Button {
                Task { await openCharacterDetail() }
            } label: {
                if isOpeningDetail {
                    ProgressView().controlSize(.small)
                } else {
                    Image(systemName: "info.circle")
                        .foregroundStyle(Color.bbSubtext)
                }
            }
            .disabled(isOpeningDetail)
            .accessibilityLabel("伙伴主页")
        }
    }

    // MARK: - ✦ 教学与召回

    private func showRecall(for message: ChatMessage, store: ChatStore) {
        if showTeaching {
            // 教学气泡在位时,点 ✦ 先点掉教学。
            dismissTeaching()
            return
        }
        recallCount = store.recallCountByMessage[message.id]
    }

    private func dismissTeaching() {
        showTeaching = false
        teachingDone = true
    }

    // MARK: - 杂项

    /// ⓘ 进伙伴主页:先拉真实角色资料(getCharacter)再推入,失败 toast 不跳转。
    private func openCharacterDetail() async {
        guard !isOpeningDetail else { return }
        isOpeningDetail = true
        defer { isOpeningDetail = false }
        do {
            let character = try await appState.client.getCharacter(id: target.characterId)
            detailCharacter = CharacterSummary(character)
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            store?.toast = BBToastMessage("没打开,稍后再试", isError: true)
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
            // 选择器的 toast 复用聊天页的同一条 toast 通道,不另开浮层。
            modelSelector = ModelSelectorStore(
                client: appState.client,
                conversationId: target.conversationId,
                onSessionExpired: { appState.noteSessionExpired() },
                onToast: { [store] message in store?.toast = message }
            )
        }
        if promptContext == nil {
            promptContext = ConversationPromptStore(
                client: appState.client,
                characterId: target.characterId,
                onSessionExpired: { appState.noteSessionExpired() }
            )
        }
        guard let store else { return }
        if !appState.isNetworkReachable {
            store.handleNetworkBecameUnavailable()
        }
        // 消息历史与模型选择器并行加载(药丸尽快显示真实模型名)。
        let selectorTask = Task { await modelSelector?.loadIfNeeded() }
        await store.load()
        await selectorTask.value
        if let count = store.readCount { onMarkRead(count) }
    }

    /// 教学气泡覆盖层(点掉不再出现)。
    @ViewBuilder
    private var teachingOverlay: some View {
        if showTeaching {
            VStack {
                Spacer()
                Button(action: dismissTeaching) {
                    HStack(spacing: 6) {
                        Text("✦")
                        Text("TA 会记住你们的对话,点这里看 TA 记住了什么")
                            .font(.bbCaption)
                    }
                    .foregroundStyle(Color.bbInk)
                    .padding(.horizontal, 16)
                    .padding(.vertical, 10)
                    .background(
                        Color.bbCard,
                        in: RoundedRectangle(cornerRadius: 14, style: .continuous)
                    )
                    .shadow(color: Color.bbInk.opacity(0.08), radius: 8, y: 2)
                }
                .buttonStyle(.plain)
                .padding(.bottom, 88)
            }
            .transition(.opacity)
        }
    }
}

/// sheet item 化:PendingImage 用内容指纹,图片引用用 url。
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

/// 顶排佐证(P4 产品决策):三条短消息贴顶排,不置底。
/// 复刻 messageList 的布局结构(内容至少一屏高、顶对齐 + 底部滚动锚点),
/// 用静态消息渲染,不依赖 ChatStore / 网络。
#Preview("三条短消息(顶排)") {
    let messages = [
        ChatMessage(localId: "p1", parentId: nil, role: .user, text: "今天过得怎么样?", status: .complete),
        ChatMessage(localId: "p2", parentId: "p1", role: .assistant, text: "还不错呀,下午晒了会儿太阳。你呢?", status: .complete),
        ChatMessage(localId: "p3", parentId: "p2", role: .user, text: "我也挺好的,刚喝完一杯咖啡。", status: .complete),
    ]
    NavigationStack {
        VStack(spacing: 0) {
            ScrollView {
                LazyVStack(spacing: 10) {
                    ForEach(messages) { message in
                        MessageRowView(
                            message: message,
                            characterName: "小满",
                            characterAvatarUrl: nil,
                            branch: nil,
                            streamingSegments: nil,
                            recallCount: nil,
                            tokenUsageText: nil,
                            modelError: nil
                        )
                    }
                }
                .padding(.vertical, 12)
                .containerRelativeFrame(.vertical, alignment: .top)
            }
            .defaultScrollAnchor(.bottom)
            ChatInputBar(text: .constant(""), onPickImage: { _ in }, onSend: {})
        }
        .background(Color.bbBackground)
        .navigationTitle("小满")
        .navigationBarTitleDisplayMode(.inline)
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.light)
}
