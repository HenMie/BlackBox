import Foundation
import UIKit
import Networking
import DesignSystem

/// P4 聊天页数据层:历史(B5 desc 倒序分页 + SwiftData 缓存)、
/// 流式状态机、排队发送、分支切换、编辑/删除/重开分支。
///
/// 历史分页(B5):首屏拉最新一页(order=desc)直接显示;向上滚动到顶先吃
/// 内存窗口(渐进展示手感),窗口用尽再用 next_cursor 拉更早一页往前拼。
/// 流式进行中的新消息总是追加在尾部,不属于分页内容。
///
/// 流式状态机:
/// ```
/// idle ──send──▶ awaitingReply ──message_start──▶ streaming ──done(stop)──▶ idle(→ 排空队列)
///                  │                                  │
///                  │        断线(RunStreamer 自动整体重放,onReconnect 回调)
///                  ▼                                  ▼
///              reconnecting ◀──────────────────────────┘
///                  │ 重放耗尽 / 硬错误
///                  ▼
///              failed(横幅"连接失败,点这里重试";retry 复用同一幂等键)
/// streaming ──error 事件 + done(error)──▶ idle + assistantError(TA 位错误卡 + [重试],
///                                        retry 换新幂等键,服务端存的是失败转录)
/// ```
@Observable
@MainActor
final class ChatStore {
    enum Phase: Equatable {
        /// 首屏加载中且无缓存(骨架气泡)。
        case loading
        case loaded
        /// 加载失败且无缓存可显示。
        case failed
    }

    enum StreamPhase: Equatable {
        case idle
        /// 已发送,等 message_start(TA 位置呼吸圆点)。
        case awaitingReply
        /// 正在接收内容。
        case streaming
        /// 断线自动重放中(横幅"连接中…")。
        case reconnecting
        /// 重放耗尽或硬错误(横幅"连接失败,点这里重试";我的气泡红点)。
        case failed
    }

    /// 待发送图片(相册选图,入队/发送时才上传)。
    struct PendingImage: Equatable, Sendable {
        let data: Data
        let filename: String
        let mimeType: String
    }

    /// 排队消息(P4:流式中允许排队,气泡半透明 + "等 TA 说完",可取消)。
    struct QueuedMessage: Identifiable, Equatable, Sendable {
        let id: String
        let text: String
        let image: PendingImage?
        var stickerMediaId: String?
    }

    /// 一次在飞 run 的上下文(手动重试时复用)。
    private struct ActiveRun {
        let ownerUserId: String
        let userMessageId: String
        let assistantMessageId: String
        let idempotencyKey: String
        let parentId: String?
        let createdAt: Date
        var parts: [Components.Schemas.MessagePart] = []
        var fullText = ""
        var recallCount = 0
        var promptInspect: PromptInspectSummary?
        var tokenUsage: (prompt: Int, completion: Int)?
        /// 模型 / 上游 error 事件内容;nil 表示尚未收到。
        var modelError: String?
        var recoveryState: PendingRunState = .pending
        var failureReason: String?
    }

    private let transport: any ChatTransporting
    private let cache: (any ChatMessageCaching)?
    private let pendingRuns: any PendingRunPersisting
    private let ownerUserId: () -> String?
    private let conversationId: String
    private let onSessionExpired: () -> Void
    private let onStreamingChange: (Bool) -> Void
    private let defaults: UserDefaults

    // MARK: - 对外状态

    private(set) var phase: Phase = .loading
    /// 展示缓存而刷新失败:顶部一行"内容可能不是最新"。
    private(set) var isShowingStaleCache = false
    /// 全量消息(含非活跃分支),按 createdAt 升序。
    private(set) var messages: [ChatMessage] = []
    private(set) var headId: String?
    private(set) var streamPhase: StreamPhase = .idle
    /// 可见的恢复失败原因，供聊天页 banner 与人工重试入口使用。
    private(set) var recoveryFailureReason: String?
    private(set) var queue: [QueuedMessage] = []
    var toast: BBToastMessage?

    /// 流式逐段淡入:全量文本切好的段 + 已揭示段数。
    private(set) var streamingSegments: [String] = []
    private(set) var revealedSegmentCount = 0
    /// 当前 run 的 assistant 消息 id(占位 / 错误卡定位)。
    private(set) var streamingAssistantId: String?

    /// 会话级衍生信息(本次运行内有效;历史消息从自身 metadata 读)。
    private(set) var recallCountByMessage: [String: Int] = [:]
    private(set) var tokenUsageByMessage: [String: (prompt: Int, completion: Int)] = [:]
    private(set) var promptInspectByMessage: [String: PromptInspectSummary] = [:]

    /// 分支选择记忆:{锚点(父 id / 根哨兵): 选中的消息 id},按会话持久化。
    private(set) var branchChoices: [String: String]
    /// 向上滚动渐进揭示:当前展示活跃路径尾部多少条。
    private(set) var visibleCount = 60

    // MARK: - B5 倒序分页状态

    /// 历史页大小(一页直接成为首屏,不再一次性拉全量)。
    private static let historyPageSize: Int32 = 50
    /// 更早一页的游标(desc 模式 next_cursor 指向已加载页最旧一条);nil = 尚未建立。
    private var earlierCursor: String?
    /// 服务端是否还有更早历史(缓存先乐观假设有,首次网络到达后校准)。
    private(set) var historyHasMore = false
    private(set) var isLoadingEarlier = false
    /// 首次网络刷新是否已完成(区分"缓存展示中"与"已和网络对账")。
    private var didSyncFromNetwork = false
    /// 进入会话时服务端的消息总数(会话列表顺路传入;分页后总数不可知,
    /// 用它 + 尾部增量驱动已读标记,见 readCount)。
    private var serverMessageCount: Int?
    /// 已读标记用的消息总数:历史未截断(hasMore=false)时 messages.count 精确;
    /// 只加载了最新窗口时用服务端进入值(刷新中按尾部新增累加,见 refreshFromNetwork)。
    /// 进入来源没带总数且历史被截断时为 nil —— 此时不动已读标记。
    var readCount: Int? {
        historyHasMore ? serverMessageCount : messages.count
    }

    private var activeRun: ActiveRun?
    private var revealTask: Task<Void, Never>?
    /// 在飞的 consume 任务。刻意不随 store 释放而取消:切回列表页流式仍继续
    /// (列表呼吸圆点同步亮着),这与 F8"切后台恢复自动续上"同向。
    private var streamTask: Task<Void, Never>?
    /// 409 still-in-progress 在前台继续以同一幂等键拉转录，不设置额外次数上限。
    private var pendingRecoveryTask: Task<Void, Never>?
    /// 每次启动或取消一个 SSE 消费任务都会递增。旧任务即使晚到，也不能
    /// 覆盖同一 ChatStore 中已经开始的新 run。
    private var streamGeneration = 0
    /// 成功事件后的服务端历史对账期间，暂不允许新 run 覆盖本地消息窗口。
    private var isReconcilingRun = false
    private var appIsActive = true
    private var networkIsReachable = true
    /// 最近一次权威历史页中的消息状态，用于确定 run 是否真的完成。
    private var serverMessageStatusById: [String: String] = [:]

    init(
        transport: any ChatTransporting,
        cache: (any ChatMessageCaching)?,
        pendingRuns: any PendingRunPersisting,
        ownerUserId: @escaping () -> String?,
        conversationId: String,
        serverMessageCount: Int? = nil,
        defaults: UserDefaults = .standard,
        onSessionExpired: @escaping () -> Void,
        onStreamingChange: @escaping (Bool) -> Void = { _ in }
    ) {
        self.transport = transport
        self.cache = cache
        self.pendingRuns = pendingRuns
        self.ownerUserId = ownerUserId
        self.conversationId = conversationId
        self.serverMessageCount = serverMessageCount
        self.defaults = defaults
        self.onSessionExpired = onSessionExpired
        self.onStreamingChange = onStreamingChange
        let key = Self.branchChoicesKey(conversationId: conversationId)
        self.branchChoices = defaults.dictionary(forKey: key) as? [String: String] ?? [:]
    }

    // MARK: - 派生

    /// 当前活跃分支路径(根 → 分支头)。
    var activePath: [ChatMessage] {
        ChatTree.activePath(messages: messages, headId: headId, choices: branchChoices)
    }

    /// 实际渲染的消息窗口(尾部 visibleCount 条)。
    var displayedMessages: [ChatMessage] {
        Array(activePath.suffix(visibleCount))
    }

    var hasMoreAbove: Bool {
        visibleCount < activePath.count || historyHasMore
    }

    var isStreaming: Bool {
        streamPhase == .awaitingReply || streamPhase == .streaming || streamPhase == .reconnecting
    }

    private var currentOwnerUserId: String? {
        ownerUserId()
    }

    func branchInfo(of message: ChatMessage) -> (index: Int, count: Int)? {
        let siblings = ChatTree.siblings(of: message, in: messages)
        guard siblings.count > 1, let index = siblings.firstIndex(where: { $0.id == message.id }) else { return nil }
        return (index + 1, siblings.count)
    }

    // MARK: - 历史加载(网络为先 + SwiftData 缓存)

    func load() async {
        if messages.isEmpty {
            loadFromCache()
            if messages.isEmpty { phase = .loading }
        }
        if await refreshFromNetwork() {
            await recoverPendingRunIfNeeded()
        }
    }

    /// 切后台回前台:先以服务端历史对账，再安全地恢复仍未完成的同键 run。
    func handleBecameActive() async {
        let wasInactive = !appIsActive
        appIsActive = true
        if wasInactive { cancelInFlightRunForRecovery() }
        if await refreshFromNetwork() {
            await recoverPendingRunIfNeeded()
        }
    }

    /// App 即将进入后台时停止本进程的流消费，但保留已落盘的请求意图。
    func handleBecameInactive() {
        appIsActive = false
        pendingRecoveryTask?.cancel()
        pendingRecoveryTask = nil
        cancelInFlightRunForRecovery()
    }

    /// 可达性变为不可用时不再继续恢复任务；现有 SSE 也由同一持久化意图接管。
    func handleNetworkBecameUnavailable() {
        networkIsReachable = false
        pendingRecoveryTask?.cancel()
        pendingRecoveryTask = nil
        cancelInFlightRunForRecovery()
    }

    /// 仅由 App 级网络状态的「不可用 -> 可用」边沿调用。
    func handleNetworkRecovered() async {
        networkIsReachable = true
        guard appIsActive else { return }
        cancelInFlightRunForRecovery()
        if await refreshFromNetwork() {
            await recoverPendingRunIfNeeded()
        }
    }

    /// 向上滚动到顶:先吃内存窗口(渐进展示手感),窗口用尽再拉更早一页(B5)。
    /// desc 分页从最新往回翻,新页拼到头部;流式中的新消息永远追加尾部,不走这里。
    func loadEarlierIfNeeded() async {
        if visibleCount < activePath.count {
            visibleCount += 60
            return
        }
        // earlierCursor 为 nil = 首次网络刷新还没回来(纯缓存展示),等刷新后自然可拉。
        guard historyHasMore, !isLoadingEarlier, let earlierCursor else { return }
        isLoadingEarlier = true
        defer { isLoadingEarlier = false }
        do {
            let page = try await transport.listMessages(
                conversationId: conversationId,
                cursor: earlierCursor,
                limit: Self.historyPageSize,
                order: .desc
            )
            // desc 页(新→旧)翻成升序往前拼;后端取消的空占位不进消息树。
            let older = page.messages
                .filter { !($0.status == "cancelled" && $0.textContent.isEmpty) }
                .reversed()
                .map(ChatMessage.init)
            let known = Set(messages.map(\.id))
            messages.insert(contentsOf: older.filter { !known.contains($0.id) }, at: 0)
            // 防御:乐观消息必在尾部,这里只为守住升序不变式。
            messages.sort { ($0.createdAt, $0.id) < ($1.createdAt, $1.id) }
            self.earlierCursor = page.nextCursor
            historyHasMore = page.hasMore
            visibleCount += 60
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            toast = BBToastMessage("更早的消息没拉下来,稍后再试", isError: true)
        }
    }

    /// 网络对账:只拉最新一页(desc),整窗替换已加载历史。
    /// 更早的已翻页历史被丢弃(滚动锚点钉在底部,最新页覆盖视野内全部内容);
    /// 删除单条走 removeLocal + 本次刷新,旧窗里的陈旧消息随替换清掉。
    @discardableResult
    private func refreshFromNetwork() async -> Bool {
        do {
            let page = try await transport.listMessages(
                conversationId: conversationId,
                cursor: nil,
                limit: Self.historyPageSize,
                order: .desc
            )
            // 后端取消的 assistant 占位(error 后 cleanup)不进消息树,避免污染分支组。
            let fresh = page.messages
                .filter { !($0.status == "cancelled" && $0.textContent.isEmpty) }
            // 已读总数追踪:截断状态下按"这次新出现在尾部的消息数"累加
            // (重试复用同一 id,不会被重复计数)。
            if didSyncFromNetwork, page.hasMore, serverMessageCount != nil {
                let known = Set(messages.map(\.id))
                serverMessageCount! += fresh.filter { !known.contains($0.id) }.count
            }
            messages = fresh.reversed().map(ChatMessage.init)
            serverMessageStatusById = Dictionary(
                fresh.map { ($0.id, $0.status) },
                uniquingKeysWith: { first, _ in first }
            )
            // 分支头以服务端为准(可能为 null = 空会话);乐观期不会走到这里
            // (刷新仅发生在空闲/收尾,见 loadEarlierIfNeeded 注释)。
            headId = page.headId
            earlierCursor = page.nextCursor
            historyHasMore = page.hasMore
            didSyncFromNetwork = true
            if !page.hasMore { serverMessageCount = messages.count }
            writeCache(page.messages)
            phase = .loaded
            isShowingStaleCache = false
            return true
        } catch APIError.unauthenticated {
            onSessionExpired()
            return false
        } catch {
            if messages.isEmpty { loadFromCache() }
            isShowingStaleCache = !messages.isEmpty
            phase = messages.isEmpty ? .failed : .loaded
            return false
        }
    }

    // MARK: - 发送与排队

    /// 发送文本 / 图片。流式中调用进入队列(P4 排队语义)。
    func send(text: String, image: PendingImage? = nil) {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty || image != nil else { return }
        guard activeRun?.ownerUserId == nil || activeRun?.ownerUserId == currentOwnerUserId else {
            recoveryFailureReason = "账号已切换，请重新打开会话"
            return
        }
        if streamPhase != .idle || isReconcilingRun || activeRun?.recoveryState == .pending || activeRun?.recoveryState == .recovering {
            queue.append(QueuedMessage(id: UUID().uuidString.lowercased(), text: trimmed, image: image))
            return
        }
        streamTask = Task { await self.performSend(text: trimmed, image: image) }
    }

    /// 发送贴纸(三期):点选即发,不动输入栏草稿;流式中进队列(同 P4 语义)。
    func send(stickerMediaId: String) {
        guard activeRun?.ownerUserId == nil || activeRun?.ownerUserId == currentOwnerUserId else {
            recoveryFailureReason = "账号已切换，请重新打开会话"
            return
        }
        if streamPhase != .idle || isReconcilingRun || activeRun?.recoveryState == .pending || activeRun?.recoveryState == .recovering {
            queue.append(QueuedMessage(id: UUID().uuidString.lowercased(), text: "", image: nil, stickerMediaId: stickerMediaId))
            return
        }
        streamTask = Task { await self.performSend(text: "", image: nil, stickerMediaId: stickerMediaId) }
    }

    /// 点排队气泡取消。
    func cancelQueued(_ queued: QueuedMessage) {
        queue.removeAll { $0.id == queued.id }
    }

    private func performSend(text: String, image: PendingImage?, stickerMediaId: String? = nil) async {
        guard let owner = currentOwnerUserId else {
            toast = BBToastMessage("账号信息尚未就绪，暂时不能发送", isError: true)
            return
        }
        var parts: [Components.Schemas.MessagePart] = []
        var localImageData: Data?
        if let image {
            do {
                let asset = try await transport.uploadFile(data: image.data, filename: image.filename)
                parts.append(.image(
                    mediaId: asset.id,
                    displayURL: transport.mediaURL(forMediaId: asset.id),
                    filename: asset.filename,
                    mimeType: asset.mimeType
                ))
                localImageData = image.data
            } catch APIError.unauthenticated {
                onSessionExpired()
                return
            } catch {
                // 上传失败:我的气泡红点 + "没发出去,点这里重试"(整条可重发)。
                let failedId = UUID().uuidString.lowercased()
                appendLocal(ChatMessage(
                    localId: failedId, parentId: activePath.last?.id, role: .user,
                    text: text, localImageData: image.data, status: .failed
                ))
                activeRun = ActiveRun(
                    ownerUserId: owner,
                    userMessageId: failedId,
                    assistantMessageId: UUID().uuidString.lowercased(),
                    idempotencyKey: IdempotencyKey.make(),
                    parentId: activePath.last?.id,
                    createdAt: .now
                )
                failedRunPayload = (text: text, image: image)
                streamPhase = .failed
                recoveryFailureReason = "图片上传失败，请点击重试"
                return
            }
        }
        if let stickerMediaId { parts.append(.sticker(mediaId: stickerMediaId)) }
        if !text.isEmpty { parts.append(.text(text)) }
        _ = startRun(
            parts: parts,
            parentId: activePath.last?.id,
            userMessageId: UUID().uuidString.lowercased(),
            assistantMessageId: UUID().uuidString.lowercased(),
            idempotencyKey: IdempotencyKey.make(),
            optimisticText: text.isEmpty && stickerMediaId == nil ? nil : text,
            optimisticImageData: localImageData,
            optimisticStickerIds: stickerMediaId.map { [$0] } ?? []
        )
    }

    /// 发送失败 / 断线重试:复用同一组消息 id 与幂等键(安全重放)。
    /// 模型错误重试(error 事件后):换新幂等键与 assistant id —— 服务端存的
    /// 是失败转录,同 key 只会重放失败。
    func retryFailed() {
        // 模型/上游错误:我的消息已在服务端,以同一 user_message_id 起新 run
        // (长出新的 TA 兄弟分支)。
        if lastModelError != nil, let run = activeRun {
            let didStart = startRun(
                parts: run.parts,
                parentId: run.parentId,
                userMessageId: run.userMessageId,
                assistantMessageId: UUID().uuidString.lowercased(),
                idempotencyKey: IdempotencyKey.make(),
                optimisticText: nil,
                optimisticImageData: nil,
                existingUserMessage: true
            )
            if didStart {
                removeLocal(id: run.assistantMessageId)
                lastModelError = nil
            }
            return
        }
        guard streamPhase == .failed, let run = activeRun else { return }
        if run.parts.isEmpty, let payload = failedRunPayload {
            // 上传阶段就失败:撤掉失败气泡,整条重新发送(重新上传)。
            removeLocal(id: run.userMessageId)
            activeRun = nil
            failedRunPayload = nil
            streamPhase = .idle
            streamTask = Task { await self.performSend(text: payload.text, image: payload.image) }
            return
        }
        if run.recoveryState == .needsManualRetry {
            let didStart = startRun(
                parts: run.parts,
                parentId: run.parentId,
                userMessageId: UUID().uuidString.lowercased(),
                assistantMessageId: UUID().uuidString.lowercased(),
                idempotencyKey: IdempotencyKey.make(),
                optimisticText: run.parts.compactMap(\.textValue).joined(separator: "\n"),
                optimisticImageData: nil,
                optimisticStickerIds: run.parts.compactMap(\.stickerMediaId)
            )
            if didStart {
                removePendingRun(for: run)
            }
            return
        }
        // 传输失败:同 key 同 id 重放(幂等安全)。我的乐观气泡已在,重置状态。
        updateLocal(id: run.userMessageId) { $0.status = .sending }
        removeLocal(id: run.assistantMessageId)
        _ = startRun(
            parts: run.parts,
            parentId: run.parentId,
            userMessageId: run.userMessageId,
            assistantMessageId: run.assistantMessageId,
            idempotencyKey: run.idempotencyKey,
            optimisticText: nil,
            optimisticImageData: nil,
            existingUserMessage: true,
            createdAt: run.createdAt
        )
    }

    /// error 事件后的 TA 位错误卡文案(不伪装成 TA 说的话)。
    private(set) var lastModelError: String?
    /// 发送载荷快照(重试用)。
    private var failedRunPayload: (text: String, image: PendingImage?)?

    // MARK: - 流式

    private func startRun(
        parts: [Components.Schemas.MessagePart],
        parentId: String?,
        userMessageId: String,
        assistantMessageId: String,
        idempotencyKey: String,
        optimisticText: String?,
        optimisticImageData: Data?,
        optimisticStickerIds: [String] = [],
        existingUserMessage: Bool = false,
        createdAt: Date? = nil
    ) -> Bool {
        guard let owner = currentOwnerUserId else {
            toast = BBToastMessage("账号信息尚未就绪，暂时不能发送", isError: true)
            return false
        }
        var run = ActiveRun(
            ownerUserId: owner,
            userMessageId: userMessageId,
            assistantMessageId: assistantMessageId,
            idempotencyKey: idempotencyKey,
            parentId: parentId,
            createdAt: createdAt ?? .now
        )
        run.parts = parts
        guard persist(run: run, state: .pending, failureReason: nil) else {
            return false
        }
        if !existingUserMessage {
            appendLocal(ChatMessage(
                localId: userMessageId, parentId: parentId, role: .user,
                text: optimisticText ?? "", localImageData: optimisticImageData,
                stickerIds: optimisticStickerIds, status: .sending
            ))
        }
        headId = userMessageId
        activeRun = run
        streamingSegments = []
        revealedSegmentCount = 0
        streamingAssistantId = nil
        lastModelError = nil
        recoveryFailureReason = nil
        streamPhase = .awaitingReply
        onStreamingChange(true)
        beginStreaming(run)
        return true
    }

    private func beginStreaming(_ run: ActiveRun) {
        guard isCurrentRun(run) else { return }
        guard persist(run: run, state: .recovering, failureReason: nil) else {
            streamPhase = .failed
            updateLocal(id: run.userMessageId) { $0.status = .failed }
            recoveryFailureReason = "待恢复消息保存失败，请稍后重试"
            onStreamingChange(false)
            return
        }
        streamGeneration &+= 1
        let generation = streamGeneration
        let stream = transport.streamRun(
            conversationId: conversationId,
            parts: run.parts,
            parentId: run.parentId,
            userMessageId: run.userMessageId,
            assistantMessageId: run.assistantMessageId,
            idempotencyKey: run.idempotencyKey
        ) { [weak self] _, _ in
            // RunStreamer 每次整体重放前回调:横幅转"连接中…"(F8)。
            Task { @MainActor in self?.noteReconnecting(for: run, generation: generation) }
        }
        streamTask = Task { [weak self] in
            await self?.consume(stream: stream, run: run, generation: generation)
        }
    }

    private func noteReconnecting(for run: ActiveRun, generation: Int) {
        guard isCurrentRun(run, generation: generation),
              streamPhase == .awaitingReply || streamPhase == .streaming else { return }
        streamPhase = .reconnecting
    }

    private func consume(
        stream: AsyncThrowingStream<RunEvent, any Error>,
        run: ActiveRun,
        generation: Int
    ) async {
        guard isCurrentRun(run, generation: generation) else { return }
        do {
            for try await event in stream {
                guard isCurrentRun(run, generation: generation) else {
                    discardStaleRunIfAccountChanged(run)
                    return
                }
                // 任何事件到达都说明连接已恢复。
                if streamPhase == .reconnecting { streamPhase = .streaming }
                handle(event: event, for: run, generation: generation)
                if event.isTerminal { break }
            }
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard isCurrentRun(run, generation: generation) else {
                discardStaleRunIfAccountChanged(run)
                return
            }
            streamPhase = .failed
            recoveryFailureReason = "登录已失效，请重新登录后恢复发送"
            updateLocal(id: run.userMessageId) { $0.status = .failed }
            markRunFailed(run, state: .needsLogin, reason: "登录已失效，请重新登录后恢复发送", generation: generation)
            onStreamingChange(false)
            onSessionExpired()
            return
        } catch {
            guard isCurrentRun(run, generation: generation) else {
                discardStaleRunIfAccountChanged(run)
                return
            }
            if isInProgressConflict(error), appIsActive, networkIsReachable {
                clearVolatileAssistant(for: run)
                streamPhase = .reconnecting
                markRunFailed(run, state: .recovering, reason: "服务器仍在处理中，正在恢复", generation: generation)
                scheduleInProgressRecovery(run, generation: generation)
                return
            }
            // 重放预算耗尽 / 硬错误:横幅"连接失败,点这里重试",我的气泡红点。
            streamPhase = .failed
            updateLocal(id: run.userMessageId) { $0.status = .failed }
            let state: PendingRunState = isNonRetryableConflict(error) ? .needsManualRetry : .failed
            let reason = failureReason(for: error)
            recoveryFailureReason = reason
            markRunFailed(run, state: state, reason: reason, generation: generation)
            onStreamingChange(false)
            return
        }
        guard isCurrentRun(run, generation: generation) else {
            discardStaleRunIfAccountChanged(run)
            return
        }
        await finalizeRun(for: run, generation: generation)
    }

    private func handle(event: RunEvent, for expectedRun: ActiveRun, generation: Int) {
        guard isCurrentRun(expectedRun, generation: generation), var run = activeRun else { return }
        switch event.type {
        case "message_start":
            streamPhase = .streaming
            streamingAssistantId = run.assistantMessageId
            appendLocal(ChatMessage(
                localId: run.assistantMessageId, parentId: run.userMessageId,
                role: .assistant, text: "", status: .running
            ))
            headId = run.assistantMessageId
        case "content_chunk":
            guard let content = event.data?["content"]?.stringValue, !content.isEmpty else { break }
            run.fullText += content
            activeRun = run
            streamingSegments = Self.segments(of: run.fullText)
            scheduleReveal()
        case "memory_recall":
            if event.data?["status"]?.stringValue == "completed",
               let count = event.data?["result_count"]?.intValue {
                run.recallCount = count
                activeRun = run
            }
        case "prompt_inspect":
            let modelInfo = event.data?["model_info"]
            run.promptInspect = PromptInspectSummary(
                provider: modelInfo?["provider"]?.stringValue,
                model: modelInfo?["model"]?.stringValue,
                baseURL: modelInfo?["base_url"]?.stringValue,
                totalTokenEstimate: event.data?["total_token_estimate"]?.intValue
            )
            activeRun = run
        case "token_usage":
            if let prompt = event.data?["prompt_tokens"]?.intValue,
               let completion = event.data?["completion_tokens"]?.intValue {
                run.tokenUsage = (prompt, completion)
                activeRun = run
            }
        case "error":
            run.modelError = event.data?["error"]?.stringValue ?? "生成失败了"
            activeRun = run
            lastModelError = run.modelError
        default:
            break
        }
    }

    /// done 后的收尾:成功 →  reconcile 历史 + 排空队列;模型错误 → TA 位错误卡。
    private func finalizeRun(for run: ActiveRun, generation: Int) async {
        guard isCurrentRun(run, generation: generation), let currentRun = activeRun else {
            discardStaleRunIfAccountChanged(run)
            return
        }
        let run = currentRun
        revealTask?.cancel()
        revealTask = nil
        onStreamingChange(false)

        if let modelError = run.modelError {
            // 模型/上游错误:TA 气泡位置显示错误说明 + [重试],不伪装成 TA 的话。
            updateLocal(id: run.userMessageId) { $0.status = .complete }
            updateLocal(id: run.assistantMessageId) { $0.status = .complete; $0.text = "" }
            streamPhase = .idle
            lastModelError = modelError
            markRunFailed(run, state: .modelError, reason: modelError, generation: generation)
            return
        }

        updateLocal(id: run.userMessageId) { $0.status = .complete }
        updateLocal(id: run.assistantMessageId) { $0.status = .complete; $0.text = run.fullText }
        if run.recallCount > 0 { recallCountByMessage[run.assistantMessageId] = run.recallCount }
        if let usage = run.tokenUsage { tokenUsageByMessage[run.assistantMessageId] = usage }
        if let inspect = run.promptInspect { promptInspectByMessage[run.assistantMessageId] = inspect }
        streamPhase = .idle
        recoveryFailureReason = nil
        streamingAssistantId = nil
        streamingSegments = []
        activeRun = nil
        failedRunPayload = nil

        // 服务端对账(权威 createdAt / parts / metadata)+ 写缓存。
        isReconcilingRun = true
        let didReconcile = await refreshFromNetwork()
        let canFinish = currentOwnerUserId == run.ownerUserId && streamGeneration == generation
        if canFinish, didReconcile,
           run.recoveryState != .modelError,
           serverMessageStatusById[run.assistantMessageId] == "complete" {
            removePendingRun(for: run)
        }
        isReconcilingRun = false
        guard canFinish else { return }

        // 排空队列:当前回复完成后自动发出下一条(P4)。
        if !queue.isEmpty {
            let next = queue.removeFirst()
            await performSend(text: next.text, image: next.image, stickerMediaId: next.stickerMediaId)
        }
    }

    // MARK: - Pending run 恢复

    /// App 启动/回前台/网络恢复时调用。先检查权威历史，再只重放未完成的同一请求。
    private func recoverPendingRunIfNeeded() async {
        guard appIsActive, networkIsReachable, streamPhase == .idle,
              let owner = currentOwnerUserId else { return }
        let pending: [PendingRunPayload]
        do {
            pending = try pendingRuns.pendingRuns(ownerUserId: owner, conversationId: conversationId)
        } catch {
            toast = BBToastMessage("待恢复消息读取失败，请稍后重试", isError: true)
            return
        }
        guard let payload = pending.first else { return }

        if payload.state != .modelError,
           payload.state != .needsManualRetry,
           payload.state != .needsLogin,
           serverMessageStatusById[payload.assistantMessageId] == "complete" {
            removePendingRun(for: payload)
            return
        }
        if Date.now.timeIntervalSince(payload.createdAt) >= 24 * 60 * 60 {
            let expired = payload.updating(
                state: .needsManualRetry,
                failureReason: "这条消息已超过服务端幂等窗口，请手动重新发送"
            )
            guard savePending(expired) else { return }
            restoreFailedRun(expired)
            return
        }

        switch payload.state {
        case .needsManualRetry, .needsLogin, .modelError:
            restoreFailedRun(payload)
        case .pending, .recovering, .failed:
            clearVolatileAssistant(
                for: ActiveRun(
                    ownerUserId: payload.ownerUserId,
                    userMessageId: payload.userMessageId,
                    assistantMessageId: payload.assistantMessageId,
                    idempotencyKey: payload.idempotencyKey,
                    parentId: payload.parentId,
                    createdAt: payload.createdAt,
                    parts: payload.parts
                )
            )
            if !messages.contains(where: { $0.id == payload.userMessageId }) {
                appendLocal(ChatMessage(
                    localId: payload.userMessageId,
                    parentId: payload.parentId,
                    role: .user,
                    text: payload.parts.compactMap(\.textValue).joined(separator: "\n"),
                    stickerIds: payload.parts.compactMap(\.stickerMediaId),
                    status: .sending
                ))
            }
            var run = ActiveRun(
                ownerUserId: payload.ownerUserId,
                userMessageId: payload.userMessageId,
                assistantMessageId: payload.assistantMessageId,
                idempotencyKey: payload.idempotencyKey,
                parentId: payload.parentId,
                createdAt: payload.createdAt,
                parts: payload.parts
            )
            run.recoveryState = .recovering
            activeRun = run
            headId = run.userMessageId
            streamingSegments = []
            revealedSegmentCount = 0
            streamingAssistantId = nil
            lastModelError = nil
            streamPhase = .awaitingReply
            onStreamingChange(true)
            beginStreaming(run)
        }
    }

    private func restoreFailedRun(_ payload: PendingRunPayload) {
        clearVolatileAssistant(
            for: ActiveRun(
                ownerUserId: payload.ownerUserId,
                userMessageId: payload.userMessageId,
                assistantMessageId: payload.assistantMessageId,
                idempotencyKey: payload.idempotencyKey,
                parentId: payload.parentId,
                createdAt: payload.createdAt,
                parts: payload.parts
            )
        )
        let isModelError = payload.state == .modelError
        if !messages.contains(where: { $0.id == payload.userMessageId }) {
            appendLocal(ChatMessage(
                localId: payload.userMessageId,
                parentId: payload.parentId,
                role: .user,
                text: payload.parts.compactMap(\.textValue).joined(separator: "\n"),
                stickerIds: payload.parts.compactMap(\.stickerMediaId),
                status: isModelError ? .complete : .failed
            ))
        } else {
            updateLocal(id: payload.userMessageId) { $0.status = isModelError ? .complete : .failed }
        }
        var run = ActiveRun(
            ownerUserId: payload.ownerUserId,
            userMessageId: payload.userMessageId,
            assistantMessageId: payload.assistantMessageId,
            idempotencyKey: payload.idempotencyKey,
            parentId: payload.parentId,
            createdAt: payload.createdAt,
            parts: payload.parts
        )
        run.recoveryState = payload.state
        run.failureReason = payload.failureReason
        run.modelError = isModelError ? payload.failureReason : nil
        if isModelError {
            appendLocal(ChatMessage(
                localId: payload.assistantMessageId,
                parentId: payload.userMessageId,
                role: .assistant,
                text: "",
                status: .complete
            ))
        }
        activeRun = run
        headId = isModelError ? run.assistantMessageId : run.userMessageId
        streamingAssistantId = payload.state == .modelError ? run.assistantMessageId : nil
        lastModelError = run.modelError
        recoveryFailureReason = payload.failureReason
        streamPhase = payload.state == .needsLogin ? .failed : (payload.state == .modelError ? .idle : .failed)
    }

    private func scheduleInProgressRecovery(_ run: ActiveRun, generation: Int) {
        guard pendingRecoveryTask == nil else { return }
        pendingRecoveryTask = Task { [weak self] in
            guard let self else { return }
            do {
                try await Task.sleep(for: .seconds(2))
            } catch {
                return
            }
            guard self.appIsActive, self.networkIsReachable,
                  self.isCurrentRun(run, generation: generation),
                  self.streamPhase == .reconnecting else { return }
            self.clearVolatileAssistant(for: run)
            self.streamPhase = .awaitingReply
            self.onStreamingChange(true)
            self.pendingRecoveryTask = nil
            self.beginStreaming(run)
        }
    }

    private func cancelInFlightRunForRecovery() {
        streamGeneration &+= 1
        pendingRecoveryTask?.cancel()
        pendingRecoveryTask = nil
        streamTask?.cancel()
        streamTask = nil
        guard activeRun != nil else { return }
        revealTask?.cancel()
        revealTask = nil
        streamingSegments = []
        revealedSegmentCount = 0
        streamingAssistantId = nil
        streamPhase = .idle
        onStreamingChange(false)
    }

    private func clearVolatileAssistant(for run: ActiveRun) {
        guard currentOwnerUserId == run.ownerUserId,
              activeRun == nil || activeRun?.idempotencyKey == run.idempotencyKey else { return }
        removeLocal(id: run.assistantMessageId)
        revealTask?.cancel()
        revealTask = nil
        streamingSegments = []
        revealedSegmentCount = 0
        streamingAssistantId = nil
        if activeRun?.idempotencyKey == run.idempotencyKey {
            activeRun?.fullText = ""
        }
    }

    private func isCurrentRun(_ run: ActiveRun, generation: Int? = nil) -> Bool {
        guard currentOwnerUserId == run.ownerUserId,
              activeRun?.idempotencyKey == run.idempotencyKey else { return false }
        if let generation { return streamGeneration == generation }
        return true
    }

    /// 账号切换后旧 stream 可能仍有一个晚到事件。只丢弃其内存状态，
    /// 不清理旧账号的 PendingRun，也不改动当前账号的消息树。
    private func discardStaleRunIfAccountChanged(_ run: ActiveRun) {
        guard currentOwnerUserId != run.ownerUserId,
              activeRun?.idempotencyKey == run.idempotencyKey else { return }
        activeRun = nil
        streamPhase = .idle
        streamingAssistantId = nil
        streamingSegments = []
        revealedSegmentCount = 0
        onStreamingChange(false)
    }

    private func isInProgressConflict(_ error: Error) -> Bool {
        guard case let APIError.http(statusCode, _, message, _) = error else { return false }
        return statusCode == 409 && message.lowercased().contains("in progress")
    }

    private func isNonRetryableConflict(_ error: Error) -> Bool {
        guard case let APIError.http(statusCode, _, message, _) = error else { return false }
        return statusCode == 409 && !message.lowercased().contains("in progress")
    }

    private func failureReason(for error: Error) -> String {
        if let apiError = error as? APIError { return apiError.description }
        return error.localizedDescription
    }

    private func markRunFailed(
        _ run: ActiveRun,
        state: PendingRunState,
        reason: String?,
        generation: Int? = nil
    ) {
        guard isCurrentRun(run, generation: generation), var current = activeRun else { return }
        current.recoveryState = state
        current.failureReason = reason
        activeRun = current
        recoveryFailureReason = reason
        _ = persist(run: current, state: state, failureReason: reason)
    }

    private func savePending(_ payload: PendingRunPayload) -> Bool {
        do {
            try pendingRuns.save(payload)
            return true
        } catch {
            toast = BBToastMessage("待恢复消息保存失败，请稍后重试", isError: true)
            return false
        }
    }

    @discardableResult
    private func persist(run: ActiveRun, state: PendingRunState, failureReason: String?) -> Bool {
        savePending(PendingRunPayload(
            ownerUserId: run.ownerUserId,
            conversationId: conversationId,
            userMessageId: run.userMessageId,
            assistantMessageId: run.assistantMessageId,
            idempotencyKey: run.idempotencyKey,
            parentId: run.parentId,
            parts: run.parts,
            state: state,
            failureReason: failureReason,
            createdAt: run.createdAt,
            updatedAt: .now
        ))
    }

    private func removePendingRun(for run: ActiveRun) {
        removePendingRun(ownerUserId: run.ownerUserId, conversationId: conversationId, userMessageId: run.userMessageId)
    }

    private func removePendingRun(for payload: PendingRunPayload) {
        removePendingRun(ownerUserId: payload.ownerUserId, conversationId: payload.conversationId, userMessageId: payload.userMessageId)
    }

    private func removePendingRun(ownerUserId: String, conversationId: String, userMessageId: String) {
        do {
            try pendingRuns.remove(
                ownerUserId: ownerUserId,
                conversationId: conversationId,
                userMessageId: userMessageId
            )
        } catch {
            toast = BBToastMessage("完成状态已确认，但待恢复记录清理失败", isError: true)
        }
    }

    // MARK: - 逐段淡入

    /// 流式"像有人在写":把全量文本切成小段,定时逐段揭示(减弱动效时一次给全)。
    private func scheduleReveal() {
        if UIAccessibility.isReduceMotionEnabled {
            revealedSegmentCount = streamingSegments.count
            return
        }
        guard revealTask == nil else { return }
        revealTask = Task { [weak self] in
            while !Task.isCancelled {
                try? await Task.sleep(for: .milliseconds(80))
                guard let self, !Task.isCancelled else { return }
                if self.revealedSegmentCount >= self.streamingSegments.count { break }
                self.revealedSegmentCount += 1
            }
            self?.revealTask = nil
        }
    }

    /// 切 ~22 字的小段,尽量在标点 / 空白处断开(逐段淡入的粒度)。
    static func segments(of text: String) -> [String] {
        var segments: [String] = []
        var current = ""
        for character in text {
            current.append(character)
            if current.count >= 22, "。,!?;:.、\n ".contains(character) {
                segments.append(current)
                current = ""
            }
        }
        if !current.isEmpty { segments.append(current) }
        return segments
    }

    // MARK: - 分支(F7)

    /// 左右滑动 / 点 ‹ › 静默切换分支;记住选择并同步后端分支头。
    func switchBranch(of message: ChatMessage, delta: Int) {
        let siblings = ChatTree.siblings(of: message, in: messages)
        guard siblings.count > 1,
              let index = siblings.firstIndex(where: { $0.id == message.id }) else { return }
        let newIndex = min(max(index + delta, 0), siblings.count - 1)
        guard newIndex != index else { return }
        let anchor = ChatTree.anchorKey(forParentId: message.parentId)
        branchChoices[anchor] = siblings[newIndex].id
        persistBranchChoices()
        let newLeaf = activePath.last?.id
        guard newLeaf != headId else { return }
        headId = newLeaf
        Task {
            do {
                try await transport.updateBranchHead(conversationId: conversationId, messageId: newLeaf)
            } catch APIError.unauthenticated {
                onSessionExpired()
            } catch {
                toast = BBToastMessage("分支没切过去,稍后再试", isError: true)
            }
        }
    }

    // MARK: - 长按操作

    /// 编辑并重新生成(分支的主要生产者,F7):就地 patch 我的消息,
    /// 再以同一 user_message_id 起 run,长出新的 TA 兄弟分支。
    func editAndRegenerate(_ message: ChatMessage, newText: String) async {
        let trimmed = newText.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty, streamPhase == .idle else { return }
        do {
            _ = try await transport.editMessage(conversationId: conversationId, messageId: message.id, parts: [.text(trimmed)])
            updateLocal(id: message.id) { $0.text = trimmed }
            _ = startRun(
                parts: [.text(trimmed)],
                parentId: message.parentId,
                userMessageId: message.id,
                assistantMessageId: UUID().uuidString.lowercased(),
                idempotencyKey: IdempotencyKey.make(),
                optimisticText: nil,
                optimisticImageData: nil,
                existingUserMessage: true
            )
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            toast = BBToastMessage("没改成,稍后再试", isError: true)
        }
    }

    /// 从此处重开分支:复制我的消息为新兄弟(幂等 upsert),再以其起 run。
    func reopenBranch(from message: ChatMessage) async {
        guard streamPhase == .idle else { return }
        let parts = message.wireParts
        guard !parts.isEmpty else { return }
        do {
            // 先把分支头移到分叉点,保证 run 的 parent 兼容性校验通过。
            try await transport.updateBranchHead(conversationId: conversationId, messageId: message.parentId)
            let newUserId = UUID().uuidString.lowercased()
            _ = try await transport.upsertMessage(
                conversationId: conversationId,
                messageId: newUserId,
                parentId: message.parentId,
                parts: parts
            )
            branchChoices[ChatTree.anchorKey(forParentId: message.parentId)] = newUserId
            persistBranchChoices()
            _ = startRun(
                parts: parts,
                parentId: message.parentId,
                userMessageId: newUserId,
                assistantMessageId: UUID().uuidString.lowercased(),
                idempotencyKey: IdempotencyKey.make(),
                optimisticText: message.text,
                optimisticImageData: nil
            )
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            toast = BBToastMessage("没开成新分支,稍后再试", isError: true)
        }
    }

    /// 删除消息(单条;子消息由后端改挂到其父)。删除即生效,toast 反馈(P10)。
    func delete(_ message: ChatMessage) async {
        do {
            try await transport.deleteMessage(conversationId: conversationId, messageId: message.id)
            await refreshFromNetwork()
            toast = BBToastMessage("已删除")
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            toast = BBToastMessage("没删掉,稍后再试", isError: true)
        }
    }

    // MARK: - 本地乐观消息维护

    private func appendLocal(_ message: ChatMessage) {
        messages.removeAll { $0.id == message.id }
        messages.append(message)
        messages.sort { ($0.createdAt, $0.id) < ($1.createdAt, $1.id) }
    }

    private func updateLocal(id: String, _ mutate: (inout ChatMessage) -> Void) {
        guard let index = messages.firstIndex(where: { $0.id == id }) else { return }
        mutate(&messages[index])
    }

    private func removeLocal(id: String) {
        messages.removeAll { $0.id == id }
    }

    // MARK: - 缓存

    private func loadFromCache() {
        guard let cache else { return }
        let cached: [CachedMessageLike]
        do {
            cached = try cache.loadMessages(conversationId: conversationId)
        } catch {
            toast = BBToastMessage("本地消息缓存读取失败", isError: true)
            return
        }
        guard !cached.isEmpty else { return }
        messages = cached.map(ChatMessage.init(cached:)).sorted { ($0.createdAt, $0.id) < ($1.createdAt, $1.id) }
        headId = messages.last?.id
        // 缓存只有一页窗口,是否有更早历史未知:乐观假设有,等首次网络刷新校准
        // (earlierCursor 此时为 nil,loadEarlierIfNeeded 会等刷新回来再拉)。
        historyHasMore = true
        phase = .loaded
    }

    private func writeCache(_ responses: [Components.Schemas.StoredMessageResponse]) {
        guard let cache else { return }
        do {
            try cache.replaceMessages(responses, conversationId: conversationId)
        } catch {
            toast = BBToastMessage("本地消息缓存写入失败", isError: true)
        }
    }

    // MARK: - 分支选择持久化

    private static func branchChoicesKey(conversationId: String) -> String {
        "bb.branchChoices.\(conversationId)"
    }

    private func persistBranchChoices() {
        defaults.set(branchChoices, forKey: Self.branchChoicesKey(conversationId: conversationId))
    }
}

/// SSE 事件负载(JSONValue)的读取帮手。
private extension JSONValue {
    var stringValue: String? {
        if case let .string(value) = self { return value }
        return nil
    }

    var intValue: Int? {
        if case let .number(value) = self { return Int(value) }
        return nil
    }

    subscript(key: String) -> JSONValue? {
        guard case let .object(object) = self else { return nil }
        return object[key]
    }
}
