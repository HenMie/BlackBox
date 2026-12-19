import Foundation
import Networking
import Persistence
import SwiftData
import XCTest
@testable import BlackBox

@MainActor
final class ConversationListStoreTests: XCTestCase {
    private func makeClient() -> BlackBoxClient {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [ConversationListURLProtocol.self]
        return BlackBoxClient(
            baseURL: URL(string: "https://conversation-list-test.example.invalid")!,
            refreshTokenStorage: InMemoryRefreshTokenStorage(),
            urlSession: URLSession(configuration: configuration)
        )
    }

    private func makeDefaults() -> (UserDefaults, String) {
        let suite = "ConversationListStoreTests.\(UUID().uuidString)"
        let defaults = UserDefaults(suiteName: suite)!
        defaults.removePersistentDomain(forName: suite)
        return (defaults, suite)
    }

    // MARK: - Search & Display Semantics for Custom Titles

    func testSearchMatchesCustomConversationTitleCharacterNameAndLastMessage() async throws {
        let scenario = ConversationListScenario()
        ConversationListURLProtocol.scenario = scenario
        let client = makeClient()
        let (defaults, suite) = makeDefaults()
        defer { defaults.removePersistentDomain(forName: suite) }

        let identity = IdentityStore(client: client, defaults: defaults)
        await identity.load()

        let store = ConversationListStore(
            client: client,
            container: nil,
            identity: identity,
            pins: ConversationPinStore(scope: suite, defaults: defaults),
            readMarks: ConversationReadMarkStore(scope: suite, defaults: defaults),
            defaults: defaults,
            onSessionExpired: {}
        )
        await store.load()

        XCTAssertEqual(store.items.count, 2)

        // Search by renamed custom conversation title
        let byCustomTitle = store.filteredItems(matching: "京都秋游")
        XCTAssertEqual(byCustomTitle.map(\.id), ["conv-1"])
        XCTAssertEqual(byCustomTitle.first?.displayName, "京都秋游计划")
        XCTAssertEqual(byCustomTitle.first?.subtitleCharacterName, "小满")
        XCTAssertEqual(byCustomTitle.first?.resolvedCharacterName, "小满")

        // Search still matches the underlying character name even when renamed
        let byCharacterName = store.filteredItems(matching: "小满")
        XCTAssertEqual(byCharacterName.map(\.id), ["conv-1"])

        // Search matches last message content
        let byMessage = store.filteredItems(matching: "雨声")
        XCTAssertEqual(byMessage.map(\.id), ["conv-2"])

        // Conversation whose title equals character name should NOT show duplicate subtitle
        let second = try XCTUnwrap(store.items.first { $0.id == "conv-2" })
        XCTAssertNil(second.customTitle)
        XCTAssertEqual(second.displayName, "半夏")
        XCTAssertNil(second.subtitleCharacterName)

        // Empty or whitespace query returns all items
        XCTAssertEqual(store.filteredItems(matching: "   ").count, 2)
    }

    func testUpdateTitleSyncsItemsSourceSnapshotsAndSwiftDataCache() async throws {
        let scenario = ConversationListScenario()
        ConversationListURLProtocol.scenario = scenario
        let client = makeClient()
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let (defaults, suite) = makeDefaults()
        defer { defaults.removePersistentDomain(forName: suite) }

        let identity = IdentityStore(client: client, defaults: defaults)
        await identity.load()

        let store = ConversationListStore(
            client: client,
            container: container,
            identity: identity,
            pins: ConversationPinStore(scope: suite, defaults: defaults),
            readMarks: ConversationReadMarkStore(scope: suite, defaults: defaults),
            defaults: defaults,
            onSessionExpired: {}
        )
        await store.load()

        store.updateTitle(conversationId: "conv-2", title: "深夜书房漫谈")
        let updated = try XCTUnwrap(store.items.first { $0.id == "conv-2" })
        XCTAssertEqual(updated.title, "深夜书房漫谈")
        XCTAssertEqual(updated.displayName, "深夜书房漫谈")
        XCTAssertEqual(updated.subtitleCharacterName, "半夏")
        XCTAssertEqual(store.filteredItems(matching: "书房").map(\.id), ["conv-2"])

        let context = ModelContext(container)
        let cachedAfterRename = try context.fetch(FetchDescriptor<CachedConversation>(
            predicate: #Predicate { $0.id == "conv-2" }
        ))
        XCTAssertEqual(cachedAfterRename.first?.title, "深夜书房漫谈")

        // Clearing title restores default character display
        store.updateTitle(conversationId: "conv-2", title: nil)
        let cleared = try XCTUnwrap(store.items.first { $0.id == "conv-2" })
        XCTAssertNil(cleared.title)
        XCTAssertEqual(cleared.displayName, "半夏")
        XCTAssertNil(cleared.subtitleCharacterName)
        let cachedAfterClear = try context.fetch(FetchDescriptor<CachedConversation>(
            predicate: #Predicate { $0.id == "conv-2" }
        ))
        XCTAssertNil(cachedAfterClear.first?.title)
    }

    func testChatHeaderDisplayPairsCustomTitleWithCharacterNameAndStreamingState() {
        let renamed = ChatHeaderDisplay.resolve(
            characterName: "小满",
            conversationTitle: "京都秋游计划",
            isStreaming: false,
            activeIdentityName: nil
        )
        XCTAssertEqual(renamed.title, "京都秋游计划")
        XCTAssertEqual(renamed.subtitle, "小满")
        XCTAssertEqual(renamed.accessibilityLabel, "京都秋游计划，小满")

        let streaming = ChatHeaderDisplay.resolve(
            characterName: "小满",
            conversationTitle: "京都秋游计划",
            isStreaming: true,
            activeIdentityName: "阿宁"
        )
        XCTAssertEqual(streaming.title, "京都秋游计划")
        XCTAssertEqual(streaming.subtitle, "正在输入…")

        let secondaryIdentity = ChatHeaderDisplay.resolve(
            characterName: "小满",
            conversationTitle: "京都秋游计划",
            isStreaming: false,
            activeIdentityName: "阿宁"
        )
        XCTAssertEqual(secondaryIdentity.title, "京都秋游计划")
        XCTAssertEqual(secondaryIdentity.subtitle, "小满 · 以 阿宁 的身份")

        let identicalToCharacter = ChatHeaderDisplay.resolve(
            characterName: "小满",
            conversationTitle: "小满",
            isStreaming: false,
            activeIdentityName: nil
        )
        XCTAssertEqual(identicalToCharacter.title, "小满")
        XCTAssertNil(identicalToCharacter.subtitle)
        XCTAssertEqual(identicalToCharacter.accessibilityLabel, "小满")
    }

    // MARK: - Delete Cascade Cleanup & Source Snapshot Integrity

    func testDeleteRemovesFromSourceSnapshotsAndCascadesLocalPersistence() async throws {
        let scenario = ConversationListScenario()
        ConversationListURLProtocol.scenario = scenario
        let client = makeClient()
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let (defaults, suite) = makeDefaults()
        defer { defaults.removePersistentDomain(forName: suite) }

        let identity = IdentityStore(client: client, defaults: defaults)
        await identity.load()
        XCTAssertEqual(identity.userId, "user-1")

        let store = ConversationListStore(
            client: client,
            container: container,
            identity: identity,
            pins: ConversationPinStore(scope: suite, defaults: defaults),
            readMarks: ConversationReadMarkStore(scope: suite, defaults: defaults),
            defaults: defaults,
            onSessionExpired: {}
        )
        await store.load()
        XCTAssertEqual(Set(store.items.map(\.id)), ["conv-1", "conv-2"])

        // Seed SwiftData CachedMessage + PendingRun + UserDefaults branch choices for both conversations
        // plus another user's PendingRun to prove owner scoping.
        let seedContext = ModelContext(container)
        seedContext.insert(CachedMessage(
            id: "msg-1", conversationId: "conv-1", role: "user", status: "complete",
            formatVersion: 2, textContent: "要被清掉的消息", createdAt: .now, updatedAt: .now
        ))
        seedContext.insert(CachedMessage(
            id: "msg-2", conversationId: "conv-2", role: "user", status: "complete",
            formatVersion: 2, textContent: "另一段对话保留的消息", createdAt: .now, updatedAt: .now
        ))
        seedContext.insert(PendingRun(
            id: "user-1|conv-1|u1", ownerUserId: "user-1", conversationId: "conv-1",
            userMessageId: "u1", assistantMessageId: "a1", idempotencyKey: "k1",
            partsJSON: "[]", state: "failed", createdAt: .now, updatedAt: .now
        ))
        seedContext.insert(PendingRun(
            id: "user-1|conv-2|u2", ownerUserId: "user-1", conversationId: "conv-2",
            userMessageId: "u2", assistantMessageId: "a2", idempotencyKey: "k2",
            partsJSON: "[]", state: "failed", createdAt: .now, updatedAt: .now
        ))
        seedContext.insert(PendingRun(
            id: "other-user|conv-1|u3", ownerUserId: "other-user", conversationId: "conv-1",
            userMessageId: "u3", assistantMessageId: "a3", idempotencyKey: "k3",
            partsJSON: "[]", state: "failed", createdAt: .now, updatedAt: .now
        ))
        try seedContext.save()

        let deletedBranchKey = ChatStore.branchChoicesKey(conversationId: "conv-1")
        let keptBranchKey = ChatStore.branchChoicesKey(conversationId: "conv-2")
        defaults.set(["root": "msg-1"], forKey: deletedBranchKey)
        defaults.set(["root": "msg-2"], forKey: keptBranchKey)

        let target = try XCTUnwrap(store.items.first { $0.id == "conv-1" })
        // Keep network failing after delete so identityDidChange() relies strictly on in-memory sourceConversations.
        await store.delete(target)

        XCTAssertEqual(scenario.deletedConversationIds, ["conv-1"])
        XCTAssertEqual(store.items.map(\.id), ["conv-2"])
        XCTAssertTrue(store.filteredItems(matching: "京都").isEmpty)
        XCTAssertEqual(store.filteredItems(matching: "").map(\.id), ["conv-2"])

        // Re-assembling from sourceConversations (e.g. via identityDidChange with offline refresh) must NOT resurrect conv-1.
        scenario.failListRequests = true
        await store.identityDidChange()
        XCTAssertEqual(store.items.map(\.id), ["conv-2"], "Deleted conversation must be removed from sourceConversations")

        // Verify UserDefaults branch choice cleanup
        XCTAssertNil(defaults.object(forKey: deletedBranchKey))
        XCTAssertEqual(defaults.dictionary(forKey: keptBranchKey) as? [String: String], ["root": "msg-2"])

        // Verify SwiftData cascade cleanup
        let verifyContext = ModelContext(container)
        let remainingConversations = try verifyContext.fetch(FetchDescriptor<CachedConversation>()).map(\.id)
        XCTAssertEqual(remainingConversations, ["conv-2"])

        let remainingMessages = try verifyContext.fetch(FetchDescriptor<CachedMessage>()).map(\.id)
        XCTAssertEqual(remainingMessages, ["msg-2"])

        let remainingPendingRuns = try verifyContext.fetch(FetchDescriptor<PendingRun>()).map(\.id)
        XCTAssertEqual(Set(remainingPendingRuns), ["user-1|conv-2|u2", "other-user|conv-1|u3"])
    }

    func testDraftPreviewReloadDeleteCascadeAndCharacterEditSync() async throws {
        let scenario = ConversationListScenario()
        ConversationListURLProtocol.scenario = scenario
        let client = makeClient()
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let (defaults, suite) = makeDefaults()
        defer { defaults.removePersistentDomain(forName: suite) }

        let identity = IdentityStore(client: client, defaults: defaults)
        await identity.load()
        let serverKey = ServerIdentity.storageKey(for: client.baseURL)
        let draftStore = ChatDraftStore(container: container, serverKey: serverKey, ownerUserId: "user-1")
        draftStore.save(text: "周末\n  记得带伞", conversationId: "conv-1")
        draftStore.save(text: "第二条草稿", conversationId: "conv-2")

        let store = ConversationListStore(
            client: client,
            container: container,
            identity: identity,
            pins: ConversationPinStore(scope: suite, defaults: defaults),
            readMarks: ConversationReadMarkStore(scope: suite, defaults: defaults),
            defaults: defaults,
            serverKey: serverKey,
            onSessionExpired: {}
        )
        await store.load()

        XCTAssertEqual(store.items.first(where: { $0.id == "conv-1" })?.draftPreview, "周末 记得带伞")
        XCTAssertEqual(store.items.first(where: { $0.id == "conv-2" })?.draftPreview, "第二条草稿")

        // Updating draft externally + reloadDrafts() updates list preview immediately
        draftStore.save(text: "   \n  ", conversationId: "conv-2")
        store.reloadDrafts()
        XCTAssertNil(store.items.first(where: { $0.id == "conv-2" })?.draftPreview)

        // Character edit sync updates displayed character name & avatar immediately
        store.updateCharacter(id: "char-1", name: "新小满", avatarUrl: "https://example.invalid/new.png")
        let edited = try XCTUnwrap(store.items.first(where: { $0.id == "conv-1" }))
        XCTAssertEqual(edited.characterName, "新小满")
        XCTAssertEqual(edited.characterAvatarUrl, "https://example.invalid/new.png")
        let cachedCharacter = try ModelContext(container).fetch(FetchDescriptor<CachedCharacter>(
            predicate: #Predicate { $0.id == "char-1" }
        )).first
        XCTAssertEqual(cachedCharacter?.name, "新小满")
        XCTAssertEqual(cachedCharacter?.avatarUrl, "https://example.invalid/new.png")

        // Deleting conversation removes its draft from SwiftData while keeping other records clean
        await store.delete(edited)
        XCTAssertEqual(draftStore.load(conversationId: "conv-1"), "")
    }

    func testFailedDeleteLeavesItemsSourceSnapshotsAndLocalArtifactsUntouched() async throws {
        let scenario = ConversationListScenario()
        ConversationListURLProtocol.scenario = scenario
        let client = makeClient()
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let (defaults, suite) = makeDefaults()
        defer { defaults.removePersistentDomain(forName: suite) }

        let identity = IdentityStore(client: client, defaults: defaults)
        await identity.load()

        let store = ConversationListStore(
            client: client,
            container: container,
            identity: identity,
            pins: ConversationPinStore(scope: suite, defaults: defaults),
            readMarks: ConversationReadMarkStore(scope: suite, defaults: defaults),
            defaults: defaults,
            onSessionExpired: {}
        )
        await store.load()
        XCTAssertEqual(Set(store.items.map(\.id)), ["conv-1", "conv-2"])

        let seedContext = ModelContext(container)
        seedContext.insert(CachedMessage(
            id: "msg-keep", conversationId: "conv-1", role: "user", status: "complete",
            formatVersion: 2, textContent: "删除失败时应保留", createdAt: .now, updatedAt: .now
        ))
        seedContext.insert(PendingRun(
            id: "user-1|conv-1|u-keep", ownerUserId: "user-1", conversationId: "conv-1",
            userMessageId: "u-keep", assistantMessageId: "a-keep", idempotencyKey: "k-keep",
            partsJSON: "[]", state: "failed", createdAt: .now, updatedAt: .now
        ))
        try seedContext.save()

        let branchKey = ChatStore.branchChoicesKey(conversationId: "conv-1")
        defaults.set(["root": "msg-keep"], forKey: branchKey)

        scenario.failDeleteRequests = true
        let target = try XCTUnwrap(store.items.first { $0.id == "conv-1" })
        await store.delete(target)

        XCTAssertEqual(Set(store.items.map(\.id)), ["conv-1", "conv-2"])
        XCTAssertEqual(store.toast?.isError, true)
        XCTAssertEqual(defaults.dictionary(forKey: branchKey) as? [String: String], ["root": "msg-keep"])

        // Confirm sourceConversations also still has conv-1 when re-assembled offline.
        scenario.failListRequests = true
        await store.identityDidChange()
        XCTAssertEqual(Set(store.items.map(\.id)), ["conv-1", "conv-2"])

        let verifyContext = ModelContext(container)
        XCTAssertEqual(Set(try verifyContext.fetch(FetchDescriptor<CachedConversation>()).map(\.id)), ["conv-1", "conv-2"])
        XCTAssertEqual(try verifyContext.fetch(FetchDescriptor<CachedMessage>()).map(\.id), ["msg-keep"])
        XCTAssertEqual(try verifyContext.fetch(FetchDescriptor<PendingRun>()).map(\.id), ["user-1|conv-1|u-keep"])
    }

    func testDeleteWithNilOwnerUserIdDoesNotDeletePendingRunsAcrossOwners() async throws {
        let scenario = ConversationListScenario()
        ConversationListURLProtocol.scenario = scenario
        let client = makeClient()
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let (defaults, suite) = makeDefaults()
        defer { defaults.removePersistentDomain(forName: suite) }

        // Intentionally do NOT load IdentityStore so identity.userId == nil.
        let identity = IdentityStore(client: client, defaults: defaults)
        XCTAssertNil(identity.userId)

        let store = ConversationListStore(
            client: client,
            container: container,
            identity: identity,
            pins: ConversationPinStore(scope: suite, defaults: defaults),
            readMarks: ConversationReadMarkStore(scope: suite, defaults: defaults),
            defaults: defaults,
            onSessionExpired: {}
        )
        await store.load()

        let seedContext = ModelContext(container)
        seedContext.insert(CachedMessage(
            id: "msg-1", conversationId: "conv-1", role: "user", status: "complete",
            formatVersion: 2, textContent: "消息", createdAt: .now, updatedAt: .now
        ))
        seedContext.insert(PendingRun(
            id: "owner-a|conv-1|u1", ownerUserId: "owner-a", conversationId: "conv-1",
            userMessageId: "u1", assistantMessageId: "a1", idempotencyKey: "k1",
            partsJSON: "[]", state: "failed", createdAt: .now, updatedAt: .now
        ))
        seedContext.insert(PendingRun(
            id: "owner-b|conv-1|u2", ownerUserId: "owner-b", conversationId: "conv-1",
            userMessageId: "u2", assistantMessageId: "a2", idempotencyKey: "k2",
            partsJSON: "[]", state: "failed", createdAt: .now, updatedAt: .now
        ))
        try seedContext.save()

        let target = try XCTUnwrap(store.items.first { $0.id == "conv-1" })
        await store.delete(target)

        XCTAssertEqual(store.items.map(\.id), ["conv-2"])
        let verifyContext = ModelContext(container)
        XCTAssertTrue(try verifyContext.fetch(FetchDescriptor<CachedMessage>()).isEmpty)
        let remainingPendingRuns = try verifyContext.fetch(FetchDescriptor<PendingRun>()).map(\.id)
        XCTAssertEqual(
            Set(remainingPendingRuns),
            ["owner-a|conv-1|u1", "owner-b|conv-1|u2"],
            "Nil ownerUserId must never wipe PendingRun rows across owners"
        )
    }
}

nonisolated private final class ConversationListScenario: @unchecked Sendable {
    private let lock = NSLock()
    private var deletedIds: [String] = []
    private var shouldFailList = false
    private var shouldFailDelete = false

    var deletedConversationIds: [String] { lock.withLock { deletedIds } }
    var failListRequests: Bool {
        get { lock.withLock { shouldFailList } }
        set { lock.withLock { shouldFailList = newValue } }
    }
    var failDeleteRequests: Bool {
        get { lock.withLock { shouldFailDelete } }
        set { lock.withLock { shouldFailDelete = newValue } }
    }

    func response(_ request: URLRequest) -> (Int, Data) {
        lock.withLock {
            let method = request.httpMethod ?? "GET"
            let path = request.url?.path ?? ""

            if path == "/api/v1/auth/me" && method == "GET" {
                let json = """
                {
                  "id": "user-1",
                  "email": "user@example.com",
                  "username": "默认身份",
                  "timezone": "Asia/Shanghai",
                  "display_settings": {"font_scale": "md", "chat_timestamp_format": "time_only", "theme_preset": "warm_gold"},
                  "status": "active",
                  "role": "user",
                  "last_online_at": null,
                  "bark_url": null,
                  "bark_enabled": false,
                  "bark_notify_chat": true
                }
                """
                return (200, Data(json.utf8))
            }

            if path == "/api/v1/user-profiles" && method == "GET" {
                let json = """
                [
                  {
                    "id": "profile-default",
                    "username": "默认身份",
                    "avatar_url": null,
                    "persona": null,
                    "signature": null,
                    "birthday": null,
                    "is_default": true,
                    "created_at": "2026-03-01T00:00:00Z",
                    "updated_at": "2026-03-15T00:00:00Z"
                  }
                ]
                """
                return (200, Data(json.utf8))
            }

            if path == "/api/v1/characters" && method == "GET" {
                if shouldFailList {
                    return (503, Data(#"{"code":"unavailable","message":"offline","retryable":true}"#.utf8))
                }
                let json = """
                [
                  {
                    "id": "char-1",
                    "created_at": "2026-03-01T00:00:00Z",
                    "updated_at": "2026-03-15T00:00:00Z",
                    "name": "小满",
                    "avatar_url": null,
                    "is_default": false,
                    "memory_enabled": true,
                    "diary_enabled": true,
                    "diary_auto_rule": {},
                    "moment_enabled": true,
                    "moment_auto_rule": {},
                    "festivals_enabled": true
                  },
                  {
                    "id": "char-2",
                    "created_at": "2026-03-02T00:00:00Z",
                    "updated_at": "2026-03-15T00:00:00Z",
                    "name": "半夏",
                    "avatar_url": null,
                    "is_default": false,
                    "memory_enabled": true,
                    "diary_enabled": true,
                    "diary_auto_rule": {},
                    "moment_enabled": true,
                    "moment_auto_rule": {},
                    "festivals_enabled": true
                  }
                ]
                """
                return (200, Data(json.utf8))
            }

            if path == "/api/v1/conversations" && method == "GET" {
                if shouldFailList {
                    return (503, Data(#"{"code":"unavailable","message":"offline","retryable":true}"#.utf8))
                }
                let json = """
                {
                  "items": [
                    {
                      "id": "conv-1",
                      "created_at": "2026-03-10T00:00:00Z",
                      "updated_at": "2026-03-15T12:00:00Z",
                      "character_id": "char-1",
                      "status": "active",
                      "user_profile_id": "profile-default",
                      "user_profile_name": "默认身份",
                      "title": "京都秋游计划",
                      "last_message_content": "先订好岚山附近的小茶馆",
                      "message_count": 4,
                      "generation_config": {"max_tokens": 4096, "thinking_mode": "auto"},
                      "model_available": true
                    },
                    {
                      "id": "conv-2",
                      "created_at": "2026-03-11T00:00:00Z",
                      "updated_at": "2026-03-15T11:00:00Z",
                      "character_id": "char-2",
                      "status": "active",
                      "user_profile_id": "profile-default",
                      "user_profile_name": "默认身份",
                      "title": "半夏",
                      "last_message_content": "今晚窗外有细碎的雨声",
                      "message_count": 2,
                      "generation_config": {"max_tokens": 4096, "thinking_mode": "auto"},
                      "model_available": true
                    }
                  ],
                  "has_more": false,
                  "next_cursor": null
                }
                """
                return (200, Data(json.utf8))
            }

            if path.hasPrefix("/api/v1/conversations/") && method == "DELETE" {
                if shouldFailDelete {
                    return (500, Data(#"{"code":"internal_error","message":"delete failed","retryable":true}"#.utf8))
                }
                let id = String(path.dropFirst("/api/v1/conversations/".count))
                deletedIds.append(id)
                return (204, Data())
            }

            return (404, Data(#"{"code":"not_found","message":"unexpected route","retryable":false}"#.utf8))
        }
    }
}

nonisolated private final class ConversationListURLProtocol: URLProtocol {
    nonisolated(unsafe) static var scenario: ConversationListScenario?

    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        let scenario = Self.scenario!
        let (code, data) = scenario.response(request)
        let response = HTTPURLResponse(
            url: request.url!,
            statusCode: code,
            httpVersion: nil,
            headerFields: code == 204 ? [:] : ["Content-Type": "application/json"]
        )!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        if !data.isEmpty {
            client?.urlProtocol(self, didLoad: data)
        }
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}
