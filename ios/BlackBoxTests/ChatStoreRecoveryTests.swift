import XCTest
import Networking
import Persistence
import OpenAPIRuntime
@testable import BlackBox

@MainActor
final class ChatStoreRecoveryTests: XCTestCase {
    func testFailedRunRemainsPersistedAndStoreReplaysSameIdentity() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let transport = ChatTransportStub(plans: [.failure, .success])
        let owner = Owner("user-a")
        let pendingStore = SwiftDataPendingRunStore(container: container)
        let defaults = UserDefaults(suiteName: "ChatStoreRecoveryTests.failed")!
        defaults.removePersistentDomain(forName: "ChatStoreRecoveryTests.failed")

        let first = ChatStore(
            transport: transport,
            cache: nil,
            pendingRuns: pendingStore,
            ownerUserId: { owner.value },
            conversationId: "conversation-a",
            defaults: defaults,
            onSessionExpired: {}
        )
        first.send(text: "跨后台也不能丢")
        await waitUntil { first.streamPhase == .failed }

        let saved = try XCTUnwrap(
            try pendingStore.pendingRuns(ownerUserId: "user-a", conversationId: "conversation-a").first
        )
        XCTAssertEqual(saved.state, .failed)
        XCTAssertEqual(first.messages.first?.id, saved.userMessageId)

        let second = ChatStore(
            transport: transport,
            cache: nil,
            pendingRuns: pendingStore,
            ownerUserId: { owner.value },
            conversationId: "conversation-a",
            defaults: defaults,
            onSessionExpired: {}
        )
        await second.load()
        await waitUntil { transport.streamCalls.count == 2 }

        let replay = try XCTUnwrap(transport.streamCalls.last)
        XCTAssertEqual(replay.userMessageId, saved.userMessageId)
        XCTAssertEqual(replay.assistantMessageId, saved.assistantMessageId)
        XCTAssertEqual(replay.idempotencyKey, saved.idempotencyKey)
        XCTAssertFalse(try pendingStore.pendingRuns(ownerUserId: "user-a", conversationId: "conversation-a").isEmpty)
    }

    func testOldStreamCannotMutateStoreAfterAccountSwitch() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let transport = ChatTransportStub(plans: [.held])
        let owner = Owner("user-a")
        let pendingStore = SwiftDataPendingRunStore(container: container)
        let store = ChatStore(
            transport: transport,
            cache: nil,
            pendingRuns: pendingStore,
            ownerUserId: { owner.value },
            conversationId: "conversation-a",
            onSessionExpired: {}
        )

        store.send(text: "账号切换前的消息")
        await waitUntil { transport.streamCalls.count == 1 }
        owner.value = "user-b"
        transport.finishHeldStream()
        await Task.yield()
        try await Task.sleep(for: .milliseconds(20))

        XCTAssertTrue(store.messages.allSatisfy { $0.status != .complete })
        XCTAssertTrue(try pendingStore.pendingRuns(ownerUserId: "user-a", conversationId: "conversation-a").count == 1)
    }

    func testModelErrorRestoresAssistantErrorCardAndRetryKeepsNewPendingRun() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let transport = ChatTransportStub(plans: [.modelError, .success])
        let owner = Owner("user-a")
        let pendingStore = SwiftDataPendingRunStore(container: container)
        let store = ChatStore(
            transport: transport,
            cache: nil,
            pendingRuns: pendingStore,
            ownerUserId: { owner.value },
            conversationId: "conversation-a",
            onSessionExpired: {}
        )

        store.send(text: "模型失败后还要能重试")
        await waitUntil { store.lastModelError != nil && store.streamPhase == .idle }
        let failed = try XCTUnwrap(
            try pendingStore.pendingRuns(ownerUserId: "user-a", conversationId: "conversation-a").first
        )
        XCTAssertEqual(failed.state, .modelError)

        let rebuilt = ChatStore(
            transport: transport,
            cache: nil,
            pendingRuns: pendingStore,
            ownerUserId: { owner.value },
            conversationId: "conversation-a",
            onSessionExpired: {}
        )
        await rebuilt.load()
        XCTAssertEqual(rebuilt.lastModelError, failed.failureReason)
        XCTAssertTrue(rebuilt.messages.contains { $0.id == failed.assistantMessageId && $0.role == .assistant })
        XCTAssertEqual(rebuilt.headId, failed.assistantMessageId)

        rebuilt.retryFailed()
        await waitUntil { transport.streamCalls.count == 2 }
        let pendingAfterRetry = try pendingStore.pendingRuns(
            ownerUserId: "user-a", conversationId: "conversation-a"
        )
        XCTAssertEqual(pendingAfterRetry.count, 1)
        XCTAssertNotEqual(pendingAfterRetry[0].assistantMessageId, failed.assistantMessageId)
    }

    func testReceivedTextIsVisibleBeforeCompletionAndSurvivesRecovery() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let pending = SwiftDataPendingRunStore(container: container)
        let transport = ChatTransportStub(plans: [.partialHeld, .partialReplay])
        let store = ChatStore(transport: transport, cache: nil, pendingRuns: pending,
            ownerUserId: { "user-a" }, conversationId: "streaming-test", onSessionExpired: {})
        store.send(text: "开始")
        await waitUntil { store.messages.contains { $0.text == "第一段👋" } }
        XCTAssertEqual(store.streamPhase, .streaming)
        XCTAssertFalse(store.messages.contains { $0.role == .assistant && $0.status == .complete })
        store.handleBecameInactive()
        let saved = try XCTUnwrap(try pending.pendingRuns(ownerUserId: "user-a", conversationId: "streaming-test").first)
        XCTAssertEqual(saved.progress.text, "第一段👋")
        XCTAssertEqual(saved.progress.lastEventId, 2)
        XCTAssertTrue(store.messages.contains { $0.text == "第一段👋" })
        await store.handleBecameActive()
        await waitUntil { store.messages.contains { $0.text == "第一段👋\n**下一段**" && $0.status == .complete } }
        XCTAssertEqual(transport.streamCalls.count, 2)
        XCTAssertEqual(transport.streamCalls.first, transport.streamCalls.last)
    }

    func testRelaunchRestoresPartialSnapshotAndDeduplicatesFullReplay() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let pending = SwiftDataPendingRunStore(container: container)
        let transport = ChatTransportStub(plans: [.partialFailure, .partialReplay])
        let first = ChatStore(transport: transport, cache: nil, pendingRuns: pending,
            ownerUserId: { "user-a" }, conversationId: "streaming-test", onSessionExpired: {})
        first.send(text: "开始")
        await waitUntil { first.streamPhase == .failed }
        XCTAssertEqual(first.messages.last?.text, "第一段👋")
        let second = ChatStore(transport: transport, cache: nil, pendingRuns: pending,
            ownerUserId: { "user-a" }, conversationId: "streaming-test", onSessionExpired: {})
        await second.load()
        await waitUntil { second.messages.last?.status == .complete }
        XCTAssertEqual(second.messages.last?.text, "第一段👋\n**下一段**")
        XCTAssertEqual(transport.streamCalls.first, transport.streamCalls.last)
    }

    func testModelFailureKeepsPartialTextAndRetryAddsANewAssistantBranch() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let pending = SwiftDataPendingRunStore(container: container)
        let transport = ChatTransportStub(plans: [.partialModelError, .success])
        let store = ChatStore(transport: transport, cache: nil, pendingRuns: pending,
            ownerUserId: { "user-a" }, conversationId: "streaming-test", onSessionExpired: {})
        store.send(text: "开始")
        await waitUntil { store.lastModelError != nil && store.streamPhase == .idle }
        let failed = try XCTUnwrap(store.messages.last)
        XCTAssertEqual(failed.text, "第一段👋")
        XCTAssertEqual(failed.status, .error)
        store.retryReply(to: failed)
        await waitUntil { transport.streamCalls.count == 2 }
        XCTAssertEqual(store.messages.filter { $0.id == failed.id }.first?.text, "第一段👋")
        XCTAssertEqual(transport.streamCalls.first?.userMessageId, transport.streamCalls.last?.userMessageId)
        XCTAssertNotEqual(transport.streamCalls.first?.assistantMessageId, transport.streamCalls.last?.assistantMessageId)
        XCTAssertNotEqual(transport.streamCalls.first?.idempotencyKey, transport.streamCalls.last?.idempotencyKey)
    }

    func testStopStreamingPreservesPartialTextAndClearsPendingRun() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let pending = SwiftDataPendingRunStore(container: container)
        let transport = ChatTransportStub(plans: [.partialHeld])
        let store = ChatStore(transport: transport, cache: nil, pendingRuns: pending,
            ownerUserId: { "user-a" }, conversationId: "cancel-partial", onSessionExpired: {})
        store.send(text: "讲个长故事")
        await waitUntil { store.streamPhase == .streaming && store.messages.last?.text == "第一段👋" }
        let call = try XCTUnwrap(transport.streamCalls.first)
        let emptyMetadata = try JSONDecoder().decode(OpenAPIValueContainer.self, from: Data("{}".utf8))
        transport.setHistoryMessages([
            .init(conversationId: "cancel-partial", createdAt: .now, formatVersion: 1, id: call.userMessageId,
                  metadata: emptyMetadata, parentId: nil, parts: [.text("讲个长故事")], role: "user", status: "complete", updatedAt: .now),
            .init(conversationId: "cancel-partial", createdAt: .now, formatVersion: 1, id: call.assistantMessageId,
                  metadata: emptyMetadata, parentId: call.userMessageId, parts: [.text("第一段👋")], role: "assistant", status: "cancelled", updatedAt: .now),
        ])
        transport.cancelBehavior = .emitCancelledDone

        await store.stopStreaming()
        await waitUntil { store.streamPhase == .idle && !store.isCancelling && !store.isReconcilingRun }

        XCTAssertEqual(transport.cancelCalls, [call.assistantMessageId])
        let stopped = try XCTUnwrap(store.messages.first { $0.id == call.assistantMessageId })
        XCTAssertEqual(stopped.text, "第一段👋")
        XCTAssertEqual(stopped.status, .cancelled)
        XCTAssertNil(store.lastModelError)
        XCTAssertTrue(try pending.pendingRuns(ownerUserId: "user-a", conversationId: "cancel-partial").isEmpty)
    }

    func testStopStreamingBeforeFirstChunkRemovesEmptyPlaceholder() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let pending = SwiftDataPendingRunStore(container: container)
        let transport = ChatTransportStub(plans: [.held])
        let store = ChatStore(transport: transport, cache: nil, pendingRuns: pending,
            ownerUserId: { "user-a" }, conversationId: "cancel-empty", onSessionExpired: {})
        store.send(text: "先停一下")
        await waitUntil { store.streamPhase == .awaitingReply && transport.streamCalls.count == 1 }
        let call = try XCTUnwrap(transport.streamCalls.first)
        let emptyMetadata = try JSONDecoder().decode(OpenAPIValueContainer.self, from: Data("{}".utf8))
        transport.setHistoryMessages([
            .init(conversationId: "cancel-empty", createdAt: .now, formatVersion: 1, id: call.userMessageId,
                  metadata: emptyMetadata, parentId: nil, parts: [.text("先停一下")], role: "user", status: "complete", updatedAt: .now),
            .init(conversationId: "cancel-empty", createdAt: .now, formatVersion: 1, id: call.assistantMessageId,
                  metadata: emptyMetadata, parentId: call.userMessageId, parts: [], role: "assistant", status: "cancelled", updatedAt: .now),
        ])
        transport.cancelBehavior = .returnTerminal("cancelled")

        await store.stopStreaming()
        await waitUntil { store.streamPhase == .idle && !store.isCancelling && !store.isReconcilingRun }

        XCTAssertEqual(transport.cancelCalls, [call.assistantMessageId])
        XCTAssertFalse(store.messages.contains { $0.id == call.assistantMessageId })
        XCTAssertEqual(store.headId, call.userMessageId)
        XCTAssertEqual(store.toast?.text, "已停止回复")
        XCTAssertTrue(try pending.pendingRuns(ownerUserId: "user-a", conversationId: "cancel-empty").isEmpty)
    }

    func testStopStreamingTransportErrorShowsToastWithoutFakingStop() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let pending = SwiftDataPendingRunStore(container: container)
        let transport = ChatTransportStub(plans: [.partialHeld])
        transport.cancelBehavior = .fail(APIError.transport("offline"))
        let store = ChatStore(transport: transport, cache: nil, pendingRuns: pending,
            ownerUserId: { "user-a" }, conversationId: "cancel-error", onSessionExpired: {})
        store.send(text: "测试停止失败")
        await waitUntil { store.streamPhase == .streaming }

        await store.stopStreaming()

        XCTAssertEqual(store.streamPhase, .streaming)
        XCTAssertFalse(store.isCancelling)
        XCTAssertEqual(store.toast?.isError, true)
    }

    func testStopStreamingReconcileFailureClearsQueueTrapAndSurfacesError() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let pending = SwiftDataPendingRunStore(container: container)
        let transport = ChatTransportStub(plans: [.partialHeld, .success])
        let store = ChatStore(transport: transport, cache: nil, pendingRuns: pending,
            ownerUserId: { "user-a" }, conversationId: "cancel-reconcile-fail", onSessionExpired: {})

        store.send(text: "先停掉这条")
        await waitUntil { store.streamPhase == .streaming && store.messages.last?.text == "第一段👋" }

        transport.setListMessagesError(APIError.transport("list offline"))
        transport.cancelBehavior = .returnTerminal("cancelled")

        await store.stopStreaming()
        await waitUntil { store.streamPhase == .idle && !store.isCancelling && !store.isReconcilingRun }

        XCTAssertTrue(store.isShowingStaleCache)
        XCTAssertEqual(store.toast?.isError, true)
        XCTAssertTrue(try pending.pendingRuns(ownerUserId: "user-a", conversationId: "cancel-reconcile-fail").isEmpty)

        // 网络恢复后再次发送，绝不能被旧 activeRun 永久吞进 queue。
        transport.setListMessagesError(nil)
        store.send(text: "取消后的新消息")
        await waitUntil { transport.streamCalls.count == 2 && store.streamPhase == .idle && !store.isReconcilingRun }

        XCTAssertTrue(store.queue.isEmpty)
        XCTAssertEqual(transport.streamTexts, ["先停掉这条", "取消后的新消息"])
    }

    func testStopStreamingDrainsQueuedMessageAfterReconcileSucceeds() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let pending = SwiftDataPendingRunStore(container: container)
        let transport = ChatTransportStub(plans: [.partialHeld, .success])
        let store = ChatStore(transport: transport, cache: nil, pendingRuns: pending,
            ownerUserId: { "user-a" }, conversationId: "cancel-drain-queue", onSessionExpired: {})

        store.send(text: "正在生成")
        await waitUntil { store.streamPhase == .streaming && store.messages.last?.text == "第一段👋" }

        store.send(text: "排队等发送")
        XCTAssertEqual(store.queue.count, 1)
        XCTAssertEqual(store.queue.first?.text, "排队等发送")

        let firstCall = try XCTUnwrap(transport.streamCalls.first)
        let emptyMetadata = try JSONDecoder().decode(OpenAPIValueContainer.self, from: Data("{}".utf8))
        transport.setHistoryMessages([
            .init(conversationId: "cancel-drain-queue", createdAt: .now, formatVersion: 1, id: firstCall.userMessageId,
                  metadata: emptyMetadata, parentId: nil, parts: [.text("正在生成")], role: "user", status: "complete", updatedAt: .now),
            .init(conversationId: "cancel-drain-queue", createdAt: .now, formatVersion: 1, id: firstCall.assistantMessageId,
                  metadata: emptyMetadata, parentId: firstCall.userMessageId, parts: [.text("第一段👋")], role: "assistant", status: "cancelled", updatedAt: .now),
        ])
        transport.cancelBehavior = .returnTerminal("cancelled")

        await store.stopStreaming()
        await waitUntil {
            transport.streamCalls.count == 2
                && store.queue.isEmpty
                && store.streamPhase == .idle
                && !store.isCancelling
                && !store.isReconcilingRun
        }

        XCTAssertEqual(transport.cancelCalls, [firstCall.assistantMessageId])
        XCTAssertTrue(store.queue.isEmpty)
        XCTAssertEqual(transport.streamTexts, ["正在生成", "排队等发送"])
    }

    func testCancelFallbackReconcilesWithoutSelfCancellationAndDrainsQueue() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let pending = SwiftDataPendingRunStore(container: container)
        let transport = ChatTransportStub(plans: [.partialHeld, .success])
        transport.setCheckCancellationOnListMessages(true)
        let store = ChatStore(
            transport: transport,
            cache: nil,
            pendingRuns: pending,
            ownerUserId: { "user-a" },
            conversationId: "cancel-fallback",
            cancelFallbackDelay: .milliseconds(25),
            onSessionExpired: {}
        )

        store.send(text: "等待兜底停止")
        await waitUntil { store.streamPhase == .streaming && store.messages.last?.text == "第一段👋" }

        store.send(text: "兜底后自动发送")
        XCTAssertEqual(store.queue.map(\.text), ["兜底后自动发送"])

        let firstCall = try XCTUnwrap(transport.streamCalls.first)
        let emptyMetadata = try JSONDecoder().decode(OpenAPIValueContainer.self, from: Data("{}".utf8))
        transport.setHistoryMessages([
            .init(conversationId: "cancel-fallback", createdAt: .now, formatVersion: 1, id: firstCall.userMessageId,
                  metadata: emptyMetadata, parentId: nil, parts: [.text("等待兜底停止")], role: "user", status: "complete", updatedAt: .now),
            .init(conversationId: "cancel-fallback", createdAt: .now, formatVersion: 1, id: firstCall.assistantMessageId,
                  metadata: emptyMetadata, parentId: firstCall.userMessageId, parts: [.text("第一段👋")], role: "assistant", status: "cancelled", updatedAt: .now),
        ])
        transport.cancelBehavior = .returnTerminal("cancel_requested")

        await store.stopStreaming()
        await waitUntil {
            transport.streamCalls.count == 2
                && store.queue.isEmpty
                && store.streamPhase == .idle
                && !store.isReconcilingRun
        }

        XCTAssertEqual(transport.listMessagesCancellationErrors, 0, "scheduleCancelFallback must not cancel itself before listMessages")
        XCTAssertTrue(store.queue.isEmpty)
        XCTAssertEqual(transport.streamTexts, ["等待兜底停止", "兜底后自动发送"])
    }

    func testLifecycleInterruptionDuringCancelReconcileDoesNotResurrectPlaceholderOrTrapSend() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let pending = SwiftDataPendingRunStore(container: container)
        let transport = ChatTransportStub(plans: [.held, .success])
        let store = ChatStore(
            transport: transport,
            cache: nil,
            pendingRuns: pending,
            ownerUserId: { "user-a" },
            conversationId: "cancel-lifecycle-race",
            onSessionExpired: {}
        )

        store.send(text: "空占位停止")
        await waitUntil { store.streamPhase == .awaitingReply && transport.streamCalls.count == 1 }
        let firstCall = try XCTUnwrap(transport.streamCalls.first)

        transport.suspendNextListMessages()
        transport.cancelBehavior = .returnTerminal("cancelled")

        let stopTask = Task { await store.stopStreaming() }
        await waitUntil { transport.isListMessagesSuspended }

        // 对账尚未返回时触发断网与切后台：绝不能把已取消 run 重新落盘、复活空占位或卡死后续发送。
        store.handleNetworkBecameUnavailable()
        store.handleBecameInactive()

        XCTAssertFalse(store.messages.contains(where: { $0.id == firstCall.assistantMessageId }))
        XCTAssertTrue(try pending.pendingRuns(ownerUserId: "user-a", conversationId: "cancel-lifecycle-race").isEmpty)

        transport.resumeSuspendedListMessages(error: APIError.transport("network interrupted"))
        await stopTask.value

        XCTAssertEqual(store.streamPhase, .idle)
        XCTAssertFalse(store.isReconcilingRun)
        XCTAssertFalse(store.isCancelling)
        XCTAssertFalse(store.messages.contains(where: { $0.id == firstCall.assistantMessageId }))
        XCTAssertTrue(try pending.pendingRuns(ownerUserId: "user-a", conversationId: "cancel-lifecycle-race").isEmpty)

        store.send(text: "恢复后的新消息")
        await waitUntil {
            transport.streamCalls.count == 2
                && store.streamPhase == .idle
                && !store.isReconcilingRun
        }

        XCTAssertTrue(store.queue.isEmpty)
        XCTAssertEqual(transport.streamTexts, ["空占位停止", "恢复后的新消息"])
    }

    func testFailedCancelReconcileWithPreQueuedMessagePreservesFIFOOrderOnSubsequentSend() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let pending = SwiftDataPendingRunStore(container: container)
        let transport = ChatTransportStub(plans: [.partialHeld, .success, .success])
        let store = ChatStore(
            transport: transport,
            cache: nil,
            pendingRuns: pending,
            ownerUserId: { "user-a" },
            conversationId: "cancel-fifo",
            onSessionExpired: {}
        )

        store.send(text: "A")
        await waitUntil { store.streamPhase == .streaming && store.messages.last?.text == "第一段👋" }

        store.send(text: "B")
        XCTAssertEqual(store.queue.map(\.text), ["B"])

        transport.setListMessagesError(APIError.transport("offline"))
        transport.cancelBehavior = .returnTerminal("cancelled")

        await store.stopStreaming()
        await waitUntil { store.streamPhase == .idle && !store.isCancelling && !store.isReconcilingRun }

        XCTAssertEqual(store.toast?.isError, true)
        XCTAssertEqual(store.queue.map(\.text), ["B"])

        transport.setListMessagesError(nil)
        store.send(text: "C")
        await waitUntil {
            transport.streamCalls.count == 3
                && store.queue.isEmpty
                && store.streamPhase == .idle
                && !store.isReconcilingRun
        }

        XCTAssertEqual(transport.streamTexts, ["A", "B", "C"], "Queued message B must always send before newly sent message C (FIFO)")
    }

    func testThinkingChunksAccumulateIntoAssistantReasoning() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let pending = SwiftDataPendingRunStore(container: container)
        let transport = ChatTransportStub(plans: [.thinkingAndReply])
        let store = ChatStore(transport: transport, cache: nil, pendingRuns: pending,
            ownerUserId: { "user-a" }, conversationId: "thinking-conv", onSessionExpired: {})
        store.send(text: "帮我分析一下")
        await waitUntil {
            store.messages.contains(where: { !$0.isMine && $0.reasoning == "先想一想…再组织回复。" && $0.text == "你好呀！" })
        }
        let assistant = try XCTUnwrap(store.messages.first(where: { !$0.isMine }))
        XCTAssertEqual(assistant.reasoning, "先想一想…再组织回复。")
        XCTAssertEqual(assistant.text, "你好呀！")
    }

    func testDeleteFromCallsDeleteMessagesFromAndRefreshes() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let pending = SwiftDataPendingRunStore(container: container)
        let transport = ChatTransportStub(plans: [])
        let now = Date()
        let emptyMeta = try JSONDecoder().decode(OpenAPIRuntime.OpenAPIValueContainer.self, from: Data("{}".utf8))
        let m1 = Components.Schemas.StoredMessageResponse(
            conversationId: "delete-from-conv", createdAt: now, formatVersion: 2, id: "m1",
            metadata: emptyMeta, parentId: nil, parts: [.text("第一条")], role: "user", status: "complete", updatedAt: now
        )
        let m2 = Components.Schemas.StoredMessageResponse(
            conversationId: "delete-from-conv", createdAt: now.addingTimeInterval(1), formatVersion: 2, id: "m2",
            metadata: emptyMeta, parentId: "m1", parts: [.text("第二条")], role: "assistant", status: "complete", updatedAt: now
        )
        let m3 = Components.Schemas.StoredMessageResponse(
            conversationId: "delete-from-conv", createdAt: now.addingTimeInterval(2), formatVersion: 2, id: "m3",
            metadata: emptyMeta, parentId: "m2", parts: [.text("第三条")], role: "user", status: "complete", updatedAt: now
        )
        transport.setHistoryMessages([m1, m2, m3])
        let store = ChatStore(transport: transport, cache: nil, pendingRuns: pending,
            ownerUserId: { "user-a" }, conversationId: "delete-from-conv", onSessionExpired: {})
        await store.load()
        XCTAssertEqual(store.messages.count, 3)

        let target = try XCTUnwrap(store.messages.first(where: { $0.id == "m2" }))
        await store.deleteFrom(target)
        XCTAssertEqual(transport.deleteFromCalls, ["m2"])
        XCTAssertEqual(store.messages.map(\.id), ["m1"])
    }

    func testRapidSwitchBranchCancelsSupersededSyncAndCommitsLatestHead() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let pending = SwiftDataPendingRunStore(container: container)
        let transport = ChatTransportStub(plans: [])
        let now = Date()
        let emptyMeta = try JSONDecoder().decode(OpenAPIRuntime.OpenAPIValueContainer.self, from: Data("{}".utf8))
        let root = Components.Schemas.StoredMessageResponse(
            conversationId: "branch-sync-conv", createdAt: now, formatVersion: 2, id: "u1",
            metadata: emptyMeta, parentId: nil, parts: [.text("问一个问题")], role: "user", status: "complete", updatedAt: now
        )
        let b1 = Components.Schemas.StoredMessageResponse(
            conversationId: "branch-sync-conv", createdAt: now.addingTimeInterval(1), formatVersion: 2, id: "a1",
            metadata: emptyMeta, parentId: "u1", parts: [.text("版本1")], role: "assistant", status: "complete", updatedAt: now
        )
        let b2 = Components.Schemas.StoredMessageResponse(
            conversationId: "branch-sync-conv", createdAt: now.addingTimeInterval(2), formatVersion: 2, id: "a2",
            metadata: emptyMeta, parentId: "u1", parts: [.text("版本2")], role: "assistant", status: "complete", updatedAt: now
        )
        let b3 = Components.Schemas.StoredMessageResponse(
            conversationId: "branch-sync-conv", createdAt: now.addingTimeInterval(3), formatVersion: 2, id: "a3",
            metadata: emptyMeta, parentId: "u1", parts: [.text("版本3")], role: "assistant", status: "complete", updatedAt: now
        )
        transport.setHistoryMessages([root, b1, b2, b3])
        let defaults = UserDefaults(suiteName: "ChatStoreRecoveryTests.branchSync")!
        defaults.removePersistentDomain(forName: "ChatStoreRecoveryTests.branchSync")
        let store = ChatStore(
            transport: transport,
            cache: nil,
            pendingRuns: pending,
            ownerUserId: { "user-a" },
            conversationId: "branch-sync-conv",
            defaults: defaults,
            onSessionExpired: {}
        )
        await store.load()
        XCTAssertEqual(store.headId, "a3")

        // Case 1: Hold the first branch-head sync in flight, then supersede it with another switch.
        transport.suspendNextBranchHeadUpdate()
        let msgA3 = try XCTUnwrap(store.messages.first(where: { $0.id == "a3" }))
        store.switchBranch(of: msgA3, delta: -1) // a3 -> a2
        XCTAssertEqual(store.headId, "a2")
        await waitUntil { transport.branchHeadUpdateCalls == ["a2"] && transport.isBranchHeadUpdateSuspended }

        let msgA2 = try XCTUnwrap(store.messages.first(where: { $0.id == "a2" }))
        store.switchBranch(of: msgA2, delta: -1) // a2 -> a1 while a2 sync is still in flight
        XCTAssertEqual(store.headId, "a1")

        // The superseded a2 sync task must be cancelled and a1 committed strictly afterwards without error toast.
        await waitUntil { transport.cancelledBranchHeadUpdates == ["a2"] && transport.branchHeadUpdateCalls == ["a2", "a1"] }
        XCTAssertNil(store.toast, "Cancelled superseded branch sync must not emit a false error toast")

        // Case 2: Rapid synchronous switching cancels intermediate tasks before hitting transport.
        transport.resetBranchHeadTracking()
        let msgA1 = try XCTUnwrap(store.messages.first(where: { $0.id == "a1" }))
        store.switchBranch(of: msgA1, delta: 1) // a1 -> a2
        store.switchBranch(of: msgA2, delta: 1) // a2 -> a3 immediately
        XCTAssertEqual(store.headId, "a3")

        await waitUntil { transport.branchHeadUpdateCalls.last == "a3" }
        XCTAssertEqual(transport.branchHeadUpdateCalls, ["a3"], "Superseded synchronous switch must be cancelled before sending to server")
        XCTAssertNil(store.toast)
    }

    func testStaleLoadEarlierFailureDoesNotClobberStateOrFireStaleErrors() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let pending = SwiftDataPendingRunStore(container: container)
        let transport = ChatTransportStub(plans: [])
        let now = Date()
        let emptyMeta = try JSONDecoder().decode(OpenAPIRuntime.OpenAPIValueContainer.self, from: Data("{}".utf8))
        let m1 = Components.Schemas.StoredMessageResponse(
            conversationId: "load-earlier-conv", createdAt: now, formatVersion: 2, id: "m1",
            metadata: emptyMeta, parentId: nil, parts: [.text("最新消息")], role: "user", status: "complete", updatedAt: now
        )
        transport.setHistoryMessages([m1])
        transport.setHistoryPagination(hasMore: true, nextCursor: "cursor-1")
        transport.setHoldCursorListMessages(true)

        let owner = Owner("user-a")
        var sessionExpiredCalls = 0
        let store = ChatStore(
            transport: transport,
            cache: nil,
            pendingRuns: pending,
            ownerUserId: { owner.value },
            conversationId: "load-earlier-conv",
            onSessionExpired: { sessionExpiredCalls += 1 }
        )

        await store.load()
        XCTAssertTrue(store.historyHasMore)
        XCTAssertFalse(store.isLoadingEarlier)

        // Start generation-1 loadEarlierIfNeeded().
        let staleGen1 = Task { await store.loadEarlierIfNeeded() }
        await waitUntil { transport.pendingCursorListCount == 1 }
        XCTAssertTrue(store.isLoadingEarlier)

        // Supersede generation 1 with a fresh network reload (generation 2), then start generation-2 loadEarlier.
        await store.reloadAfterImport()
        XCTAssertFalse(store.isLoadingEarlier)
        let staleGen2 = Task { await store.loadEarlierIfNeeded() }
        await waitUntil { transport.pendingCursorListCount == 2 }
        XCTAssertTrue(store.isLoadingEarlier)

        // Fail stale generation-1 loadEarlier with 401: must NOT clobber gen-2 isLoadingEarlier, call onSessionExpired, or show toast.
        transport.resumeOldestCursorListMessages(error: APIError.unauthenticated)
        await staleGen1.value
        XCTAssertTrue(store.isLoadingEarlier, "Stale generation-1 loadEarlier must not clear generation-2 isLoadingEarlier")
        XCTAssertEqual(sessionExpiredCalls, 0, "Stale generation-1 401 must not trigger onSessionExpired")
        XCTAssertNil(store.toast)

        // Supersede generation 2 with generation 3, then fail stale generation-2 with a transport error.
        await store.reloadAfterImport()
        XCTAssertFalse(store.isLoadingEarlier)
        let activeGen3 = Task { await store.loadEarlierIfNeeded() }
        await waitUntil { transport.pendingCursorListCount == 2 }
        XCTAssertTrue(store.isLoadingEarlier)

        transport.resumeOldestCursorListMessages(error: APIError.transport("stale offline"))
        await staleGen2.value
        XCTAssertTrue(store.isLoadingEarlier, "Stale generation-2 failure must not clear generation-3 isLoadingEarlier")
        XCTAssertEqual(sessionExpiredCalls, 0)
        XCTAssertNil(store.toast, "Stale generation-2 transport error must not emit an error toast")

        // Account switch while generation 3 is in flight: failing generation 3 must not fire onSessionExpired or toast.
        owner.value = "user-b"
        transport.resumeOldestCursorListMessages(error: APIError.transport("account switched"))
        await activeGen3.value
        XCTAssertEqual(sessionExpiredCalls, 0)
        XCTAssertNil(store.toast, "Owner-mismatched loadEarlier failure must not emit an error toast")
    }

    func testCompletedStreamCountOnlyIncrementsOnNormalCompletion() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let pendingStore = SwiftDataPendingRunStore(container: container)
        let owner = Owner("user-haptic")
        let defaults = UserDefaults(suiteName: "ChatStoreRecoveryTests.haptic.\(UUID().uuidString)")!

        // 1. Normal completion increments completedStreamCount.
        let successTransport = ChatTransportStub(plans: [.success])
        let successStore = ChatStore(
            transport: successTransport,
            cache: nil,
            pendingRuns: pendingStore,
            ownerUserId: { owner.value },
            conversationId: "conv-success",
            defaults: defaults,
            onSessionExpired: {}
        )
        XCTAssertEqual(successStore.completedStreamCount, 0)
        successStore.send(text: "正常回复")
        await waitUntil { successStore.streamPhase == .idle && !successStore.isReconcilingRun && successStore.completedStreamCount == 1 }
        XCTAssertEqual(successStore.completedStreamCount, 1)

        // 2. Model error does NOT increment completedStreamCount.
        let modelErrorTransport = ChatTransportStub(plans: [.modelError])
        let modelErrorStore = ChatStore(
            transport: modelErrorTransport,
            cache: nil,
            pendingRuns: pendingStore,
            ownerUserId: { owner.value },
            conversationId: "conv-model-error",
            defaults: defaults,
            onSessionExpired: {}
        )
        modelErrorStore.send(text: "模型报错")
        await waitUntil { modelErrorStore.lastModelError != nil && modelErrorStore.streamPhase == .idle }
        XCTAssertEqual(modelErrorStore.completedStreamCount, 0)

        // 3. Incomplete terminal status does NOT increment completedStreamCount.
        let incompleteTransport = ChatTransportStub(plans: [.incomplete])
        let incompleteStore = ChatStore(
            transport: incompleteTransport,
            cache: nil,
            pendingRuns: pendingStore,
            ownerUserId: { owner.value },
            conversationId: "conv-incomplete",
            defaults: defaults,
            onSessionExpired: {}
        )
        incompleteStore.send(text: "未完成")
        await waitUntil { incompleteStore.lastModelError != nil && incompleteStore.streamPhase == .idle }
        XCTAssertEqual(incompleteStore.completedStreamCount, 0)

        // 4. Transport failure does NOT increment completedStreamCount.
        let failureTransport = ChatTransportStub(plans: [.failure])
        let failureStore = ChatStore(
            transport: failureTransport,
            cache: nil,
            pendingRuns: pendingStore,
            ownerUserId: { owner.value },
            conversationId: "conv-failure",
            defaults: defaults,
            onSessionExpired: {}
        )
        failureStore.send(text: "断网失败")
        await waitUntil { failureStore.streamPhase == .failed }
        XCTAssertEqual(failureStore.completedStreamCount, 0)

        // 5. User-cancelled stream does NOT increment completedStreamCount.
        let cancelTransport = ChatTransportStub(plans: [.partialHeld])
        cancelTransport.cancelBehavior = .emitCancelledDone
        let cancelStore = ChatStore(
            transport: cancelTransport,
            cache: nil,
            pendingRuns: pendingStore,
            ownerUserId: { owner.value },
            conversationId: "conv-cancel",
            defaults: defaults,
            onSessionExpired: {}
        )
        cancelStore.send(text: "中途停止")
        await waitUntil { cancelStore.streamPhase == .streaming }
        await cancelStore.stopStreaming()
        await waitUntil { cancelStore.streamPhase == .idle && !cancelStore.isReconcilingRun }
        XCTAssertEqual(cancelStore.completedStreamCount, 0)

        // 6. Backgrounding mid-stream does NOT increment completedStreamCount.
        let backgroundTransport = ChatTransportStub(plans: [.partialHeld])
        let backgroundStore = ChatStore(
            transport: backgroundTransport,
            cache: nil,
            pendingRuns: pendingStore,
            ownerUserId: { owner.value },
            conversationId: "conv-bg",
            defaults: defaults,
            onSessionExpired: {}
        )
        backgroundStore.send(text: "切后台")
        await waitUntil { backgroundStore.streamPhase == .streaming }
        backgroundStore.handleBecameInactive()
        XCTAssertEqual(backgroundStore.streamPhase, .idle)
        XCTAssertEqual(backgroundStore.completedStreamCount, 0)
    }

    private func waitUntil(
        _ condition: @escaping @MainActor () -> Bool,
        file: StaticString = #filePath,
        line: UInt = #line
    ) async {
        for _ in 0..<100 {
            if condition() { return }
            try? await Task.sleep(for: .milliseconds(10))
        }
        XCTFail("condition was not met", file: file, line: line)
    }
}

@MainActor
private final class Owner {
    var value: String

    init(_ value: String) {
        self.value = value
    }
}

private final class ChatTransportStub: ChatTransporting, @unchecked Sendable {
    enum Plan {
        case failure
        case success
        case held
        case modelError
        case incomplete
        case partialHeld
        case partialFailure
        case partialReplay
        case partialModelError
        case thinkingAndReply
    }

    struct StreamCall: Equatable {
        let userMessageId: String
        let assistantMessageId: String
        let idempotencyKey: String
    }

    enum CancelBehavior {
        case emitCancelledDone
        case returnTerminal(String)
        case fail(APIError)
    }

    private let lock = NSLock()
    private var plans: [Plan]
    private var heldContinuation: AsyncThrowingStream<RunEvent, any Error>.Continuation?
    private var heldAssistantId: String?
    private var heldNextEventId = 3
    private var historyMessages: [Components.Schemas.StoredMessageResponse] = []
    private var listMessagesError: APIError?
    private var checkCancellationOnListMessages = false
    private var cancellationErrorCount = 0
    private var shouldSuspendNextListMessages = false
    private var listMessagesContinuation: CheckedContinuation<APIError?, Never>?
    private var historyHasMore = false
    private var historyNextCursor: String?
    private var holdCursorListMessages = false
    private var heldCursorContinuations: [CheckedContinuation<APIError?, Never>] = []
    private(set) var streamCalls: [StreamCall] = []
    private(set) var streamTexts: [String] = []
    private(set) var cancelCalls: [String] = []
    private(set) var deleteFromCalls: [String] = []
    private var recordedBranchHeadCalls: [String?] = []
    private var recordedCancelledBranchHeads: [String?] = []
    private var shouldSuspendNextBranchHead = false
    private var branchHeadContinuation: CheckedContinuation<Void, any Error>?
    private var suspendedBranchHeadMessageId: String?
    var cancelBehavior: CancelBehavior = .returnTerminal("cancelled")

    var branchHeadUpdateCalls: [String?] {
        lock.withLock { recordedBranchHeadCalls }
    }

    var cancelledBranchHeadUpdates: [String?] {
        lock.withLock { recordedCancelledBranchHeads }
    }

    var isBranchHeadUpdateSuspended: Bool {
        lock.withLock { branchHeadContinuation != nil }
    }

    func suspendNextBranchHeadUpdate() {
        lock.withLock { shouldSuspendNextBranchHead = true }
    }

    func resetBranchHeadTracking() {
        lock.withLock {
            recordedBranchHeadCalls.removeAll()
            recordedCancelledBranchHeads.removeAll()
            shouldSuspendNextBranchHead = false
        }
    }

    var listMessagesCancellationErrors: Int {
        lock.withLock { cancellationErrorCount }
    }

    var isListMessagesSuspended: Bool {
        lock.withLock { listMessagesContinuation != nil }
    }

    var pendingCursorListCount: Int {
        lock.withLock { heldCursorContinuations.count }
    }

    func setHistoryPagination(hasMore: Bool, nextCursor: String?) {
        lock.withLock {
            historyHasMore = hasMore
            historyNextCursor = nextCursor
        }
    }

    func setHoldCursorListMessages(_ enabled: Bool) {
        lock.withLock { holdCursorListMessages = enabled }
    }

    func resumeOldestCursorListMessages(error: APIError? = nil) {
        let continuation: CheckedContinuation<APIError?, Never>? = lock.withLock {
            guard !heldCursorContinuations.isEmpty else { return nil }
            return heldCursorContinuations.removeFirst()
        }
        continuation?.resume(returning: error)
    }

    init(plans: [Plan]) {
        self.plans = plans
    }

    func setHistoryMessages(_ messages: [Components.Schemas.StoredMessageResponse]) {
        lock.lock()
        historyMessages = messages
        lock.unlock()
    }

    func setListMessagesError(_ error: APIError?) {
        lock.lock()
        listMessagesError = error
        lock.unlock()
    }

    func setCheckCancellationOnListMessages(_ enabled: Bool) {
        lock.withLock { checkCancellationOnListMessages = enabled }
    }

    func suspendNextListMessages() {
        lock.withLock { shouldSuspendNextListMessages = true }
    }

    func resumeSuspendedListMessages(error: APIError? = nil) {
        let continuation: CheckedContinuation<APIError?, Never>? = lock.withLock {
            let cont = listMessagesContinuation
            listMessagesContinuation = nil
            return cont
        }
        continuation?.resume(returning: error)
    }

    func listMessages(
        conversationId _: String,
        cursor: String?,
        limit _: Int32?,
        order _: Components.Schemas.MessageHistoryOrder?
    ) async throws -> Components.Schemas.MessageHistoryResponse {
        let (shouldCheckCancellation, shouldSuspend, shouldHoldCursor) = lock.withLock {
            let suspend = shouldSuspendNextListMessages
            shouldSuspendNextListMessages = false
            return (checkCancellationOnListMessages, suspend, cursor != nil && holdCursorListMessages)
        }
        if shouldCheckCancellation {
            do {
                try Task.checkCancellation()
            } catch {
                lock.withLock { cancellationErrorCount += 1 }
                throw error
            }
        }
        if shouldHoldCursor {
            let resumedError = await withCheckedContinuation { continuation in
                lock.withLock { heldCursorContinuations.append(continuation) }
            }
            if let resumedError { throw resumedError }
        }
        if shouldSuspend {
            let resumedError = await withCheckedContinuation { continuation in
                lock.withLock { listMessagesContinuation = continuation }
            }
            if let resumedError { throw resumedError }
        }
        let (items, error, hasMore, nextCursor) = lock.withLock {
            (historyMessages, listMessagesError, historyHasMore, historyNextCursor)
        }
        if let error { throw error }
        return Components.Schemas.MessageHistoryResponse(
            hasMore: hasMore,
            headId: items.last?.id,
            messages: items.reversed(),
            nextCursor: nextCursor
        )
    }

    func uploadFile(data _: Data, filename _: String) async throws -> Components.Schemas.MediaAssetResponse {
        throw APIError.transport("upload not used in recovery test")
    }

    func mediaURL(forMediaId _: String) -> URL {
        URL(string: "https://example.invalid/media")!
    }

    func streamRun(
        conversationId _: String,
        parts: [Components.Schemas.MessagePart],
        parentId _: String?,
        userMessageId: String,
        assistantMessageId: String,
        idempotencyKey: String,
        onReconnect _: (@Sendable (Int, Int) -> Void)?
    ) -> AsyncThrowingStream<RunEvent, any Error> {
        lock.lock()
        let plan = plans.isEmpty ? .failure : plans.removeFirst()
        streamCalls.append(StreamCall(
            userMessageId: userMessageId,
            assistantMessageId: assistantMessageId,
            idempotencyKey: idempotencyKey
        ))
        streamTexts.append(parts.compactMap(\.textValue).joined(separator: "\n"))
        lock.unlock()

        return AsyncThrowingStream { continuation in
            func event(_ id: Int, _ type: String, _ fields: [String: JSONValue] = [:]) -> RunEvent {
                RunEvent(eventId: id, type: type, data: .object(fields.merging(["message_id": .string(assistantMessageId)]) { _, right in right }))
            }
            func done(_ id: Int, error: Bool = false) -> RunEvent {
                event(id, "done", ["status":.string(error ? "error" : "complete"), "finishReason":.string(error ? "error" : "stop")])
            }
            switch plan {
            case .failure:
                continuation.finish(throwing: APIError.transport("测试断线"))
            case .success:
                continuation.yield(event(1, "message_start"))
                continuation.yield(done(2))
                continuation.finish()
            case .held:
                lock.lock()
                heldContinuation = continuation
                heldAssistantId = assistantMessageId
                heldNextEventId = 1
                lock.unlock()
            case .modelError:
                continuation.yield(event(1, "message_start"))
                continuation.yield(event(2, "error", ["error":.string("模型失败")]))
                continuation.yield(done(3, error: true))
                continuation.finish()
            case .incomplete:
                continuation.yield(event(1, "message_start"))
                continuation.yield(event(2, "content_chunk", ["content": .string("半截回复")]))
                continuation.yield(event(3, "done", ["status": .string("incomplete"), "finishReason": .string("length")]))
                continuation.finish()
            case .thinkingAndReply:
                continuation.yield(event(1, "message_start"))
                continuation.yield(event(2, "thinking_chunk", ["content": .string("先想一想…")]))
                continuation.yield(event(3, "thinking_chunk", ["content": .string("再组织回复。")]))
                continuation.yield(event(4, "content_chunk", ["content": .string("你好呀！")]))
                continuation.yield(done(5))
                continuation.finish()
            case .partialHeld, .partialFailure, .partialReplay, .partialModelError:
                continuation.yield(event(1, "message_start"))
                continuation.yield(event(2, "content_chunk", ["content":.string("第一段👋")]))
                switch plan {
                case .partialHeld:
                    lock.lock()
                    heldContinuation = continuation
                    heldAssistantId = assistantMessageId
                    heldNextEventId = 3
                    lock.unlock()
                case .partialFailure:
                    continuation.finish(throwing: APIError.transport("部分正文后断线"))
                case .partialReplay:
                    continuation.yield(event(3, "content_chunk", ["content":.string("\n**下一段**")]))
                    continuation.yield(done(4))
                    continuation.finish()
                case .partialModelError:
                    continuation.yield(event(3, "error", ["error":.string("模型中途失败")]))
                    continuation.yield(done(4, error: true))
                    continuation.finish()
                default: preconditionFailure("unreachable test plan")
                }
            }
        }
    }

    func finishHeldStream() {
        lock.lock()
        let continuation = heldContinuation
        heldContinuation = nil
        lock.unlock()
        continuation?.finish(throwing: APIError.transport("账号已切换"))
    }

    func updateBranchHead(conversationId _: String, messageId: String?) async throws {
        try Task.checkCancellation()
        let shouldSuspend = lock.withLock {
            recordedBranchHeadCalls.append(messageId)
            let suspend = shouldSuspendNextBranchHead
            shouldSuspendNextBranchHead = false
            return suspend
        }
        guard shouldSuspend else { return }
        try await withTaskCancellationHandler {
            try await withCheckedThrowingContinuation { continuation in
                let alreadyCancelled = lock.withLock { () -> Bool in
                    if Task.isCancelled {
                        recordedCancelledBranchHeads.append(messageId)
                        return true
                    }
                    branchHeadContinuation = continuation
                    suspendedBranchHeadMessageId = messageId
                    return false
                }
                if alreadyCancelled {
                    continuation.resume(throwing: CancellationError())
                }
            }
        } onCancel: {
            let cont: CheckedContinuation<Void, any Error>? = lock.withLock {
                let current = branchHeadContinuation
                branchHeadContinuation = nil
                if current != nil {
                    recordedCancelledBranchHeads.append(suspendedBranchHeadMessageId)
                    suspendedBranchHeadMessageId = nil
                }
                return current
            }
            cont?.resume(throwing: CancellationError())
        }
    }

    func editMessage(
        conversationId _: String,
        messageId _: String,
        parts _: [Components.Schemas.MessagePart]
    ) async throws -> Components.Schemas.StoredMessageResponse {
        throw APIError.transport("edit not used in recovery test")
    }

    func upsertMessage(
        conversationId _: String,
        messageId _: String,
        parentId _: String?,
        parts _: [Components.Schemas.MessagePart]
    ) async throws -> Components.Schemas.StoredMessageResponse {
        throw APIError.transport("upsert not used in recovery test")
    }

    func deleteMessage(conversationId _: String, messageId _: String) async throws {}

    @discardableResult
    func deleteMessagesFrom(conversationId _: String, messageId: String) async throws -> Int {
        lock.withLock {
            deleteFromCalls.append(messageId)
            let before = historyMessages.count
            if let idx = historyMessages.firstIndex(where: { $0.id == messageId }) {
                historyMessages.removeSubrange(idx...)
            }
            return max(before - historyMessages.count, 1)
        }
    }

    @discardableResult
    func cancelRun(conversationId _: String, assistantMessageId: String) async throws -> String {
        let (behavior, continuation, nextId) = lock.withLock {
            cancelCalls.append(assistantMessageId)
            return (cancelBehavior, heldContinuation, heldNextEventId)
        }

        switch behavior {
        case .emitCancelledDone:
            continuation?.yield(RunEvent(
                eventId: nextId,
                type: "done",
                data: .object([
                    "message_id": .string(assistantMessageId),
                    "status": .string("cancelled"),
                    "finishReason": .string("cancelled"),
                ])
            ))
            continuation?.finish()
            return "cancel_requested"
        case let .returnTerminal(status):
            return status
        case let .fail(error):
            throw error
        }
    }

    func searchConversationMessages(
        conversationId _: String,
        q _: String,
        limit _: Int32?
    ) async throws -> Components.Schemas.ConversationMessageSearchResponse {
        .init(items: [], totalMatches: 0)
    }

    func setMessageBookmark(
        conversationId _: String,
        messageId _: String,
        bookmarked _: Bool
    ) async throws -> Components.Schemas.StoredMessageResponse {
        throw APIError.transport("bookmark not used in recovery test")
    }

    func listBookmarkedMessages(
        conversationId _: String,
        limit _: Int32?
    ) async throws -> Components.Schemas.ConversationBookmarksResponse {
        .init(items: [])
    }
}
