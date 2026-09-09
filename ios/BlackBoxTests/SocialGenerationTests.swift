import XCTest
import Networking
import Persistence
import SwiftData
@testable import BlackBox

@MainActor
final class SocialGenerationTests: XCTestCase {
    private let scope = SocialGenerationScope(server: "https://server-a.example", userId: "user-a", characterId: "character-a", kind: .moment)

    func testLostResponseRestoresSameRequestWithoutAutomaticResubmit() async throws {
        let client = GenerationTestClient()
        client.failSubmit = true
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let persistence = SwiftDataSocialGenerationIntents(container: container)
        let first = makeStore(client, persistence)
        first.loadLocal()
        await first.submit()
        let original = try XCTUnwrap(first.pending.first)
        XCTAssertNotNil(first.errorMessage)

        let restored = makeStore(client, persistence)
        restored.loadLocal()
        await restored.refresh()
        XCTAssertEqual(client.keys, [original.id])
        XCTAssertEqual(restored.pending, [original])
        client.failSubmit = false
        await restored.resend(original)
        XCTAssertEqual(client.keys, [original.id, original.id])
        XCTAssertTrue(restored.pending.isEmpty)
        XCTAssertEqual(restored.tasks.count, 1)
        XCTAssertEqual(try persistence.load(scope: scope).first?.task?.id, "task")
    }

    func testLocalWriteFailurePreventsRequestAndReadFailurePreventsOverwrite() async {
        let client = GenerationTestClient()
        let persistence = GenerationTestPersistence()
        persistence.failSave = true
        let store = makeStore(client, persistence)
        store.loadLocal()
        await store.submit()
        XCTAssertNotNil(store.storageError)
        XCTAssertTrue(client.keys.isEmpty)
        persistence.failRead = true
        store.loadLocal()
        XCTAssertFalse(store.isLoaded)
        await store.submit()
        XCTAssertTrue(client.keys.isEmpty)
    }

    func testConfirmedResponseWithLocalSaveFailureCanReplayOriginalIntent() async throws {
        let client = GenerationTestClient()
        let persistence = GenerationTestPersistence()
        client.onSubmit = { persistence.failSave = true }
        let store = makeStore(client, persistence)
        store.loadLocal()
        await store.submit()
        XCTAssertEqual(store.tasks.first?.status, .queued)
        XCTAssertNotNil(store.storageError)
        let pending = try XCTUnwrap(store.pending.first)
        persistence.failSave = false
        client.onSubmit = nil
        let restored = makeStore(client, persistence)
        restored.loadLocal()
        await restored.resend(pending)
        XCTAssertEqual(client.keys, [pending.id, pending.id])
        XCTAssertTrue(restored.pending.isEmpty)
    }

    func testDoubleTapAndInFlightTaskReuseDoNotSubmitNewMoment() async {
        let client = GenerationTestClient()
        let store = makeStore(client, GenerationTestPersistence())
        store.loadLocal()
        await store.submit()
        await store.submit()
        XCTAssertEqual(client.keys.count, 1)
        XCTAssertEqual(store.tasks.count, 1)
    }

    func testActiveTaskOutsideFirstPageIsReconciledAfterRestart() async throws {
        let client = GenerationTestClient()
        let persistence = GenerationTestPersistence()
        let store = makeStore(client, persistence)
        store.loadLocal()
        await store.submit()
        client.task.status = .completed
        client.task.resultId = "moment"
        client.task.updatedAt = .now.addingTimeInterval(5)
        let restored = makeStore(client, persistence)
        restored.loadLocal()
        await restored.refresh()
        XCTAssertEqual(client.readIds, ["task"])
        XCTAssertEqual(restored.tasks.first?.status, .completed)
        XCTAssertEqual(restored.tasks.first?.resultId, "moment")
        XCTAssertFalse(restored.hasActiveTasks)
        XCTAssertEqual(client.keys.count, 1)
    }

    func testUncertainAndSkippedTasksAreNotRetriedAndFailureUsesOriginalTask() async {
        let client = GenerationTestClient()
        let store = makeStore(client, GenerationTestPersistence())
        for status in [Components.Schemas.SocialTaskStatus.uncertain, .skipped, .completed] {
            var task = client.task
            task.status = status
            task.retryable = true
            await store.retry(task)
        }
        XCTAssertTrue(client.retryIds.isEmpty)
        var failed = client.task
        failed.status = .failed
        failed.retryable = true
        await store.retry(failed)
        XCTAssertEqual(client.retryIds, [failed.id])
        XCTAssertTrue(client.keys.isEmpty)
    }

    func testExistingDiaryOpensWithoutGenerationAndAbsentDateIsPreserved() async {
        let client = GenerationTestClient()
        let diaryScope = SocialGenerationScope(server: scope.server, userId: scope.userId, characterId: scope.characterId, kind: .diary)
        let store = SocialGenerationStore(scope: diaryScope, client: client, persistence: GenerationTestPersistence(), onSessionExpired: {})
        store.loadLocal()
        client.existingDiary = .init(characterId: scope.characterId, content: "已有正文", createdAt: .now,
                                    entryDate: "2026-09-01", id: "entry", memorySyncStatus: "completed", scope: "character", userId: scope.userId)
        await store.writeDiary(date: "2026-09-01")
        XCTAssertEqual(store.openedDiary?.id, "entry")
        XCTAssertTrue(client.keys.isEmpty)
        client.existingDiary = nil
        await store.writeDiary(date: "2026-08-30")
        XCTAssertEqual(client.dates, ["2026-08-30"])
        XCTAssertEqual(store.tasks.first?.targetDate, "2026-08-30")
    }

    func testDiaryReadOutageDoesNotBecomeMissingDiary() async {
        let client = GenerationTestClient()
        client.failDiaryRead = true
        let store = makeStore(client, GenerationTestPersistence())
        store.loadLocal()
        await store.writeDiary(date: "2026-09-01")
        XCTAssertNotNil(store.errorMessage)
        XCTAssertTrue(client.keys.isEmpty)
    }

    func testAllScopeDimensionsStayIsolatedOnDisk() throws {
        let directory = FileManager.default.temporaryDirectory.appending(path: "generation-\(UUID().uuidString)")
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        addTeardownBlock { try FileManager.default.removeItem(at: directory) }
        let url = directory.appending(path: "cache.store")
        try seedOldCache(url)
        let scopes = [scope,
            SocialGenerationScope(server: "https://server-b.example", userId: scope.userId, characterId: scope.characterId, kind: .moment),
            SocialGenerationScope(server: scope.server, userId: "user-b", characterId: scope.characterId, kind: .moment),
            SocialGenerationScope(server: scope.server, userId: scope.userId, characterId: "character-b", kind: .moment),
            SocialGenerationScope(server: scope.server, userId: scope.userId, characterId: scope.characterId, kind: .diary)]
        let schema = Schema([CursorStore.self, CachedSocialGenerationIntent.self])
        try writeIntents(scopes, schema: schema, url: url)
        let reopened = try ModelContainer(for: schema, configurations: [ModelConfiguration(schema: schema, url: url)])
        let persistence = SwiftDataSocialGenerationIntents(container: reopened)
        for scope in scopes {
            let intents = try persistence.load(scope: scope)
            XCTAssertEqual(intents.count, 1)
            XCTAssertEqual(intents.first?.scope, scope)
        }
        XCTAssertEqual(try ModelContext(reopened).fetch(FetchDescriptor<CursorStore>()).first?.nextCursor, "old")
    }

    private func seedOldCache(_ url: URL) throws {
        let schema = Schema([CursorStore.self])
        let container = try ModelContainer(for: schema, configurations: [ModelConfiguration(schema: schema, url: url)])
        let context = ModelContext(container)
        context.insert(CursorStore(listKey: "old", nextCursor: "old"))
        try context.save()
    }

    private func writeIntents(_ scopes: [SocialGenerationScope], schema: Schema, url: URL) throws {
        let container = try ModelContainer(for: schema, configurations: [ModelConfiguration(schema: schema, url: url)])
        let persistence = SwiftDataSocialGenerationIntents(container: container)
        for scope in scopes { try persistence.save(.init(id: "same-key", scope: scope, targetDate: nil, createdAt: .now)) }
    }

    private func makeStore(_ client: GenerationTestClient, _ persistence: any SocialGenerationPersisting) -> SocialGenerationStore {
        SocialGenerationStore(scope: scope, client: client, persistence: persistence, onSessionExpired: {})
    }
}

@MainActor
private final class GenerationTestPersistence: SocialGenerationPersisting {
    var values: [String: SocialGenerationIntent] = [:]
    var failSave = false
    var failRead = false
    func load(scope: SocialGenerationScope) throws -> [SocialGenerationIntent] {
        if failRead { throw CocoaError(.fileReadCorruptFile) }
        return values.values.filter { $0.scope == scope }
    }
    func save(_ intent: SocialGenerationIntent) throws {
        if failSave { throw CocoaError(.fileWriteOutOfSpace) }
        values[intent.scope.key + intent.id] = intent
    }
}

@MainActor
private final class GenerationTestClient: SocialGenerationClient {
    var keys: [String] = []
    var dates: [String] = []
    var readIds: [String] = []
    var retryIds: [String] = []
    var failSubmit = false
    var failDiaryRead = false
    var onSubmit: (() -> Void)?
    var existingDiary: Components.Schemas.DiaryEntryResponse?
    var task = Components.Schemas.SocialGenerationTask(attempt: 0, characterId: "character-a", createdAt: .now,
        id: "task", kind: .moment, retryable: false, status: .queued, updatedAt: .now)

    func diaryEntry(characterId: String, date: String) async throws -> Components.Schemas.DiaryEntryResponse {
        if failDiaryRead { throw URLError(.notConnectedToInternet) }
        guard let existingDiary else { throw APIError.http(statusCode: 404, code: nil, message: "not found", retryable: false) }
        return existingDiary
    }
    func generateDiary(characterId: String, date: String, idempotencyKey: String) async throws -> Components.Schemas.SocialGenerationTask {
        dates.append(date)
        task.kind = .diary
        task.targetDate = date
        return try await generateMoment(characterId: characterId, triggerType: "manual", idempotencyKey: idempotencyKey)
    }
    func generateMoment(characterId: String, triggerType: String, idempotencyKey: String) async throws -> Components.Schemas.SocialGenerationTask {
        keys.append(idempotencyKey)
        onSubmit?()
        if failSubmit { throw URLError(.networkConnectionLost) }
        return task
    }
    func socialTasks(characterId: String?, kind: Components.Schemas.SocialTaskKind?, cursor: String?) async throws -> Components.Schemas.SocialTaskPage {
        .init(hasMore: false, items: [])
    }
    func socialTask(id: String) async throws -> Components.Schemas.SocialGenerationTask { readIds.append(id); return task }
    func retrySocialTask(id: String) async throws -> Components.Schemas.SocialGenerationTask { retryIds.append(id); return task }
}
