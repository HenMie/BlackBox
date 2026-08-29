import XCTest
import Networking
import Persistence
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
    }

    struct StreamCall: Equatable {
        let userMessageId: String
        let assistantMessageId: String
        let idempotencyKey: String
    }

    private let lock = NSLock()
    private var plans: [Plan]
    private var heldContinuation: AsyncThrowingStream<RunEvent, any Error>.Continuation?
    private(set) var streamCalls: [StreamCall] = []

    init(plans: [Plan]) {
        self.plans = plans
    }

    func listMessages(
        conversationId _: String,
        cursor _: String?,
        limit _: Int32?,
        order _: Components.Schemas.MessageHistoryOrder?
    ) async throws -> Components.Schemas.MessageHistoryResponse {
        Components.Schemas.MessageHistoryResponse(hasMore: false, messages: [])
    }

    func uploadFile(data _: Data, filename _: String) async throws -> Components.Schemas.MediaAssetResponse {
        throw APIError.transport("upload not used in recovery test")
    }

    func mediaURL(forMediaId _: String) -> URL {
        URL(string: "https://example.invalid/media")!
    }

    func streamRun(
        conversationId _: String,
        parts _: [Components.Schemas.MessagePart],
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
        lock.unlock()

        return AsyncThrowingStream { continuation in
            switch plan {
            case .failure:
                continuation.finish(throwing: APIError.transport("测试断线"))
            case .success:
                continuation.yield(RunEvent(eventId: 1, type: "done", data: nil))
                continuation.finish()
            case .held:
                lock.lock()
                heldContinuation = continuation
                lock.unlock()
            case .modelError:
                continuation.yield(RunEvent(eventId: 1, type: "error", data: nil))
                continuation.yield(RunEvent(eventId: 2, type: "done", data: nil))
                continuation.finish()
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

    func updateBranchHead(conversationId _: String, messageId _: String?) async throws {}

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
}
