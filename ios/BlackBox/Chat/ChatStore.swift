import Foundation
import SwiftData
import UIKit
import Networking
import Persistence
import DesignSystem

/// P4 聊天页数据层:历史(cursor 分页拉全量 + SwiftData 缓存)、
/// 流式状态机、排队发送、分支切换、编辑/删除/重开分支。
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
    }

    /// 一次在飞 run 的上下文(手动重试时复用)。
    private struct ActiveRun {
        let userMessageId: String
        let assistantMessageId: String
        let idempotencyKey: String
        let parentId: String?
        var parts: [Components.Schemas.MessagePart] = []
        var fullText = ""
        var recallCount = 0
        var promptInspect: PromptInspectSummary?
        var tokenUsage: (prompt: Int, completion: Int)?
        /// 模型 / 上游 error 事件内容;nil 表示尚未收到。
        var modelError: String?
    }

    private let client: BlackBoxClient
    private let container: ModelContainer?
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

    private var activeRun: ActiveRun?
    private var revealTask: Task<Void, Never>?
    /// 在飞的 consume 任务。刻意不随 store 释放而取消:切回列表页流式仍继续
    /// (列表呼吸圆点同步亮着),这与 F8"切后台恢复自动续上"同向。
    private var streamTask: Task<Void, Never>?

    init(
        client: BlackBoxClient,
        container: ModelContainer?,
        conversationId: String,
        defaults: UserDefaults = .standard,
        onSessionExpired: @escaping () -> Void,
        onStreamingChange: @escaping (Bool) -> Void = { _ in }
    ) {
        self.client = client
        self.container = container
        self.conversationId = conversationId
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
        visibleCount < activePath.count
    }

    var isStreaming: Bool {
        streamPhase == .awaitingReply || streamPhase == .streaming || streamPhase == .reconnecting
    }

    var totalMessageCount: Int { messages.count }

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
        await refreshFromNetwork()
    }

    /// 切后台回前台:空闲时静默刷新一次(断线中的流由 RunStreamer 自动重放)。
    func handleBecameActive() async {
        guard streamPhase == .idle else { return }
        await refreshFromNetwork()
    }

    /// 向上滚动到顶:从内存窗口揭示更早的 60 条。
    /// (契约的消息 cursor 是升序向前的,不支持"从最新向回翻";
    /// 首载已循环拉完全部页,这里做的是展示窗口前移。)
    func revealEarlierIfNeeded() {
        guard hasMoreAbove else { return }
        visibleCount += 60
    }

    private func refreshFromNetwork() async {
        do {
            var all: [Components.Schemas.StoredMessageResponse] = []
            var cursor: String?
            var head: String?
            // cursor 分页升序拉全量(封顶 10 页防御)。
            for _ in 0 ..< 10 {
                let page = try await client.listMessages(conversationId: conversationId, cursor: cursor, limit: 50)
                all.append(contentsOf: page.messages)
                head = page.headId ?? head
                guard page.hasMore, let next = page.nextCursor else { break }
                cursor = next
            }
            // 后端取消的 assistant 占位(error 后 cleanup)不进消息树,避免污染分支组。
            messages = all
                .filter { !($0.status == "cancelled" && $0.textContent.isEmpty) }
                .map(ChatMessage.init)
            headId = head
            writeCache(all)
            phase = .loaded
            isShowingStaleCache = false
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            if messages.isEmpty { loadFromCache() }
            isShowingStaleCache = !messages.isEmpty
            phase = messages.isEmpty ? .failed : .loaded
        }
    }

    // MARK: - 发送与排队

    /// 发送文本 / 图片。流式中调用进入队列(P4 排队语义)。
    func send(text: String, image: PendingImage? = nil) {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty || image != nil else { return }
        if streamPhase != .idle {
            queue.append(QueuedMessage(id: UUID().uuidString.lowercased(), text: trimmed, image: image))
            return
        }
        streamTask = Task { await self.performSend(text: trimmed, image: image) }
    }

    /// 点排队气泡取消。
    func cancelQueued(_ queued: QueuedMessage) {
        queue.removeAll { $0.id == queued.id }
    }

    private func performSend(text: String, image: PendingImage?) async {
        var parts: [Components.Schemas.MessagePart] = []
        var localImageData: Data?
        if let image {
            do {
                let asset = try await client.uploadFile(data: image.data, filename: image.filename)
                parts.append(.image(
                    mediaId: asset.id,
                    displayURL: client.mediaURL(forMediaId: asset.id),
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
                    userMessageId: failedId,
                    assistantMessageId: UUID().uuidString.lowercased(),
                    idempotencyKey: IdempotencyKey.make(),
                    parentId: activePath.last?.id
                )
                failedRunPayload = (text: text, image: image)
                streamPhase = .failed
                return
            }
        }
        if !text.isEmpty { parts.append(.text(text)) }
        startRun(
            parts: parts,
            parentId: activePath.last?.id,
            userMessageId: UUID().uuidString.lowercased(),
            assistantMessageId: UUID().uuidString.lowercased(),
            idempotencyKey: IdempotencyKey.make(),
            optimisticText: text,
            optimisticImageData: localImageData
        )
    }

    /// 发送失败 / 断线重试:复用同一组消息 id 与幂等键(安全重放)。
    /// 模型错误重试(error 事件后):换新幂等键与 assistant id —— 服务端存的
    /// 是失败转录,同 key 只会重放失败。
    func retryFailed() {
        // 模型/上游错误:我的消息已在服务端,以同一 user_message_id 起新 run
        // (长出新的 TA 兄弟分支)。
        if lastModelError != nil, let run = activeRun {
            removeLocal(id: run.assistantMessageId)
            lastModelError = nil
            startRun(
                parts: run.parts,
                parentId: run.parentId,
                userMessageId: run.userMessageId,
                assistantMessageId: UUID().uuidString.lowercased(),
                idempotencyKey: IdempotencyKey.make(),
                optimisticText: nil,
                optimisticImageData: nil,
                existingUserMessage: true
            )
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
        // 传输失败:同 key 同 id 重放(幂等安全)。我的乐观气泡已在,重置状态。
        updateLocal(id: run.userMessageId) { $0.status = .sending }
        removeLocal(id: run.assistantMessageId)
        startRun(
            parts: run.parts,
            parentId: run.parentId,
            userMessageId: run.userMessageId,
            assistantMessageId: run.assistantMessageId,
            idempotencyKey: run.idempotencyKey,
            optimisticText: nil,
            optimisticImageData: nil,
            existingUserMessage: true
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
        existingUserMessage: Bool = false
    ) {
        if !existingUserMessage, let optimisticText {
            appendLocal(ChatMessage(
                localId: userMessageId, parentId: parentId, role: .user,
                text: optimisticText, localImageData: optimisticImageData, status: .sending
            ))
        }
        headId = userMessageId
        activeRun = ActiveRun(
            userMessageId: userMessageId,
            assistantMessageId: assistantMessageId,
            idempotencyKey: idempotencyKey,
            parentId: parentId
        )
        activeRun?.parts = parts
        streamingSegments = []
        revealedSegmentCount = 0
        streamingAssistantId = nil
        lastModelError = nil
        streamPhase = .awaitingReply
        onStreamingChange(true)

        let stream = client.streamRun(
            conversationId: conversationId,
            parts: parts,
            parentId: parentId,
            userMessageId: userMessageId,
            assistantMessageId: assistantMessageId,
            idempotencyKey: idempotencyKey
        ) { [weak self] _, _ in
            // RunStreamer 每次整体重放前回调:横幅转"连接中…"(F8)。
            Task { @MainActor in self?.noteReconnecting() }
        }
        streamTask = Task { await self.consume(stream: stream) }
    }

    private func noteReconnecting() {
        guard streamPhase == .awaitingReply || streamPhase == .streaming else { return }
        streamPhase = .reconnecting
    }

    private func consume(stream: AsyncThrowingStream<RunEvent, any Error>) async {
        do {
            for try await event in stream {
                // 任何事件到达都说明连接已恢复。
                if streamPhase == .reconnecting { streamPhase = .streaming }
                handle(event: event)
                if event.isTerminal { break }
            }
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            streamPhase = .failed
            if let run = activeRun {
                updateLocal(id: run.userMessageId) { $0.status = .failed }
            }
            onStreamingChange(false)
            onSessionExpired()
            return
        } catch {
            // 重放预算耗尽 / 硬错误:横幅"连接失败,点这里重试",我的气泡红点。
            streamPhase = .failed
            if let run = activeRun {
                updateLocal(id: run.userMessageId) { $0.status = .failed }
            }
            onStreamingChange(false)
            return
        }
        await finalizeRun()
    }

    private func handle(event: RunEvent) {
        guard var run = activeRun else { return }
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
    private func finalizeRun() async {
        guard let run = activeRun else { return }
        revealTask?.cancel()
        revealTask = nil
        onStreamingChange(false)

        if let modelError = run.modelError {
            // 模型/上游错误:TA 气泡位置显示错误说明 + [重试],不伪装成 TA 的话。
            updateLocal(id: run.userMessageId) { $0.status = .complete }
            updateLocal(id: run.assistantMessageId) { $0.status = .complete; $0.text = "" }
            streamPhase = .idle
            lastModelError = modelError
            return
        }

        updateLocal(id: run.userMessageId) { $0.status = .complete }
        updateLocal(id: run.assistantMessageId) { $0.status = .complete; $0.text = run.fullText }
        if run.recallCount > 0 { recallCountByMessage[run.assistantMessageId] = run.recallCount }
        if let usage = run.tokenUsage { tokenUsageByMessage[run.assistantMessageId] = usage }
        if let inspect = run.promptInspect { promptInspectByMessage[run.assistantMessageId] = inspect }
        streamPhase = .idle
        streamingAssistantId = nil
        streamingSegments = []
        activeRun = nil
        failedRunPayload = nil

        // 服务端对账(权威 createdAt / parts / metadata)+ 写缓存。
        await refreshFromNetwork()

        // 排空队列:当前回复完成后自动发出下一条(P4)。
        if !queue.isEmpty {
            let next = queue.removeFirst()
            await performSend(text: next.text, image: next.image)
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
                try await client.updateBranchHead(conversationId: conversationId, messageId: newLeaf)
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
            try await client.editMessage(conversationId: conversationId, messageId: message.id, parts: [.text(trimmed)])
            updateLocal(id: message.id) { $0.text = trimmed }
            startRun(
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
            try await client.updateBranchHead(conversationId: conversationId, messageId: message.parentId)
            let newUserId = UUID().uuidString.lowercased()
            try await client.upsertMessage(
                conversationId: conversationId,
                messageId: newUserId,
                parentId: message.parentId,
                parts: parts
            )
            branchChoices[ChatTree.anchorKey(forParentId: message.parentId)] = newUserId
            persistBranchChoices()
            startRun(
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
            try await client.deleteMessage(conversationId: conversationId, messageId: message.id)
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
        guard let container else { return }
        let context = ModelContext(container)
        let conversationId = self.conversationId
        let cached = (try? context.fetch(FetchDescriptor<CachedMessage>(
            predicate: #Predicate { $0.conversationId == conversationId }
        ))) ?? []
        guard !cached.isEmpty else { return }
        messages = cached.map {
            ChatMessage(cached: CachedMessageLike(
                id: $0.id, parentId: $0.parentId, role: $0.role,
                text: $0.textContent, createdAt: $0.createdAt
            ))
        }.sorted { ($0.createdAt, $0.id) < ($1.createdAt, $1.id) }
        headId = messages.last?.id
        phase = .loaded
    }

    private func writeCache(_ responses: [Components.Schemas.StoredMessageResponse]) {
        guard let container else { return }
        let context = ModelContext(container)
        let conversationId = self.conversationId
        let existing = (try? context.fetch(FetchDescriptor<CachedMessage>(
            predicate: #Predicate { $0.conversationId == conversationId }
        ))) ?? []
        existing.forEach(context.delete)
        for response in responses {
            var text = response.textContent
            if text.isEmpty, !response.imageReferences.isEmpty { text = "[图片]" }
            context.insert(CachedMessage(
                id: response.id,
                conversationId: response.conversationId,
                parentId: response.parentId,
                role: response.role,
                status: response.status,
                formatVersion: Int(response.formatVersion),
                textContent: text,
                metadataJSON: nil,
                createdAt: response.createdAt,
                updatedAt: response.updatedAt
            ))
        }
        try? context.save()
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
