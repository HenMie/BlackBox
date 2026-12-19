import Foundation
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
        var progress = ChatRunProgress()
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
    private let cancelFallbackDelay: Duration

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

    /// 当前 run 的 assistant 消息 id(占位 / 错误卡定位)。
    private(set) var streamingAssistantId: String?
    /// 正在向服务端请求停止当前生成。
    private(set) var isCancelling = false
    /// 正常完成流式回复的递增计数（仅 `done(complete)` 且无错误时递增；取消、错误、切后台不触发成功触觉）。
    private(set) var completedStreamCount = 0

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
    private var checkpointTask: Task<Void, Never>?
    private var isPreparingSend = false
    private var historyGeneration = 0
    /// 在飞的 consume 任务。刻意不随 store 释放而取消:切回列表页流式仍继续
    /// (列表呼吸圆点同步亮着),这与 F8"切后台恢复自动续上"同向。
    private var streamTask: Task<Void, Never>?
    /// 409 still-in-progress 在前台继续以同一幂等键拉转录，不设置额外次数上限。
    private var pendingRecoveryTask: Task<Void, Never>?
    /// 主动停止流式生成时的兜底对账定时器。
    private var cancelFallbackTask: Task<Void, Never>?
    /// 静默分支切换的服务端同步任务（串行化，避免快速切换导致乱序写入）。
    private var branchSyncTask: Task<Void, Never>?
    private var branchSyncGeneration = 0
    /// 按消息 ID 隔离珍藏切换请求代次，避免快速双击时旧响应覆盖或误回滚新状态。
    private var bookmarkGenerations: [String: Int] = [:]
    /// 每次启动或取消一个 SSE 消费任务都会递增。旧任务即使晚到，也不能
    /// 覆盖同一 ChatStore 中已经开始的新 run。
    private var streamGeneration = 0
    /// 成功事件后的服务端历史对账期间，暂不允许新 run 覆盖本地消息窗口。
    private(set) var isReconcilingRun = false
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
        cancelFallbackDelay: Duration = .seconds(4),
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
        self.cancelFallbackDelay = cancelFallbackDelay
        self.onSessionExpired = onSessionExpired
        self.onStreamingChange = onStreamingChange
        let key = Self.branchChoicesKey(conversationId: conversationId)
        self.branchChoices = defaults.dictionary(forKey: key) as? [String: String] ?? [:]
    }

    isolated deinit {
        branchSyncTask?.cancel()
        branchSyncTask = nil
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
        let didRefresh = await refreshFromNetwork()
        await recoverPendingRunIfNeeded(allowStreaming: didRefresh)
    }

    /// 切后台回前台:先以服务端历史对账，再安全地恢复仍未完成的同键 run。
    func handleBecameActive() async {
        let wasInactive = !appIsActive
        appIsActive = true
        if wasInactive { cancelInFlightRunForRecovery() }
        let didRefresh = await refreshFromNetwork()
        await recoverPendingRunIfNeeded(allowStreaming: didRefresh)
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
        let didRefresh = await refreshFromNetwork()
        await recoverPendingRunIfNeeded(allowStreaming: didRefresh)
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
        let owner = currentOwnerUserId
        let generation = historyGeneration
        defer {
            if historyGeneration == generation {
                isLoadingEarlier = false
            }
        }
        do {
            let page = try await transport.listMessages(
                conversationId: conversationId,
                cursor: earlierCursor,
                limit: Self.historyPageSize,
                order: .desc
            )
            guard currentOwnerUserId == owner, historyGeneration == generation else { return }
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
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard currentOwnerUserId == owner, historyGeneration == generation else { return }
            onSessionExpired()
        } catch {
            guard currentOwnerUserId == owner, historyGeneration == generation else { return }
            toast = BBToastMessage("更早的消息没拉下来，稍后再试", isError: true)
        }
    }

    struct RefreshedWindowMergeResult {
        let messages: [ChatMessage]
        let preservedOlderCount: Int
        let serverMessageStatusById: [String: String]
    }

    /// 将最新一页网络历史与本地已翻页的更早消息进行非破坏性合并：
    /// - 仅当 `preserveLoadedOlderPages == true` 且新旧窗口存在重叠消息 ID 时，才保留严格早于窗口边界的已加载历史
    /// - 若新旧窗口无重叠（例如离线期间新增超过一页消息），整窗重置为最新页并重建游标，防止中间消息永久空洞
    /// - 窗口范围内的编辑/状态变更以服务端为准，窗口内已删除消息被移除
    /// - 空会话或服务端已返回完整历史（`hasMore == false`）时直接整表对账
    static func mergeRefreshedWindow(
        existingMessages: [ChatMessage],
        freshPage: [Components.Schemas.StoredMessageResponse],
        hasMoreBeforePage: Bool,
        didSyncFromNetwork: Bool,
        preserveLoadedOlderPages: Bool = true,
        trackedRunMessages: [ChatMessage],
        previousServerStatuses: [String: String]
    ) -> RefreshedWindowMergeResult {
        let freshAscending = freshPage
            .filter { !($0.status == "cancelled" && $0.textContent.isEmpty) }
            .sorted { ($0.createdAt, $0.id) < ($1.createdAt, $1.id) }
            .map(ChatMessage.init)
        let freshStatusById = Dictionary(
            freshPage.map { ($0.id, $0.status) },
            uniquingKeysWith: { first, _ in first }
        )

        let freshIds = Set(freshPage.map(\.id))
        let hasWindowOverlap = existingMessages.contains { freshIds.contains($0.id) }
        let preservedOlder: [ChatMessage]
        if preserveLoadedOlderPages,
           hasMoreBeforePage,
           didSyncFromNetwork,
           !existingMessages.isEmpty,
           hasWindowOverlap,
           let oldestFresh = freshPage.min(by: { ($0.createdAt, $0.id) < ($1.createdAt, $1.id) }) {
            let boundary = (oldestFresh.createdAt, oldestFresh.id)
            preservedOlder = existingMessages.filter {
                ($0.createdAt, $0.id) < boundary && !freshIds.contains($0.id)
            }
        } else {
            preservedOlder = []
        }

        var merged = preservedOlder + freshAscending
        // Running history can lag the journal. Keep text paired with our
        // saved event cursor until replay or a terminal history row catches up.
        for local in trackedRunMessages {
            let serverStatus = freshStatusById[local.id]
            if serverStatus == nil || serverStatus == "running" {
                merged.removeAll { $0.id == local.id }
                merged.append(local)
            }
        }
        merged.sort { ($0.createdAt, $0.id) < ($1.createdAt, $1.id) }

        var mergedStatuses: [String: String] = [:]
        for old in preservedOlder {
            if let status = previousServerStatuses[old.id] {
                mergedStatuses[old.id] = status
            }
        }
        for (id, status) in freshStatusById {
            mergedStatuses[id] = status
        }

        return RefreshedWindowMergeResult(
            messages: merged,
            preservedOlderCount: preservedOlder.count,
            serverMessageStatusById: mergedStatuses
        )
    }

    /// 网络对账:只拉最新一页(desc)，若已加载更早分页且窗口重叠则非破坏性合并（保留更早页、
    /// 更新窗口内变更、剔除窗口内已删除消息）；首屏/空会话/无重叠/完整单页/导入重置时整窗对账。
    @discardableResult
    private func refreshFromNetwork(
        preservingRun: ActiveRun? = nil,
        preserveLoadedOlderPages: Bool = true
    ) async -> Bool {
        historyGeneration &+= 1
        isLoadingEarlier = false
        let generation = historyGeneration
        let owner = currentOwnerUserId
        do {
            let page = try await transport.listMessages(
                conversationId: conversationId,
                cursor: nil,
                limit: Self.historyPageSize,
                order: .desc
            )
            guard currentOwnerUserId == owner, historyGeneration == generation else { return false }
            let fresh = page.messages
            let previousMessages = messages
            let previousStatuses = serverMessageStatusById
            // 已读总数追踪:截断状态下按"这次新出现在尾部的消息数"累加
            // (重试复用同一 id,不会被重复计数)。
            let newlySeenCount: Int
            if didSyncFromNetwork, page.hasMore {
                let known = Set(previousMessages.map(\.id))
                newlySeenCount = fresh.filter { !known.contains($0.id) }.count
            } else {
                newlySeenCount = 0
            }
            let trackedRun = activeRun ?? preservingRun
            let localRunMessages = trackedRun.map { run in
                previousMessages.filter { $0.id == run.userMessageId || $0.id == run.assistantMessageId }
            } ?? []
            let merged = Self.mergeRefreshedWindow(
                existingMessages: previousMessages,
                freshPage: fresh,
                hasMoreBeforePage: page.hasMore,
                didSyncFromNetwork: didSyncFromNetwork,
                preserveLoadedOlderPages: preserveLoadedOlderPages,
                trackedRunMessages: localRunMessages,
                previousServerStatuses: previousStatuses
            )
            messages = merged.messages
            serverMessageStatusById = merged.serverMessageStatusById
            // 分支头以服务端为准(可能为 null = 空会话);乐观期不会走到这里
            // (刷新仅发生在空闲/收尾,见 loadEarlierIfNeeded 注释)。
            headId = trackedRun.flatMap { run in
                messages.contains(where: { $0.id == run.assistantMessageId }) ? run.assistantMessageId : run.userMessageId
            } ?? page.headId
            if merged.preservedOlderCount == 0 {
                earlierCursor = page.nextCursor
                historyHasMore = page.hasMore
            }
            didSyncFromNetwork = true
            if !historyHasMore {
                serverMessageCount = messages.count
            } else if let currentServerMessageCount = serverMessageCount, newlySeenCount > 0 {
                serverMessageCount = currentServerMessageCount + newlySeenCount
            }
            writeCache(page.messages)
            phase = .loaded
            isShowingStaleCache = false
            return true
        } catch APIError.unauthenticated {
            guard currentOwnerUserId == owner, historyGeneration == generation else { return false }
            onSessionExpired()
            return false
        } catch {
            guard currentOwnerUserId == owner, historyGeneration == generation else { return false }
            if messages.isEmpty { loadFromCache() }
            isShowingStaleCache = !messages.isEmpty
            phase = messages.isEmpty ? .failed : .loaded
            return false
        }
    }

    // MARK: - 发送与排队

    private var canStartNewSend: Bool {
        streamPhase == .idle
            && !isReconcilingRun
            && activeRun?.recoveryState != .pending
            && activeRun?.recoveryState != .recovering
    }

    private var shouldEnqueueSend: Bool {
        isPreparingSend || !canStartNewSend
    }

    /// 发送文本 / 图片。流式中调用进入队列(P4 排队语义)；若队列已有待发消息则追加到队尾并按 FIFO 排空。
    func send(text: String, image: PendingImage? = nil) {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty || image != nil else { return }
        guard activeRun?.ownerUserId == nil || activeRun?.ownerUserId == currentOwnerUserId else {
            recoveryFailureReason = "账号已切换，请重新打开对话"
            return
        }
        if shouldEnqueueSend {
            queue.append(QueuedMessage(id: UUID().uuidString.lowercased(), text: trimmed, image: image))
            return
        }
        if !queue.isEmpty {
            queue.append(QueuedMessage(id: UUID().uuidString.lowercased(), text: trimmed, image: image))
            isPreparingSend = true
            streamTask = Task { await self.drainQueueFromSend() }
            return
        }
        isPreparingSend = true
        streamTask = Task { await self.performSend(text: trimmed, image: image) }
    }

    /// 发送贴纸(三期):点选即发,不动输入栏草稿;流式中进队列(同 P4 语义)，队列非空时保持 FIFO。
    func send(stickerMediaId: String) {
        guard activeRun?.ownerUserId == nil || activeRun?.ownerUserId == currentOwnerUserId else {
            recoveryFailureReason = "账号已切换，请重新打开对话"
            return
        }
        if shouldEnqueueSend {
            queue.append(QueuedMessage(id: UUID().uuidString.lowercased(), text: "", image: nil, stickerMediaId: stickerMediaId))
            return
        }
        if !queue.isEmpty {
            queue.append(QueuedMessage(id: UUID().uuidString.lowercased(), text: "", image: nil, stickerMediaId: stickerMediaId))
            isPreparingSend = true
            streamTask = Task { await self.drainQueueFromSend() }
            return
        }
        isPreparingSend = true
        streamTask = Task { await self.performSend(text: "", image: nil, stickerMediaId: stickerMediaId) }
    }

    /// 点排队气泡取消。
    func cancelQueued(_ queued: QueuedMessage) {
        queue.removeAll { $0.id == queued.id }
    }

    /// 主动停止正在生成的 TA 回复（调用服务端 cancel_run，半截保留内容、空态撤回占位）。
    func stopStreaming() async {
        guard isStreaming, !isCancelling,
              let run = activeRun,
              currentOwnerUserId == run.ownerUserId else { return }
        let generation = streamGeneration
        isCancelling = true
        defer {
            if streamGeneration == generation || !isStreaming {
                isCancelling = false
            }
        }
        do {
            let status: String
            do {
                status = try await transport.cancelRun(
                    conversationId: conversationId,
                    assistantMessageId: run.assistantMessageId
                )
            } catch APIError.http(statusCode: 404, code: _, message: _, retryable: _)
                where isCurrentRun(run, generation: generation) && run.progress.lastEventId == 0 {
                // 刚发送瞬间可能尚未写入 chat_run_records，短暂等待后重查一次。
                try? await Task.sleep(for: .milliseconds(250))
                guard isCurrentRun(run, generation: generation), isStreaming else { return }
                status = try await transport.cancelRun(
                    conversationId: conversationId,
                    assistantMessageId: run.assistantMessageId
                )
            }
            guard isCurrentRun(run, generation: generation) else { return }
            if status == "cancel_requested" {
                if streamPhase == .reconnecting {
                    await reconcileCancelledRun(run, generation: generation)
                } else {
                    scheduleCancelFallback(for: run, generation: generation)
                }
            } else {
                // 服务端已落终态：给正在收尾的 SSE 短暂时间自然抵达 done，否则直接对账收口。
                try? await Task.sleep(for: .milliseconds(150))
                guard isCurrentRun(run, generation: generation), isStreaming else { return }
                await reconcileCancelledRun(run, generation: generation)
            }
        } catch APIError.http(statusCode: 404, code: _, message: _, retryable: _) {
            guard isCurrentRun(run, generation: generation) else { return }
            await reconcileCancelledRun(run, generation: generation)
        } catch APIError.unauthenticated {
            guard isCurrentRun(run, generation: generation) else { return }
            onSessionExpired()
        } catch {
            guard isCurrentRun(run, generation: generation) else { return }
            toast = BBToastMessage("暂时没能停止回复，请稍后再试", isError: true)
        }
    }

    private func scheduleCancelFallback(for run: ActiveRun, generation: Int) {
        cancelFallbackTask?.cancel()
        let delay = cancelFallbackDelay
        cancelFallbackTask = Task { [weak self] in
            do { try await Task.sleep(for: delay) } catch { return }
            guard let self else { return }
            // 先清掉自身句柄，避免 reconcileCancelledRun 取消当前任务导致后续 listMessages 抛 CancellationError。
            self.cancelFallbackTask = nil
            guard self.isCurrentRun(run, generation: generation), self.isStreaming else { return }
            await self.reconcileCancelledRun(run, generation: generation)
        }
    }

    private func reconcileCancelledRun(_ run: ActiveRun, generation: Int) async {
        guard isCurrentRun(run, generation: generation) else { return }
        var cancelledRun = activeRun ?? run
        cancelFallbackTask?.cancel()
        cancelFallbackTask = nil
        pendingRecoveryTask?.cancel()
        pendingRecoveryTask = nil
        checkpointTask?.cancel()
        checkpointTask = nil
        streamGeneration &+= 1
        let reconcileGeneration = streamGeneration
        streamTask?.cancel()
        streamTask = nil
        isCancelling = false
        streamPhase = .idle
        onStreamingChange(false)

        let hadPartialText = !cancelledRun.progress.text.isEmpty
        if !hadPartialText {
            removeLocal(id: cancelledRun.assistantMessageId)
            headId = cancelledRun.userMessageId
        } else {
            cancelledRun.progress.terminalStatus = "cancelled"
            applyProgress(cancelledRun)
        }
        lastModelError = nil
        recoveryFailureReason = nil
        streamingAssistantId = nil
        failedRunPayload = nil
        // 在 await 网络刷新前先移除持久化记录并清空 activeRun，防止刷新途中切后台/断网触发
        // cancelInFlightRunForRecovery 时把已取消的 run 重新落盘、复活空占位或困死后续发送。
        removePendingRun(for: cancelledRun)
        activeRun = nil

        isReconcilingRun = true
        let didReconcile = await refreshFromNetwork(preservingRun: cancelledRun)
        isReconcilingRun = false

        guard currentOwnerUserId == cancelledRun.ownerUserId else {
            discardStaleRunIfAccountChanged(cancelledRun)
            return
        }
        guard streamGeneration == reconcileGeneration else {
            if activeRun?.idempotencyKey == cancelledRun.idempotencyKey {
                activeRun = nil
            }
            return
        }

        if didReconcile {
            if !hadPartialText && !messages.contains(where: { $0.id == cancelledRun.assistantMessageId }) {
                toast = BBToastMessage("已停止回复")
            }
            await drainQueueIfNeeded()
        } else {
            toast = BBToastMessage("已停止回复，最新记录暂未同步，稍后再试", isError: true)
        }
    }

    private func drainQueueIfNeeded() async {
        guard !isPreparingSend,
              canStartNewSend,
              !queue.isEmpty else { return }
        let next = queue.removeFirst()
        await performSend(text: next.text, image: next.image, stickerMediaId: next.stickerMediaId)
    }

    private func drainQueueFromSend() async {
        guard canStartNewSend,
              !queue.isEmpty else {
            isPreparingSend = false
            return
        }
        let next = queue.removeFirst()
        await performSend(text: next.text, image: next.image, stickerMediaId: next.stickerMediaId)
    }

    private func performSend(text: String, image: PendingImage?, stickerMediaId: String? = nil) async {
        isPreparingSend = true
        defer { isPreparingSend = false }
        guard let owner = currentOwnerUserId else {
            toast = BBToastMessage("账号信息尚未就绪，暂时不能发送", isError: true)
            return
        }
        var parts: [Components.Schemas.MessagePart] = []
        var localImageData: Data?
        if let image {
            do {
                let asset = try await transport.uploadFile(data: image.data, filename: image.filename)
                guard currentOwnerUserId == owner else { return }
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
                guard currentOwnerUserId == owner else { return }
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
            if didStart { lastModelError = nil }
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
                userMessageId: run.userMessageId,
                assistantMessageId: UUID().uuidString.lowercased(),
                idempotencyKey: IdempotencyKey.make(),
                optimisticText: nil,
                optimisticImageData: nil,
                existingUserMessage: true
            )
            if didStart { lastModelError = nil }
            return
        }
        // Transport recovery continues the original run and its saved cursor.
        streamPhase = .reconnecting
        recoveryFailureReason = nil
        onStreamingChange(true)
        beginStreaming(run)
    }

    func retryReply(to message: ChatMessage) {
        guard streamPhase == .idle || streamPhase == .failed else { return }
        if activeRun?.assistantMessageId == message.id {
            retryFailed()
            return
        }
        guard let parent = messages.first(where: { $0.id == message.parentId && $0.isMine }) else {
            toast = BBToastMessage("请先加载这条回复对应的原消息", isError: true)
            return
        }
        _ = startRun(
            parts: parent.wireParts, parentId: parent.parentId,
            userMessageId: parent.id, assistantMessageId: UUID().uuidString.lowercased(),
            idempotencyKey: IdempotencyKey.make(), optimisticText: nil,
            optimisticImageData: nil, existingUserMessage: true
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
        if let previous = activeRun, previous.progress.terminalStatus != nil,
           previous.userMessageId != run.userMessageId { removePendingRun(for: previous) }
        headId = userMessageId
        branchChoices[ChatTree.anchorKey(forParentId: parentId)] = userMessageId
        persistBranchChoices()
        activeRun = run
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
        checkpointTask?.cancel()
        checkpointTask = nil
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
                try handle(event: event, for: run, generation: generation)
                if event.isTerminal { break }
            }
            guard activeRun?.progress.terminalStatus != nil else {
                throw APIError.transport("SSE 流在已确认的终态之前结束")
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
                streamPhase = .reconnecting
                markRunFailed(run, state: .recovering, reason: "服务器仍在处理中，正在恢复", generation: generation)
                scheduleInProgressRecovery(run, generation: generation)
                return
            }
            // 重放预算耗尽 / 硬错误:横幅"连接失败,点这里重试",我的气泡红点。
            streamPhase = .failed
            if activeRun?.progress.lastEventId == 0 {
                updateLocal(id: run.userMessageId) { $0.status = .failed }
            }
            updateLocal(id: run.assistantMessageId) { $0.status = .incomplete }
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

    private func handle(event: RunEvent, for expectedRun: ActiveRun, generation: Int) throws {
        guard isCurrentRun(expectedRun, generation: generation), var run = activeRun else { return }
        guard let eventId = event.eventId, eventId > 0 else {
            throw APIError.decoding("聊天事件缺少有效序号")
        }
        guard eventId > run.progress.lastEventId else { return }
        if ["message_start", "content_chunk", "error", "done"].contains(event.type) {
            guard event.data?["message_id"]?.stringValue == run.assistantMessageId else {
                throw APIError.decoding("聊天事件所属消息不一致")
            }
        }
        switch event.type {
        case "message_start":
            streamPhase = .streaming
            streamingAssistantId = run.assistantMessageId
            ensureAssistant(for: run, status: .running)
            updateLocal(id: run.userMessageId) { $0.status = .complete }
            headId = run.assistantMessageId
            branchChoices[ChatTree.anchorKey(forParentId: run.userMessageId)] = run.assistantMessageId
            persistBranchChoices()
        case "thinking_chunk":
            if let messageId = event.data?["message_id"]?.stringValue, messageId != run.assistantMessageId {
                throw APIError.decoding("聊天思考事件所属消息不一致")
            }
            if let chunk = event.data?["content"]?.stringValue ?? event.data?["text"]?.stringValue, !chunk.isEmpty {
                run.progress.reasoning = (run.progress.reasoning ?? "") + chunk
                ensureAssistant(for: run, status: .running)
                updateLocal(id: run.assistantMessageId) {
                    $0.reasoning = run.progress.reasoning
                    $0.status = .running
                }
                streamingAssistantId = run.assistantMessageId
                headId = run.assistantMessageId
            }
        case "content_chunk":
            guard let content = event.data?["content"]?.stringValue else {
                throw APIError.decoding("聊天正文事件缺少文本")
            }
            run.progress.text += content
            ensureAssistant(for: run, status: .running)
            let displayed = messages.first(where: { $0.id == run.assistantMessageId })?.text ?? ""
            if run.progress.text.utf8.starts(with: displayed.utf8) {
                updateLocal(id: run.assistantMessageId) { $0.text = run.progress.text; $0.status = .running }
            } else if !displayed.utf8.starts(with: run.progress.text.utf8) {
                throw APIError.decoding("恢复正文与已显示内容不一致")
            }
            streamingAssistantId = run.assistantMessageId
            headId = run.assistantMessageId
        case "memory_recall":
            if event.data?["status"]?.stringValue == "completed", let count = event.data?["result_count"]?.intValue {
                run.progress.recallCount = count
            }
        case "prompt_inspect":
            let modelInfo = event.data?["model_info"]
            run.progress.promptInspect = PromptInspectSummary(
                provider: modelInfo?["provider"]?.stringValue,
                model: modelInfo?["model"]?.stringValue,
                baseURL: modelInfo?["base_url"]?.stringValue,
                totalTokenEstimate: event.data?["total_token_estimate"]?.intValue
            )
        case "token_usage":
            run.progress.promptTokens = event.data?["prompt_tokens"]?.intValue
            run.progress.completionTokens = event.data?["completion_tokens"]?.intValue
            run.progress.usageStatus = event.data?["status"]?.stringValue
        case "error":
            guard let error = event.data?["error"]?.stringValue else {
                throw APIError.decoding("聊天错误事件缺少说明")
            }
            run.progress.error = error
        case "done":
            guard let status = event.data?["status"]?.stringValue,
                  ["complete", "error", "incomplete", "cancelled"].contains(status),
                  let reason = event.data?["finishReason"]?.stringValue, !reason.isEmpty,
                  !(status == "complete" && run.progress.error != nil) else {
                throw APIError.decoding("聊天结束事件缺少终态")
            }
            if let displayed = messages.first(where: { $0.id == run.assistantMessageId })?.text,
               displayed != run.progress.text {
                throw APIError.decoding("终态正文与已显示内容不一致")
            }
            run.progress.terminalStatus = status
            run.progress.finishReason = reason
        default:
            break
        }
        run.progress.lastEventId = eventId
        activeRun = run
        scheduleCheckpoint(for: run, generation: generation)
    }

    private func ensureAssistant(for run: ActiveRun, status: ChatMessage.Status) {
        guard !messages.contains(where: { $0.id == run.assistantMessageId }) else { return }
        appendLocal(ChatMessage(
            localId: run.assistantMessageId, parentId: run.userMessageId,
            role: .assistant, text: run.progress.text, reasoning: run.progress.reasoning, status: status
        ))
    }

    private func applyProgress(_ run: ActiveRun) {
        let status = run.progress.terminalStatus.map(ChatMessage.Status.fromServer) ?? .incomplete
        ensureAssistant(for: run, status: status)
        updateLocal(id: run.assistantMessageId) {
            if run.progress.terminalStatus != nil || run.progress.text.utf8.starts(with: $0.text.utf8) {
                $0.text = run.progress.text
            }
            if let reasoning = run.progress.reasoning, !reasoning.isEmpty {
                $0.reasoning = reasoning
            }
            $0.status = status
            $0.errorMessage = run.progress.error
            $0.promptInspect = run.progress.promptInspect
            $0.promptTokens = run.progress.promptTokens
            $0.completionTokens = run.progress.completionTokens
            $0.usageStatus = run.progress.usageStatus
            $0.recallCount = run.progress.recallCount
        }
        if run.progress.recallCount > 0 { recallCountByMessage[run.assistantMessageId] = run.progress.recallCount }
        if let prompt = run.progress.promptTokens, let completion = run.progress.completionTokens {
            tokenUsageByMessage[run.assistantMessageId] = (prompt, completion)
        }
        if let inspect = run.progress.promptInspect { promptInspectByMessage[run.assistantMessageId] = inspect }
    }

    private func terminalError(for progress: ChatRunProgress) -> String? {
        switch progress.terminalStatus {
        case "error": progress.error ?? "回复失败，已保留已收到的内容"
        case "incomplete": progress.error ?? "回复未完成，已保留已收到的内容"
        case "cancelled": "已停止回复"
        default: nil
        }
    }

    private func finalizeRun(for expectedRun: ActiveRun, generation: Int) async {
        guard isCurrentRun(expectedRun, generation: generation), var run = activeRun else {
            discardStaleRunIfAccountChanged(expectedRun)
            return
        }
        cancelFallbackTask?.cancel()
        cancelFallbackTask = nil
        checkpointTask?.cancel()
        checkpointTask = nil
        isCancelling = false
        let isCancelled = run.progress.terminalStatus == "cancelled"
        let isEmptyCancelled = isCancelled && run.progress.text.isEmpty
        let error = isCancelled ? nil : terminalError(for: run.progress)
        run.recoveryState = error == nil ? .recovering : .modelError
        run.failureReason = error
        activeRun = run
        _ = persist(run: run, state: run.recoveryState, failureReason: error)
        updateLocal(id: run.userMessageId) { $0.status = .complete }
        if isEmptyCancelled {
            removeLocal(id: run.assistantMessageId)
            headId = run.userMessageId
        } else {
            applyProgress(run)
        }
        onStreamingChange(false)
        streamPhase = .idle
        if run.progress.terminalStatus == "complete" && error == nil {
            completedStreamCount += 1
        }
        lastModelError = error
        recoveryFailureReason = error
        streamingAssistantId = error == nil ? nil : run.assistantMessageId
        failedRunPayload = nil
        isReconcilingRun = true
        let didReconcile = await refreshFromNetwork()
        let canFinish = currentOwnerUserId == run.ownerUserId && streamGeneration == generation
        if canFinish, didReconcile,
           serverMessageStatusById[run.assistantMessageId] == run.progress.terminalStatus
            || (isEmptyCancelled && serverMessageStatusById[run.assistantMessageId] == nil) {
            removePendingRun(for: run)
        }
        guard canFinish else {
            isReconcilingRun = false
            return
        }
        if isCancelled {
            activeRun = nil
            if isEmptyCancelled {
                toast = BBToastMessage("已停止回复")
            }
            isReconcilingRun = false
            if didReconcile {
                await drainQueueIfNeeded()
            }
        } else if error == nil {
            activeRun = nil
            isReconcilingRun = false
            await drainQueueIfNeeded()
        } else {
            isReconcilingRun = false
        }
    }

    // MARK: - Pending run 恢复

    /// App 启动/回前台/网络恢复时调用。先检查权威历史，再只重放未完成的同一请求。
    private func recoverPendingRunIfNeeded(allowStreaming: Bool = true) async {
        guard streamPhase == .idle, let owner = currentOwnerUserId else { return }
        guard let pending = try? pendingRuns.pendingRuns(ownerUserId: owner, conversationId: conversationId),
              var payload = pending.first else { return }
        if let server = messages.first(where: { $0.id == payload.assistantMessageId }),
           let status = serverMessageStatusById[payload.assistantMessageId],
           ["complete", "error", "incomplete", "cancelled"].contains(status) {
            payload.progress.text = server.text
            payload.progress.reasoning = server.reasoning
            payload.progress.terminalStatus = status
            payload.progress.error = server.errorMessage
            payload.progress.promptInspect = server.promptInspect
            payload.progress.promptTokens = server.promptTokens
            payload.progress.completionTokens = server.completionTokens
            payload.progress.usageStatus = server.usageStatus
            payload.progress.recallCount = server.recallCount ?? 0
            removePendingRun(for: payload)
        }
        var run = ActiveRun(
            ownerUserId: payload.ownerUserId, userMessageId: payload.userMessageId,
            assistantMessageId: payload.assistantMessageId, idempotencyKey: payload.idempotencyKey,
            parentId: payload.parentId, createdAt: payload.createdAt, parts: payload.parts,
            progress: payload.progress, recoveryState: payload.state, failureReason: payload.failureReason
        )
        if !messages.contains(where: { $0.id == run.userMessageId }) {
            var user = ChatMessage(
                localId: run.userMessageId, parentId: run.parentId, role: .user,
                text: run.parts.compactMap(\.textValue).joined(separator: "\n"),
                stickerIds: run.parts.compactMap(\.stickerMediaId),
                status: run.progress.lastEventId > 0 ? .complete : .sending
            )
            user.images = run.parts.compactMap(\.imageReference).map { .init(url: $0.url, mediaId: $0.mediaId) }
            appendLocal(user)
        }
        activeRun = run
        if run.progress.lastEventId > 0 || run.progress.terminalStatus != nil {
            applyProgress(run)
            headId = run.assistantMessageId
            streamingAssistantId = run.assistantMessageId
        } else { headId = run.userMessageId }
        if run.progress.terminalStatus != nil {
            let isCancelled = run.progress.terminalStatus == "cancelled"
            if isCancelled && run.progress.text.isEmpty {
                removeLocal(id: run.assistantMessageId)
                headId = run.userMessageId
            }
            lastModelError = isCancelled ? nil : terminalError(for: run.progress)
            recoveryFailureReason = lastModelError
            if lastModelError == nil {
                activeRun = nil
                streamingAssistantId = nil
            } else {
                run.recoveryState = .modelError
                activeRun = run
            }
            return
        }
        if payload.state == .modelError {
            // Existing snapshots from before durable progress had only an error
            // explanation. Preserve it; a new generation still requires a tap.
            run.progress.terminalStatus = "error"
            run.progress.error = payload.failureReason
            activeRun = run
            applyProgress(run)
            lastModelError = terminalError(for: run.progress)
            streamingAssistantId = run.assistantMessageId
            headId = run.assistantMessageId
            return
        }
        guard payload.state != .needsManualRetry, allowStreaming, appIsActive, networkIsReachable else {
            streamPhase = .failed
            recoveryFailureReason = payload.failureReason ?? "连接中断，已保留收到的内容，请恢复连接后重试"
            return
        }
        run.recoveryState = .recovering
        activeRun = run
        lastModelError = nil
        streamPhase = .reconnecting
        onStreamingChange(true)
        beginStreaming(run)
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
            self.streamPhase = .reconnecting
            self.onStreamingChange(true)
            self.pendingRecoveryTask = nil
            if let current = self.activeRun { self.beginStreaming(current) }
        }
    }

    private func cancelInFlightRunForRecovery() {
        streamGeneration &+= 1
        cancelFallbackTask?.cancel()
        cancelFallbackTask = nil
        pendingRecoveryTask?.cancel()
        pendingRecoveryTask = nil
        streamTask?.cancel()
        streamTask = nil
        checkpointTask?.cancel()
        checkpointTask = nil
        isCancelling = false
        guard let run = activeRun, currentOwnerUserId == run.ownerUserId else { return }
        _ = persist(run: run, state: run.recoveryState, failureReason: run.failureReason)
        applyProgress(run)
        streamPhase = .idle
        onStreamingChange(false)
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
        cancelBranchSync()
        activeRun = nil
        streamPhase = .idle
        streamingAssistantId = nil
        onStreamingChange(false)
    }

    private func isInProgressConflict(_ error: Error) -> Bool {
        guard case let APIError.http(statusCode, code, message, _) = error else { return false }
        return statusCode == 409 && (code == "run_in_progress" || (code == nil && message.lowercased().contains("in progress")))
    }

    private func isNonRetryableConflict(_ error: Error) -> Bool {
        guard case let APIError.http(statusCode, _, _, _) = error else { return false }
        return statusCode == 409 && !isInProgressConflict(error)
    }

    private func failureReason(for error: Error) -> String {
        if let apiError = error as? APIError { return apiError.userFacingMessage }
        return "网络连接异常，请检查网络后重试"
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
            updatedAt: .now,
            progress: run.progress
        ))
    }

    private func removePendingRun(for run: ActiveRun) {
        removePendingRun(ownerUserId: run.ownerUserId, conversationId: conversationId, userMessageId: run.userMessageId)
    }

    private func removePendingRun(for payload: PendingRunPayload) {
        removePendingRun(ownerUserId: payload.ownerUserId, conversationId: payload.conversationId, userMessageId: payload.userMessageId)
    }

    private func removePendingRun(ownerUserId: String, conversationId: String, userMessageId: String) {
        try? pendingRuns.remove(
            ownerUserId: ownerUserId,
            conversationId: conversationId,
            userMessageId: userMessageId
        )
    }

    // Coalesce disk snapshots only; incoming body text is visible immediately.
    // Lifecycle transitions and terminal/error paths synchronously save the latest snapshot.
    private func scheduleCheckpoint(for run: ActiveRun, generation: Int) {
        guard checkpointTask == nil else { return }
        checkpointTask = Task { [weak self] in
            do { try await Task.sleep(for: .milliseconds(100)) } catch { return }
            guard let self, self.isCurrentRun(run, generation: generation), let current = self.activeRun else { return }
            self.checkpointTask = nil
            _ = self.persist(run: current, state: current.recoveryState, failureReason: current.failureReason)
        }
    }

    // MARK: - 分支(F7)

    private func cancelBranchSync() {
        branchSyncGeneration &+= 1
        branchSyncTask?.cancel()
        branchSyncTask = nil
    }

    /// 左右滑动 / 点 ‹ › 静默切换分支;记住选择并同步后端分支头。
    func switchBranch(of message: ChatMessage, delta: Int) {
        guard !isStreaming, !isReconcilingRun, !isPreparingSend else { return }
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
        let previousTask = branchSyncTask
        previousTask?.cancel()
        branchSyncGeneration &+= 1
        let generation = branchSyncGeneration
        let owner = currentOwnerUserId
        let conversationId = self.conversationId
        branchSyncTask = Task { [weak self] in
            await previousTask?.value
            guard let self,
                  !Task.isCancelled,
                  self.branchSyncGeneration == generation,
                  self.currentOwnerUserId == owner else { return }
            defer {
                if self.branchSyncGeneration == generation {
                    self.branchSyncTask = nil
                }
            }
            do {
                try await self.transport.updateBranchHead(conversationId: conversationId, messageId: newLeaf)
            } catch is CancellationError {
                return
            } catch APIError.unauthenticated {
                guard self.branchSyncGeneration == generation, self.currentOwnerUserId == owner else { return }
                self.onSessionExpired()
            } catch {
                guard !Task.isCancelled,
                      self.branchSyncGeneration == generation,
                      self.currentOwnerUserId == owner else { return }
                self.toast = BBToastMessage("没切换成功，稍后再试", isError: true)
            }
        }
    }

    // MARK: - 长按操作

    /// 编辑并重新生成(分支的主要生产者,F7):就地 patch 我的消息(保留原图与贴纸),
    /// 再以同一 user_message_id 起 run,长出新的 TA 兄弟回复。
    func editAndRegenerate(_ message: ChatMessage, newText: String) async {
        let trimmed = newText.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty, streamPhase == .idle else { return }
        var edited = message
        edited.text = trimmed
        let parts = edited.wireParts
        guard !parts.isEmpty else { return }
        cancelBranchSync()
        do {
            _ = try await transport.editMessage(conversationId: conversationId, messageId: message.id, parts: parts)
            try await transport.updateBranchHead(conversationId: conversationId, messageId: message.id)
            updateLocal(id: message.id) { $0.text = trimmed }
            _ = startRun(
                parts: parts,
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
            toast = BBToastMessage("没改成，稍后再试", isError: true)
        }
    }

    /// 重新生成 TA 的回复:定位对应的原用户消息并将分支头移至此处,长出新的 TA 兄弟回复。
    func regenerate(assistantMessage: ChatMessage) async {
        guard !assistantMessage.isMine,
              !isStreaming,
              !isReconcilingRun,
              !isPreparingSend,
              streamPhase == .idle else { return }
        guard let parent = messages.first(where: { $0.id == assistantMessage.parentId && $0.isMine }) else {
            toast = BBToastMessage("请先加载这条回复对应的原消息", isError: true)
            return
        }
        let parts = parent.wireParts
        guard !parts.isEmpty else { return }
        cancelBranchSync()
        do {
            try await transport.updateBranchHead(conversationId: conversationId, messageId: parent.id)
            _ = startRun(
                parts: parts,
                parentId: parent.parentId,
                userMessageId: parent.id,
                assistantMessageId: UUID().uuidString.lowercased(),
                idempotencyKey: IdempotencyKey.make(),
                optimisticText: nil,
                optimisticImageData: nil,
                existingUserMessage: true
            )
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            toast = BBToastMessage("没重新生成成功，稍后再试", isError: true)
        }
    }

    /// 从这里重新聊:复制我的消息为新兄弟(幂等 upsert),再以其起 run。
    func reopenBranch(from message: ChatMessage) async {
        guard streamPhase == .idle else { return }
        let parts = message.wireParts
        guard !parts.isEmpty else { return }
        cancelBranchSync()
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
            let started = startRun(
                parts: parts,
                parentId: message.parentId,
                userMessageId: newUserId,
                assistantMessageId: UUID().uuidString.lowercased(),
                idempotencyKey: IdempotencyKey.make(),
                optimisticText: message.text,
                optimisticImageData: nil,
                optimisticStickerIds: message.stickerIds
            )
            if started, !message.images.isEmpty {
                updateLocal(id: newUserId) { $0.images = message.images }
            }
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            toast = BBToastMessage("没重新生成成功，稍后再试", isError: true)
        }
    }

    /// 删除消息(单条;子消息由后端改挂到其父)。删除即生效,toast 反馈(P10)。
    func delete(_ message: ChatMessage) async {
        cancelBranchSync()
        if message.status == .failed,
           let run = activeRun,
           run.userMessageId == message.id,
           failedRunPayload != nil {
            removeLocal(id: message.id)
            activeRun = nil
            failedRunPayload = nil
            recoveryFailureReason = nil
            streamPhase = .idle
            toast = BBToastMessage("已删除")
            return
        }
        do {
            try await transport.deleteMessage(conversationId: conversationId, messageId: message.id)
            clearActiveRunIfMatching(messageId: message.id)
            await refreshFromNetwork()
            toast = BBToastMessage("已删除")
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch APIError.http(statusCode: 404, code: _, message: _, retryable: _) where message.status == .failed {
            clearActiveRunIfMatching(messageId: message.id)
            removeLocal(id: message.id)
            toast = BBToastMessage("已删除")
        } catch {
            toast = BBToastMessage("没删掉，稍后再试", isError: true)
        }
    }

    /// 删除指定消息及其之后的所有下游消息（截断分支/回滚上下文）。
    func deleteFrom(_ message: ChatMessage) async {
        guard !isStreaming, !isReconcilingRun, !isPreparingSend else { return }
        cancelBranchSync()
        do {
            let deletedCount = try await transport.deleteMessagesFrom(conversationId: conversationId, messageId: message.id)
            clearActiveRunIfMatching(messageId: message.id)
            await refreshFromNetwork()
            toast = BBToastMessage(deletedCount > 1 ? "已删除 \(deletedCount) 条消息" : "已删除")
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            toast = BBToastMessage("没删掉，稍后再试", isError: true)
        }
    }

    /// 导入聊天记录后强制整窗重置并重建分页游标，确保新导入的更早历史立即可翻页读取。
    func reloadAfterImport() async {
        await refreshFromNetwork(preserveLoadedOlderPages: false)
    }

    // MARK: - 搜索 / 珍藏 / 仅修正文本 (Gen 16)

    func searchMessages(
        q: String,
        limit: Int32 = 30
    ) async throws -> Components.Schemas.ConversationMessageSearchResponse {
        try await transport.searchConversationMessages(
            conversationId: conversationId,
            q: q,
            limit: limit
        )
    }

    /// Bounded pagination helper: loads earlier history pages until `messageId` is reachable on `activePath`.
    func ensureMessageLoaded(messageId: String, maxPages: Int = 20) async -> Bool {
        if activePath.contains(where: { $0.id == messageId }) {
            visibleCount = max(visibleCount, activePath.count)
            return true
        }
        guard maxPages > 0 else { return false }
        for _ in 0 ..< maxPages {
            if visibleCount < activePath.count {
                visibleCount = activePath.count
                if activePath.contains(where: { $0.id == messageId }) {
                    return true
                }
            }
            guard historyHasMore, let previousCursor = earlierCursor else { break }
            let previousCount = messages.count
            await loadEarlierIfNeeded()
            if activePath.contains(where: { $0.id == messageId }) {
                visibleCount = max(visibleCount, activePath.count)
                return true
            }
            if earlierCursor == previousCursor && messages.count == previousCount {
                break
            }
        }
        return false
    }

    /// 乐观切换珍藏状态；请求失败或登录失效时立即回滚。
    func toggleBookmark(_ message: ChatMessage) async {
        switch message.status {
        case .sending, .running, .failed:
            return
        case .complete, .error, .incomplete, .cancelled, .unknown:
            break
        }
        let previous = message.bookmarked
        let target = !previous
        let generation = bookmarkGenerations[message.id, default: 0] &+ 1
        bookmarkGenerations[message.id] = generation
        updateLocal(id: message.id) { $0.bookmarked = target }
        do {
            let updated = try await transport.setMessageBookmark(
                conversationId: conversationId,
                messageId: message.id,
                bookmarked: target
            )
            guard bookmarkGenerations[message.id] == generation else { return }
            updateLocal(id: message.id) { $0.bookmarked = updated.isBookmarked }
            toast = BBToastMessage(updated.isBookmarked ? "已珍藏" : "已取消珍藏")
        } catch APIError.unauthenticated {
            guard bookmarkGenerations[message.id] == generation else { return }
            updateLocal(id: message.id) { $0.bookmarked = previous }
            onSessionExpired()
        } catch {
            guard bookmarkGenerations[message.id] == generation else { return }
            updateLocal(id: message.id) { $0.bookmarked = previous }
            toast = BBToastMessage("操作没成功，稍后再试", isError: true)
        }
    }

    func loadBookmarks(limit: Int32 = 50) async throws -> [ChatMessage] {
        let response = try await transport.listBookmarkedMessages(
            conversationId: conversationId,
            limit: limit
        )
        return response.items.map(ChatMessage.init)
    }

    @discardableResult
    func removeBookmark(messageId: String) async -> Bool {
        let previous = messages.first(where: { $0.id == messageId })?.bookmarked
        let generation = bookmarkGenerations[messageId, default: 0] &+ 1
        bookmarkGenerations[messageId] = generation
        if previous != nil {
            updateLocal(id: messageId) { $0.bookmarked = false }
        }
        do {
            let updated = try await transport.setMessageBookmark(
                conversationId: conversationId,
                messageId: messageId,
                bookmarked: false
            )
            guard bookmarkGenerations[messageId] == generation else { return true }
            if previous != nil {
                updateLocal(id: messageId) { $0.bookmarked = updated.isBookmarked }
            }
            toast = BBToastMessage("已取消珍藏")
            return true
        } catch APIError.unauthenticated {
            guard bookmarkGenerations[messageId] == generation else { return false }
            if let previous { updateLocal(id: messageId) { $0.bookmarked = previous } }
            onSessionExpired()
            return false
        } catch {
            guard bookmarkGenerations[messageId] == generation else { return false }
            if let previous { updateLocal(id: messageId) { $0.bookmarked = previous } }
            toast = BBToastMessage("操作没成功，稍后再试", isError: true)
            return false
        }
    }

    /// 仅修正单条消息文本（用户与助手均适用），不移动分支头、不触发重生成。
    func editMessageInPlace(_ message: ChatMessage, newText: String) async {
        let trimmed = newText.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty,
              trimmed != message.text.trimmingCharacters(in: .whitespacesAndNewlines),
              streamPhase == .idle else { return }
        let parts = message.inPlaceEditParts(newText: trimmed)
        guard !parts.isEmpty else { return }
        do {
            let updated = try await transport.editMessage(
                conversationId: conversationId,
                messageId: message.id,
                parts: parts
            )
            updateLocal(id: message.id) {
                $0.text = updated.textContent
                $0.bookmarked = updated.isBookmarked
            }
            toast = BBToastMessage("已修正文本")
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            toast = BBToastMessage("没改成，稍后再试", isError: true)
        }
    }

    private func clearActiveRunIfMatching(messageId: String) {
        guard let run = activeRun,
              run.userMessageId == messageId || run.assistantMessageId == messageId else { return }
        removePendingRun(for: run)
        activeRun = nil
        failedRunPayload = nil
        lastModelError = nil
        recoveryFailureReason = nil
        streamingAssistantId = nil
        if streamPhase == .failed {
            streamPhase = .idle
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
        guard let cache,
              let cached = try? cache.loadMessages(conversationId: conversationId),
              !cached.isEmpty else { return }
        messages = cached.map(ChatMessage.init(cached:)).sorted { ($0.createdAt, $0.id) < ($1.createdAt, $1.id) }
        headId = messages.last?.id
        // 缓存只有一页窗口,是否有更早历史未知:乐观假设有,等首次网络刷新校准
        // (earlierCursor 此时为 nil,loadEarlierIfNeeded 会等刷新回来再拉)。
        historyHasMore = true
        phase = .loaded
    }

    private func writeCache(_ responses: [Components.Schemas.StoredMessageResponse]) {
        guard let cache else { return }
        try? cache.replaceMessages(responses, conversationId: conversationId)
    }

    // MARK: - 分支选择持久化

    static func branchChoicesKey(conversationId: String) -> String {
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
        if case let .number(value) = self { return Int(exactly: value) }
        return nil
    }

    subscript(key: String) -> JSONValue? {
        guard case let .object(object) = self else { return nil }
        return object[key]
    }
}
