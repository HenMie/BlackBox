import XCTest
import SwiftData
import Persistence
@testable import BlackBox

@MainActor
final class MomentCommentDraftTests: XCTestCase {
    private let scope = MomentCommentScope(server: "server-a", userId: "user-a", momentId: "moment-a", profileId: "profile-a")

    func testUnconfirmedCommentRestoresOriginalKeyAndIdentityAfterStoreRecreation() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        var sent: [PendingMomentComment] = []
        let first = MomentCommentDraftStore(scope: scope, persistence: SwiftDataMomentCommentDrafts(container: container)) { _, request in
            sent.append(request)
            return false
        }
        first.edit("第一次评论")
        await first.send()
        let pending = try XCTUnwrap(first.pending.first)
        let restored = MomentCommentDraftStore(scope: scope, persistence: SwiftDataMomentCommentDrafts(container: container)) { actualScope, request in
            XCTAssertEqual(actualScope, self.scope)
            sent.append(request)
            return true
        }
        XCTAssertEqual(restored.text, "第一次评论")
        XCTAssertEqual(restored.pending, [pending])

        await restored.send()

        XCTAssertEqual(sent.map(\.id), [pending.id, pending.id])
        XCTAssertEqual(sent.map(\.content), ["第一次评论", "第一次评论"])
        XCTAssertTrue(restored.pending.isEmpty)
        XCTAssertEqual(restored.text, "")
        XCTAssertTrue(try XCTUnwrap(SwiftDataMomentCommentDrafts(container: container).load(scope: scope)).pending.isEmpty)
    }

    func testLateConfirmationDoesNotClearNewDraft() async throws {
        let gate = CommentSendGate()
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let store = MomentCommentDraftStore(scope: scope, persistence: SwiftDataMomentCommentDrafts(container: container)) { _, _ in
            await gate.call()
        }
        store.edit("已发出的评论")
        let send = Task { await store.send() }
        await gate.waitForRequest()
        store.edit("正在写的另一条")
        await gate.finish(true)
        await send.value
        XCTAssertEqual(store.text, "正在写的另一条")
        XCTAssertTrue(store.pending.isEmpty)
    }

    func testLateConfirmationPreservesDraftSavedByAnotherPage() async throws {
        let gate = CommentSendGate()
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let first = MomentCommentDraftStore(scope: scope, persistence: SwiftDataMomentCommentDrafts(container: container)) { _, _ in await gate.call() }
        first.edit("原请求")
        let sending = Task { await first.send() }
        await gate.waitForRequest()
        let second = MomentCommentDraftStore(scope: scope, persistence: SwiftDataMomentCommentDrafts(container: container)) { _, _ in false }
        second.edit("新页面的草稿")
        await gate.finish(true)
        await sending.value
        let persisted = try XCTUnwrap(SwiftDataMomentCommentDrafts(container: container).load(scope: scope))
        XCTAssertEqual(persisted.text, "新页面的草稿")
        XCTAssertTrue(persisted.pending.isEmpty)
        second.load()
        XCTAssertEqual(second.text, "新页面的草稿")
        XCTAssertTrue(second.pending.isEmpty)
    }

    func testDiskReopenMigratesExistingCacheAndPreservesPendingIntent() throws {
        let directory = FileManager.default.temporaryDirectory.appending(path: "comment-draft-\(UUID().uuidString)")
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        addTeardownBlock { try FileManager.default.removeItem(at: directory) }
        let url = directory.appending(path: "cache.store")
        try seedOldCache(at: url)
        let schema = Schema([CachedConversation.self, CachedMessage.self, CachedCharacter.self,
            CursorStore.self, PendingRun.self, CachedMomentCommentDraft.self])
        let intent = PendingMomentComment(id: "persisted-key", content: "跨进程请求", draftRevision: "revision")
        let draft = MomentCommentDraft(scope: scope, text: intent.content, revision: "revision", pending: [intent])
        try writeDraft(draft, schema: schema, at: url)
        let reopened = try ModelContainer(for: schema, configurations: [ModelConfiguration(schema: schema, url: url)])
        XCTAssertEqual(try SwiftDataMomentCommentDrafts(container: reopened).load(scope: scope), draft)
        let rows = try ModelContext(reopened).fetch(FetchDescriptor<CursorStore>())
        XCTAssertEqual(rows.first?.nextCursor, "old-cursor")
    }

    private func seedOldCache(at url: URL) throws {
        let schema = Schema([CachedConversation.self, CachedMessage.self, CachedCharacter.self, CursorStore.self, PendingRun.self])
        let container = try ModelContainer(for: schema, configurations: [ModelConfiguration(schema: schema, url: url)])
        let context = ModelContext(container)
        context.insert(CursorStore(listKey: "conversations", nextCursor: "old-cursor"))
        try context.save()
    }

    private func writeDraft(_ draft: MomentCommentDraft, schema: Schema, at url: URL) throws {
        let container = try ModelContainer(for: schema, configurations: [ModelConfiguration(schema: schema, url: url)])
        try SwiftDataMomentCommentDrafts(container: container).save(draft)
    }

    func testEditingAfterFailurePreservesOriginalReplayAndNewDraft() async throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        var requests: [PendingMomentComment] = []
        let store = MomentCommentDraftStore(scope: scope, persistence: SwiftDataMomentCommentDrafts(container: container)) { _, request in
            requests.append(request)
            return requests.count > 1
        }
        store.edit("原评论")
        await store.send()
        let original = try XCTUnwrap(store.pending.first)
        store.edit("另一份草稿")

        await store.retry(original)

        XCTAssertEqual(requests, [original, original])
        XCTAssertEqual(store.text, "另一份草稿")
    }

    func testAllOwnershipDimensionsAreIsolatedInSameContainer() throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let persistence = SwiftDataMomentCommentDrafts(container: container)
        let scopes = [scope,
            MomentCommentScope(server: "server-b", userId: "user-a", momentId: "moment-a", profileId: "profile-a"),
            MomentCommentScope(server: "server-a", userId: "user-b", momentId: "moment-a", profileId: "profile-a"),
            MomentCommentScope(server: "server-a", userId: "user-a", momentId: "moment-b", profileId: "profile-a"),
            MomentCommentScope(server: "server-a", userId: "user-a", momentId: "moment-a", profileId: "profile-b")]
        for (index, scope) in scopes.enumerated() {
            let store = MomentCommentDraftStore(scope: scope, persistence: persistence) { _, _ in XCTFail("Must not send"); return false }
            store.edit("草稿\(index)")
        }
        let fresh = SwiftDataMomentCommentDrafts(container: container)
        for (index, scope) in scopes.enumerated() {
            XCTAssertEqual(try fresh.load(scope: scope)?.text, "草稿\(index)")
        }
    }

    func testSaveFailurePreventsSendingAndPreservesEditableText() async {
        let persistence = FailingCommentDraftPersistence()
        var calls = 0
        let store = MomentCommentDraftStore(scope: scope, persistence: persistence) { _, _ in calls += 1; return true }
        store.edit("不能丢掉")
        await store.send()
        XCTAssertEqual(calls, 0)
        XCTAssertEqual(store.text, "不能丢掉")
        XCTAssertNotNil(store.storageError)
        persistence.failSave = false
        await store.send()
        XCTAssertEqual(calls, 1)
        XCTAssertTrue(store.pending.isEmpty)
    }

    func testDuplicateSendWhileInFlightUsesOneRequest() async throws {
        let gate = CommentSendGate()
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        var calls = 0
        let store = MomentCommentDraftStore(scope: scope, persistence: SwiftDataMomentCommentDrafts(container: container)) { _, _ in
            calls += 1
            return await gate.call()
        }
        store.edit("只提交一次")
        let first = Task { await store.send() }
        await gate.waitForRequest()
        await store.send()
        XCTAssertEqual(calls, 1)
        XCTAssertEqual(store.pending.count, 1)
        await gate.finish(true)
        await first.value
    }

    func testCorruptStorageIsVisibleAndNotOverwritten() throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let context = ModelContext(container)
        context.insert(CachedMomentCommentDraft(id: scope.key, payload: Data("invalid".utf8)))
        try context.save()
        let store = MomentCommentDraftStore(scope: scope, persistence: SwiftDataMomentCommentDrafts(container: container)) { _, _ in false }
        XCTAssertFalse(store.isLoaded)
        XCTAssertNotNil(store.storageError)
        store.edit("覆盖内容")
        XCTAssertThrowsError(try SwiftDataMomentCommentDrafts(container: container).load(scope: scope))
    }
}

@MainActor
private final class FailingCommentDraftPersistence: MomentCommentDraftPersisting {
    var failSave = true
    func load(scope: MomentCommentScope) throws -> MomentCommentDraft? { nil }
    func save(_ draft: MomentCommentDraft) throws {
        if failSave { throw CocoaError(.fileWriteOutOfSpace) }
    }
}

private actor CommentSendGate {
    private var request: CheckedContinuation<Bool, Never>?
    private var observer: CheckedContinuation<Void, Never>?
    func call() async -> Bool {
        await withCheckedContinuation {
            request = $0
            observer?.resume()
            observer = nil
        }
    }
    func waitForRequest() async {
        if request != nil { return }
        await withCheckedContinuation { observer = $0 }
    }
    func finish(_ result: Bool) {
        request?.resume(returning: result)
        request = nil
    }
}
