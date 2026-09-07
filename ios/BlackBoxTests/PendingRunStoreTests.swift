import XCTest
import Networking
import Persistence
@testable import BlackBox

@MainActor
final class PendingRunStoreTests: XCTestCase {
    func testPendingRunRoundTripPreservesReplayIntent() throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let store = SwiftDataPendingRunStore(container: container)
        let createdAt = Date(timeIntervalSince1970: 1_700_000_000)
        let payload = PendingRunPayload(
            ownerUserId: "user-a",
            conversationId: "conversation-a",
            userMessageId: "message-a",
            assistantMessageId: "assistant-a",
            idempotencyKey: "key-a",
            parentId: "parent-a",
            parts: [.text("跨进程仍要重放"), .sticker(mediaId: "media-a")],
            state: .recovering,
            failureReason: nil,
            createdAt: createdAt,
            updatedAt: createdAt.addingTimeInterval(2),
            progress: ChatRunProgress(text: "已收到👋", lastEventId: 7)
        )

        try store.save(payload)

        XCTAssertEqual(
            try store.pendingRuns(ownerUserId: "user-a", conversationId: "conversation-a"),
            [payload]
        )
    }

    func testSaveUpdatesByIdAndQueriesAreIsolatedByOwnerAndConversation() throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let store = SwiftDataPendingRunStore(container: container)
        let base = PendingRunPayload(
            ownerUserId: "user-a",
            conversationId: "conversation-a",
            userMessageId: "message-a",
            assistantMessageId: "assistant-a",
            idempotencyKey: "key-a",
            parentId: nil,
            parts: [.text("原始请求")],
            state: .pending,
            failureReason: nil,
            createdAt: Date(timeIntervalSince1970: 1_700_000_000),
            updatedAt: Date(timeIntervalSince1970: 1_700_000_000)
        )
        let failed = base.updating(
            state: .needsManualRetry,
            failureReason: "幂等窗口已过期",
            updatedAt: base.updatedAt.addingTimeInterval(4)
        )
        let otherOwner = PendingRunPayload(
            ownerUserId: "user-b",
            conversationId: base.conversationId,
            userMessageId: "message-b",
            assistantMessageId: "assistant-b",
            idempotencyKey: "key-a",
            parentId: nil,
            parts: [.text("另一个账号")],
            state: .pending,
            failureReason: nil,
            createdAt: base.createdAt.addingTimeInterval(1),
            updatedAt: base.updatedAt.addingTimeInterval(1)
        )
        let otherConversation = PendingRunPayload(
            ownerUserId: base.ownerUserId,
            conversationId: "conversation-b",
            userMessageId: "message-c",
            assistantMessageId: "assistant-c",
            idempotencyKey: "key-a",
            parentId: nil,
            parts: [.text("另一个会话")],
            state: .pending,
            failureReason: nil,
            createdAt: base.createdAt.addingTimeInterval(2),
            updatedAt: base.updatedAt.addingTimeInterval(2)
        )

        try store.save(base)
        try store.save(otherOwner)
        try store.save(otherConversation)
        try store.save(failed)

        XCTAssertEqual(
            try store.pendingRuns(ownerUserId: "user-a", conversationId: "conversation-a"),
            [failed]
        )
        XCTAssertEqual(
            try store.pendingRuns(ownerUserId: "user-b", conversationId: "conversation-a"),
            [otherOwner]
        )
        XCTAssertEqual(
            try store.pendingRuns(ownerUserId: "user-a", conversationId: "conversation-b"),
            [otherConversation]
        )

        try store.remove(
            ownerUserId: failed.ownerUserId,
            conversationId: failed.conversationId,
            userMessageId: failed.userMessageId
        )
        XCTAssertTrue(try store.pendingRuns(ownerUserId: "user-a", conversationId: "conversation-a").isEmpty)
    }
}
