import Foundation
import Networking
import OpenAPIRuntime
import Persistence
import SwiftData
import XCTest
@testable import BlackBox

@MainActor
final class ChatFeaturesGen16Tests: XCTestCase {
    private func makeStoredMessage(
        id: String,
        parentId: String?,
        role: String = "assistant",
        text: String,
        reasoning: String? = nil,
        status: String = "complete",
        bookmarked: Bool = false,
        createdAt: Date
    ) throws -> Components.Schemas.StoredMessageResponse {
        let formatter = ISO8601DateFormatter()
        var parts: [[String: Any]] = []
        if let reasoning {
            parts.append(["type": "reasoning", "text": reasoning])
        }
        parts.append(["type": "text", "text": text])
        let json: [String: Any] = [
            "id": id,
            "conversation_id": "conv-1",
            "parent_id": parentId as Any? ?? NSNull(),
            "role": role,
            "status": status,
            "format_version": 1,
            "parts": parts,
            "metadata": bookmarked ? ["bookmarked": true] : [:],
            "created_at": formatter.string(from: createdAt),
            "updated_at": formatter.string(from: createdAt),
            "bookmarked": bookmarked,
        ]
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        return try decoder.decode(
            Components.Schemas.StoredMessageResponse.self,
            from: JSONSerialization.data(withJSONObject: json)
        )
    }

    private func makePreset(
        id: String,
        name: String = "测试模型",
        maxOutputTokens: Int32 = 8192,
        capabilities: [String: Any]
    ) throws -> Components.Schemas.ModelPresetResponse {
        let json: [String: Any] = [
            "id": id,
            "created_at": "2026-12-19T00:00:00Z",
            "updated_at": "2026-12-19T00:00:00Z",
            "name": name,
            "provider": "openai",
            "model_name": "gpt-test",
            "max_output_tokens": maxOutputTokens,
            "capabilities": capabilities,
            "is_enabled": true,
            "preset_type": "text",
            "is_valid": true,
            "is_global": true,
            "input_price_per_million": 0,
            "cache_write_input_price_per_million": 0,
            "cache_read_input_price_per_million": 0,
            "output_price_per_million": 0,
        ]
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        return try decoder.decode(
            Components.Schemas.ModelPresetResponse.self,
            from: JSONSerialization.data(withJSONObject: json)
        )
    }

    private func makeChatStore(
        transport: Gen16ChatTransportStub
    ) throws -> (ChatStore, UserDefaults, String) {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let suite = "ChatFeaturesGen16Tests.\(UUID().uuidString)"
        let defaults = UserDefaults(suiteName: suite)!
        let store = ChatStore(
            transport: transport,
            cache: nil,
            pendingRuns: SwiftDataPendingRunStore(container: container),
            ownerUserId: { "user-1" },
            conversationId: "conv-1",
            defaults: defaults,
            onSessionExpired: {}
        )
        return (store, defaults, suite)
    }

    // MARK: - Search & Jump

    func testSearchHighlighterMarksAllCaseInsensitiveMatches() {
        let snippet = "Hello tea, warm TEA afternoon"
        let highlighted = ChatSearchHighlighter.highlightedSnippet(snippet, query: "tea")
        var emphasizedRuns: [String] = []
        for run in highlighted.runs {
            if run.inlinePresentationIntent?.contains(.stronglyEmphasized) == true {
                emphasizedRuns.append(String(highlighted[run.range].characters))
            }
        }
        XCTAssertEqual(emphasizedRuns, ["tea", "TEA"])
    }

    func testSearchStoreHandlesImmediateSubmitBlankClearAndError() async {
        var fail = false
        let searchStore = ChatSearchStore(
            searchAction: { query in
                if fail { throw APIError.transport("offline") }
                return .init(
                    items: [.init(
                        bookmarked: true,
                        content: "匹配 \(query)",
                        createdAt: Date(timeIntervalSince1970: 1_700_000_000),
                        id: "m-hit",
                        role: "assistant",
                        snippet: "匹配 \(query)"
                    )],
                    totalMatches: 1
                )
            },
            onSessionExpired: {},
            debounceNanoseconds: 0
        )

        searchStore.query = "杏茶"
        await searchStore.submitNow()
        XCTAssertEqual(searchStore.phase, .loaded)
        XCTAssertEqual(searchStore.totalMatches, 1)
        XCTAssertEqual(searchStore.items.first?.id, "m-hit")

        searchStore.queryDidChange("   ")
        XCTAssertEqual(searchStore.phase, .idle)
        XCTAssertTrue(searchStore.items.isEmpty)

        fail = true
        searchStore.query = "秋游"
        await searchStore.submitNow()
        if case let .failed(message) = searchStore.phase {
            XCTAssertFalse(message.isEmpty)
        } else {
            XCTFail("Expected failed phase")
        }
    }

    func testEnsureMessageLoadedPagesBackwardUntilFoundAndReturnsFalseWhenUnreachable() async throws {
        let base = Date(timeIntervalSince1970: 1_700_000_000)
        let m1 = try makeStoredMessage(id: "m1", parentId: nil, role: "user", text: "很久以前", createdAt: base.addingTimeInterval(10))
        let m2 = try makeStoredMessage(id: "m2", parentId: "m1", role: "assistant", text: "第二条", createdAt: base.addingTimeInterval(20))
        let m3 = try makeStoredMessage(id: "m3", parentId: "m2", role: "user", text: "最新一条", createdAt: base.addingTimeInterval(30))
        let inactive = try makeStoredMessage(id: "m-alt", parentId: "m1", role: "assistant", text: "旧分支", createdAt: base.addingTimeInterval(25))

        let transport = Gen16ChatTransportStub(
            latestPage: .init(hasMore: true, headId: "m3", messages: [m3], nextCursor: "c1"),
            olderPages: [
                "c1": .init(hasMore: false, headId: "m3", messages: [inactive, m2, m1], nextCursor: nil),
            ]
        )
        let (store, defaults, suite) = try makeChatStore(transport: transport)
        defer { defaults.removePersistentDomain(forName: suite) }

        await store.load()
        XCTAssertEqual(store.messages.map(\.id), ["m3"])

        let found = await store.ensureMessageLoaded(messageId: "m1")
        XCTAssertTrue(found)
        XCTAssertTrue(store.displayedMessages.contains(where: { $0.id == "m1" }))

        // Inactive branch sibling is not reachable on activePath
        let foundInactive = await store.ensureMessageLoaded(messageId: "m-alt")
        XCTAssertFalse(foundInactive)

        // Unknown message id stops cleanly when history exhausted
        let foundMissing = await store.ensureMessageLoaded(messageId: "does-not-exist")
        XCTAssertFalse(foundMissing)
    }

    // MARK: - Bookmarks Toggle & Rollback

    func testToggleBookmarkSucceedsAndRollsBackOnFailure() async throws {
        let base = Date(timeIntervalSince1970: 1_700_000_000)
        let m1 = try makeStoredMessage(id: "m1", parentId: nil, role: "assistant", text: "值得珍藏的话", createdAt: base)
        let transport = Gen16ChatTransportStub(
            latestPage: .init(hasMore: false, headId: "m1", messages: [m1], nextCursor: nil)
        )
        let (store, defaults, suite) = try makeChatStore(transport: transport)
        defer { defaults.removePersistentDomain(forName: suite) }

        await store.load()
        let initial = try XCTUnwrap(store.messages.first)
        XCTAssertFalse(initial.bookmarked)

        await store.toggleBookmark(initial)
        XCTAssertTrue(store.messages.first?.bookmarked == true)
        XCTAssertEqual(store.toast?.text, "已珍藏")

        // Now fail the unbookmark request and verify rollback!
        transport.bookmarkError = APIError.transport("boom")
        let updated = try XCTUnwrap(store.messages.first)
        await store.toggleBookmark(updated)
        XCTAssertTrue(store.messages.first?.bookmarked == true, "Bookmark state must roll back on network error")
        XCTAssertEqual(store.toast?.isError, true)
    }

    // MARK: - In-Place Edit (No Regeneration)

    func testEditMessageInPlaceUpdatesUserAndAssistantWithoutRegenerating() async throws {
        let base = Date(timeIntervalSince1970: 1_700_000_000)
        let userMsg = try makeStoredMessage(id: "u1", parentId: nil, role: "user", text: "错别字消息", createdAt: base)
        let aiMsg = try makeStoredMessage(
            id: "a1",
            parentId: "u1",
            role: "assistant",
            text: "旧回复",
            reasoning: "原始思考过程",
            bookmarked: true,
            createdAt: base.addingTimeInterval(10)
        )
        let transport = Gen16ChatTransportStub(
            latestPage: .init(hasMore: false, headId: "a1", messages: [aiMsg, userMsg], nextCursor: nil)
        )
        let (store, defaults, suite) = try makeChatStore(transport: transport)
        defer { defaults.removePersistentDomain(forName: suite) }

        await store.load()
        let loadedAi = try XCTUnwrap(store.messages.first { $0.id == "a1" })
        await store.editMessageInPlace(loadedAi, newText: "修正后的回复")

        XCTAssertEqual(store.messages.first { $0.id == "a1" }?.text, "修正后的回复")
        XCTAssertTrue(store.messages.first { $0.id == "a1" }?.bookmarked == true)
        XCTAssertEqual(transport.branchHeadCallCount, 0, "In-place edit must not touch branch head")
        XCTAssertEqual(transport.streamCallCount, 0, "In-place edit must not trigger LLM regeneration")
        XCTAssertEqual(transport.lastEditedParts?.compactMap(\.reasoningValue), ["原始思考过程"])
        XCTAssertEqual(store.toast?.text, "已修正文本")
    }

    // MARK: - Archive / Unarchive

    func testArchiveRemovesFromActiveListWhileKeepingLocalDraftAndUnarchiveRestores() async throws {
        let scenario = Gen16ArchiveURLProtocol.Scenario()
        Gen16ArchiveURLProtocol.scenario = scenario
        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [Gen16ArchiveURLProtocol.self]
        let client = BlackBoxClient(
            baseURL: URL(string: "https://archive-test.example.invalid")!,
            refreshTokenStorage: InMemoryRefreshTokenStorage(),
            urlSession: URLSession(configuration: config)
        )

        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let suite = "ChatFeaturesGen16Tests.archive.\(UUID().uuidString)"
        let defaults = UserDefaults(suiteName: suite)!
        defer { defaults.removePersistentDomain(forName: suite) }

        let identity = IdentityStore(client: client, defaults: defaults)
        await identity.load()

        let draftStore = ChatDraftStore(
            container: container,
            serverKey: ServerIdentity.storageKey(for: client.baseURL),
            ownerUserId: identity.userId ?? "user-1"
        )
        draftStore.save(text: "还没发完的草稿", conversationId: "conv-1")

        let listStore = ConversationListStore(
            client: client,
            container: container,
            identity: identity,
            pins: ConversationPinStore(scope: suite, defaults: defaults),
            readMarks: ConversationReadMarkStore(scope: suite, defaults: defaults),
            defaults: defaults,
            onSessionExpired: {}
        )
        await listStore.load()
        XCTAssertEqual(listStore.items.map(\.id), ["conv-1"])

        let itemToArchive = try XCTUnwrap(listStore.items.first)
        let archived = await listStore.archive(itemToArchive)
        XCTAssertTrue(archived)
        XCTAssertTrue(listStore.items.isEmpty)
        XCTAssertEqual(listStore.toast?.text, "已移至归档")
        XCTAssertEqual(draftStore.load(conversationId: "conv-1"), "还没发完的草稿", "Archiving must preserve local drafts")

        let context = ModelContext(container)
        let cached = try context.fetch(FetchDescriptor<CachedConversation>(predicate: #Predicate { $0.id == "conv-1" }))
        XCTAssertEqual(cached.first?.status, "archived")

        var restoredCallbackCount = 0
        let archivedStore = ArchivedConversationsStore(
            client: client,
            identity: identity,
            container: container,
            onSessionExpired: {},
            onRestored: { restoredCallbackCount += 1 }
        )
        await archivedStore.load()
        XCTAssertEqual(archivedStore.items.map(\.id), ["conv-1"])

        let itemToRestore = try XCTUnwrap(archivedStore.items.first)
        let unarchived = await archivedStore.unarchive(itemToRestore)
        XCTAssertTrue(unarchived)
        XCTAssertTrue(archivedStore.items.isEmpty)
        XCTAssertEqual(restoredCallbackCount, 1)

        await listStore.refresh()
        XCTAssertEqual(listStore.items.map(\.id), ["conv-1"])
    }

    // MARK: - Export

    func testExportFormatWritesNamedUTF8FileAndTruncatesPreview() throws {
        let baseDir = FileManager.default.temporaryDirectory
            .appendingPathComponent("gen16-export-tests-\(UUID().uuidString)", isDirectory: true)
        defer { try? FileManager.default.removeItem(at: baseDir) }

        let fileURL = try ChatExportFormat.writeTemporaryFile(
            filename: "../冬日茶叙.md",
            content: "# 冬日茶叙\n\n你好",
            baseDirectory: baseDir
        )
        XCTAssertEqual(fileURL.lastPathComponent, "冬日茶叙.md")
        XCTAssertEqual(try String(contentsOf: fileURL, encoding: .utf8), "# 冬日茶叙\n\n你好")

        let longText = String(repeating: "茶", count: 900)
        let preview = ChatExportFormat.previewSnippet(from: longText, maxCharacters: 100)
        XCTAssertTrue(preview.hasSuffix("\n…"))
        XCTAssertEqual(preview.count, 102)

        // Writing a second export prunes the previous temporary export directory.
        let secondURL = try ChatExportFormat.writeTemporaryFile(
            filename: "第二份.md",
            content: "# 第二份",
            baseDirectory: baseDir
        )
        XCTAssertFalse(FileManager.default.fileExists(atPath: fileURL.path))
        XCTAssertTrue(FileManager.default.fileExists(atPath: secondURL.path))
        ChatExportFormat.pruneTemporaryExports(baseDirectory: baseDir)
        XCTAssertFalse(FileManager.default.fileExists(atPath: secondURL.path))
    }

    func testBookmarkRapidDoubleToggleIgnoresStaleFailure() async throws {
        let base = Date(timeIntervalSince1970: 1_700_000_000)
        let m1 = try makeStoredMessage(id: "m1", parentId: nil, role: "assistant", text: "测试珍藏竞态", createdAt: base)
        let transport = Gen16ChatTransportStub(
            latestPage: .init(hasMore: false, headId: "m1", messages: [m1], nextCursor: nil)
        )
        transport.suspendFirstBookmarkCall = true
        let (store, defaults, suite) = try makeChatStore(transport: transport)
        defer { defaults.removePersistentDomain(forName: suite) }

        await store.load()
        let firstMsg = try XCTUnwrap(store.messages.first)

        // Toggle #1 starts (true) and suspends.
        let toggle1 = Task { await store.toggleBookmark(firstMsg) }
        await transport.waitForSuspendedBookmark()

        // Toggle #2 starts (false) and succeeds immediately.
        let toggledMsg = try XCTUnwrap(store.messages.first)
        XCTAssertTrue(toggledMsg.bookmarked)
        await store.toggleBookmark(toggledMsg)
        XCTAssertFalse(store.messages.first?.bookmarked ?? true)
        XCTAssertEqual(store.toast?.text, "已取消珍藏")

        // Now Toggle #1 fails late — must NOT overwrite or roll back Toggle #2!
        transport.resumeSuspendedBookmark(throwing: APIError.transport("stale failure"))
        await toggle1.value
        XCTAssertFalse(store.messages.first?.bookmarked ?? true, "Stale bookmark failure must not overwrite newer toggle")
        XCTAssertEqual(store.toast?.text, "已取消珍藏")
    }

    func testSearchStoreCancelPendingAbortsInFlightSubmitNow() async {
        let gate = SearchSuspensionGate()
        let searchStore = ChatSearchStore(
            searchAction: { query in
                await gate.wait()
                return .init(
                    items: [.init(
                        bookmarked: false,
                        content: query,
                        createdAt: Date(timeIntervalSince1970: 1_700_000_000),
                        id: "stale-hit",
                        role: "assistant",
                        snippet: query
                    )],
                    totalMatches: 1
                )
            },
            onSessionExpired: {},
            debounceNanoseconds: 0
        )

        searchStore.query = "杏茶"
        let submitTask = Task { await searchStore.submitNow() }
        await gate.waitUntilStarted()
        searchStore.cancelPending()
        await gate.resume()
        await submitTask.value

        XCTAssertTrue(searchStore.items.isEmpty, "Cancelled in-flight submitNow must discard stale hits")
        XCTAssertNotEqual(searchStore.phase, .loaded)
    }

    // MARK: - Per-Chat Quick Tuning & Capability Gating

    func testChatTuningDraftGatesCapabilitiesAndClearsConflictingBudget() throws {
        let capable = try makePreset(
            id: "capable",
            maxOutputTokens: 4096,
            capabilities: [
                "temperature": true,
                "top_p": true,
                "thinking": true,
                "reasoning": true,
                "reasoning_efforts": ["low", "high"],
            ]
        )
        let existing = Components.Schemas.GenerationConfigRequest(
            maxTokens: 16_000,
            reasoningBudget: 1024,
            reasoningEffort: "medium",
            reasoningEnabled: true,
            temperature: 0.8,
            thinkingMode: "enabled",
            topP: 0.9
        )

        var draft = ChatTuningDraft(preset: capable, existing: existing)
        XCTAssertEqual(draft.maxTokens, 4096, "Clamps existing maxTokens to preset limit")
        XCTAssertEqual(draft.reasoningEffort, "", "Drops disallowed effort")
        XCTAssertEqual(draft.thinkingMode, "enabled")

        draft.thinkingMode = "disabled"
        draft.reasoningEffort = "high"
        let built = try draft.buildRequest(preserving: existing).get()
        XCTAssertEqual(built.thinkingMode, "disabled")
        XCTAssertEqual(built.reasoningEnabled, false, "Disabling thinking resolves reasoningEnabled conflict")
        XCTAssertNil(built.reasoningBudget, "Disabling thinking clears positive reasoningBudget")
        XCTAssertEqual(built.reasoningEffort, "high")
        XCTAssertEqual(built.temperature, 0.8)
        XCTAssertEqual(built.topP, 0.9)

        let minimal = try makePreset(
            id: "minimal",
            maxOutputTokens: 2048,
            capabilities: [
                "temperature": false,
                "top_p": false,
                "top_k": false,
                "thinking": false,
                "reasoning": false,
                "structured_output": false,
                "tool_call": false,
            ]
        )
        let richExisting = Components.Schemas.GenerationConfigRequest(
            maxTokens: 16_000,
            parallelToolCalls: true,
            reasoningBudget: 1024,
            reasoningEffort: "medium",
            reasoningEnabled: true,
            responseFormat: try OpenAPIValueContainer(unvalidatedValue: ["type": "json_object"]),
            temperature: 0.8,
            thinkingMode: "enabled",
            topK: 32,
            topP: 0.9
        )
        let minimalDraft = ChatTuningDraft(preset: minimal, existing: richExisting)
        let minimalBuilt = try minimalDraft.buildRequest(preserving: richExisting).get()
        XCTAssertEqual(minimalBuilt.maxTokens, 2048)
        XCTAssertNil(minimalBuilt.temperature)
        XCTAssertNil(minimalBuilt.topP)
        XCTAssertNil(minimalBuilt.topK)
        XCTAssertNil(minimalBuilt.responseFormat)
        XCTAssertNil(minimalBuilt.parallelToolCalls)
        XCTAssertNil(minimalBuilt.reasoningEffort)
        XCTAssertNil(minimalBuilt.reasoningBudget)
        XCTAssertNil(minimalBuilt.reasoningEnabled)
        XCTAssertEqual(minimalBuilt.thinkingMode, "auto")

        let advancedCapable = try makePreset(
            id: "advanced",
            maxOutputTokens: 8192,
            capabilities: [
                "top_k": true,
                "structured_output": true,
                "tool_call": true,
            ]
        )
        let advancedDraft = ChatTuningDraft(preset: advancedCapable, existing: richExisting)
        let advancedBuilt = try advancedDraft.buildRequest(preserving: richExisting).get()
        XCTAssertEqual(advancedBuilt.topK, 32)
        XCTAssertNotNil(advancedBuilt.responseFormat)
        XCTAssertEqual(advancedBuilt.parallelToolCalls, true)
    }

    func testModelSelectorUpdateGenerationConfigUpdatesCurrentConfigImmediately() async throws {
        let p1 = try makePreset(
            id: "p1",
            name: "主力模型",
            maxOutputTokens: 8192,
            capabilities: ["temperature": true, "top_p": true, "thinking": true, "reasoning": true]
        )
        let p2 = try makePreset(
            id: "p2",
            name: "备用模型",
            maxOutputTokens: 4096,
            capabilities: ["temperature": true, "top_p": true, "thinking": true, "reasoning": true]
        )
        let transport = Gen16ModelTransportStub(preset1: p1, preset2: p2)
        var toasts: [String] = []
        let selector = ModelSelectorStore(
            client: transport,
            conversationId: "conv-1",
            onSessionExpired: {},
            onToast: { toasts.append($0.text) }
        )
        await selector.load()

        let tunedConfig = Components.Schemas.GenerationConfigRequest(
            maxTokens: 2048,
            reasoningEffort: "high",
            temperature: 0.45,
            thinkingMode: "enabled",
            topP: 0.85
        )
        let error = await selector.updateGenerationConfig(tunedConfig)
        XCTAssertNil(error)
        XCTAssertEqual(selector.currentGenerationConfig, tunedConfig)
        XCTAssertEqual(toasts.last, "已更新对话参数")

        let switched = await selector.select(p2)
        XCTAssertTrue(switched)
        XCTAssertEqual(transport.lastModelSwitchConfig?.temperature, 0.45)
        XCTAssertEqual(transport.lastModelSwitchConfig?.maxTokens, 2048)
        XCTAssertEqual(transport.lastModelSwitchConfig?.thinkingMode, "enabled")
    }
}

// MARK: - Test Doubles

private final class Gen16ChatTransportStub: ChatTransporting, @unchecked Sendable {
    let latestPage: Components.Schemas.MessageHistoryResponse
    let olderPages: [String: Components.Schemas.MessageHistoryResponse]
    var bookmarkError: APIError?
    var suspendFirstBookmarkCall = false
    private var bookmarkContinuation: CheckedContinuation<APIError?, Never>?
    private var bookmarkWaiter: CheckedContinuation<Void, Never>?
    private(set) var branchHeadCallCount = 0
    private(set) var streamCallCount = 0
    private(set) var lastEditedParts: [Components.Schemas.MessagePart]?

    init(
        latestPage: Components.Schemas.MessageHistoryResponse,
        olderPages: [String: Components.Schemas.MessageHistoryResponse] = [:]
    ) {
        self.latestPage = latestPage
        self.olderPages = olderPages
    }

    func listMessages(
        conversationId _: String,
        cursor: String?,
        limit _: Int32?,
        order _: Components.Schemas.MessageHistoryOrder?
    ) async throws -> Components.Schemas.MessageHistoryResponse {
        if let cursor, let page = olderPages[cursor] { return page }
        return latestPage
    }

    func uploadFile(data _: Data, filename _: String) async throws -> Components.Schemas.MediaAssetResponse {
        throw APIError.transport("unused")
    }

    func mediaURL(forMediaId id: String) -> URL {
        URL(string: "https://example.invalid/media/\(id)")!
    }

    func streamRun(
        conversationId _: String,
        parts _: [Components.Schemas.MessagePart],
        parentId _: String?,
        userMessageId _: String,
        assistantMessageId _: String,
        idempotencyKey _: String,
        onReconnect _: (@Sendable (_ attempt: Int, _ maxAttempts: Int) -> Void)?
    ) -> AsyncThrowingStream<RunEvent, any Error> {
        streamCallCount += 1
        return AsyncThrowingStream { $0.finish() }
    }

    func updateBranchHead(conversationId _: String, messageId _: String?) async throws {
        branchHeadCallCount += 1
    }

    func editMessage(
        conversationId: String,
        messageId: String,
        parts: [Components.Schemas.MessagePart]
    ) async throws -> Components.Schemas.StoredMessageResponse {
        lastEditedParts = parts
        let base = latestPage.messages.first(where: { $0.id == messageId })!
        return .init(
            bookmarked: base.bookmarked,
            conversationId: conversationId,
            createdAt: base.createdAt,
            formatVersion: base.formatVersion,
            id: messageId,
            metadata: base.metadata,
            parentId: base.parentId,
            parts: parts,
            role: base.role,
            status: base.status,
            updatedAt: Date()
        )
    }

    func upsertMessage(
        conversationId _: String,
        messageId _: String,
        parentId _: String?,
        parts _: [Components.Schemas.MessagePart]
    ) async throws -> Components.Schemas.StoredMessageResponse {
        throw APIError.transport("unused")
    }

    func deleteMessage(conversationId _: String, messageId _: String) async throws {}
    func deleteMessagesFrom(conversationId _: String, messageId _: String) async throws -> Int { 0 }
    func cancelRun(conversationId _: String, assistantMessageId _: String) async throws -> String { "cancelled" }

    func searchConversationMessages(
        conversationId _: String,
        q _: String,
        limit _: Int32?
    ) async throws -> Components.Schemas.ConversationMessageSearchResponse {
        .init(items: [], totalMatches: 0)
    }

    func waitForSuspendedBookmark() async {
        if bookmarkContinuation != nil { return }
        await withCheckedContinuation { bookmarkWaiter = $0 }
    }

    func resumeSuspendedBookmark(throwing error: APIError?) {
        let cont = bookmarkContinuation
        bookmarkContinuation = nil
        cont?.resume(returning: error)
    }

    func setMessageBookmark(
        conversationId: String,
        messageId: String,
        bookmarked: Bool
    ) async throws -> Components.Schemas.StoredMessageResponse {
        if suspendFirstBookmarkCall {
            suspendFirstBookmarkCall = false
            let delayedError = await withCheckedContinuation { (continuation: CheckedContinuation<APIError?, Never>) in
                bookmarkContinuation = continuation
                bookmarkWaiter?.resume()
                bookmarkWaiter = nil
            }
            if let delayedError { throw delayedError }
        }
        if let bookmarkError { throw bookmarkError }
        let base = latestPage.messages.first(where: { $0.id == messageId })!
        return .init(
            bookmarked: bookmarked,
            conversationId: conversationId,
            createdAt: base.createdAt,
            formatVersion: base.formatVersion,
            id: messageId,
            metadata: base.metadata,
            parentId: base.parentId,
            parts: base.parts,
            role: base.role,
            status: base.status,
            updatedAt: Date()
        )
    }

    func listBookmarkedMessages(
        conversationId _: String,
        limit _: Int32?
    ) async throws -> Components.Schemas.ConversationBookmarksResponse {
        .init(items: [])
    }
}

private final class Gen16ModelTransportStub: ConversationModelTransporting, @unchecked Sendable {
    let presets: [Components.Schemas.ModelPresetResponse]
    var conversation: Components.Schemas.ConversationResponse
    private(set) var lastModelSwitchConfig: Components.Schemas.GenerationConfigRequest?

    init(
        preset1: Components.Schemas.ModelPresetResponse,
        preset2: Components.Schemas.ModelPresetResponse
    ) {
        presets = [preset1, preset2]
        conversation = .init(
            characterId: "char-1",
            createdAt: Date(timeIntervalSince1970: 1_700_000_000),
            generationConfig: .init(maxTokens: 4096, thinkingMode: "auto"),
            id: "conv-1",
            messageCount: 2,
            modelAvailable: true,
            modelPresetId: preset1.id,
            presetName: preset1.name,
            status: "active",
            updatedAt: Date(timeIntervalSince1970: 1_700_000_000),
            userProfileId: "profile-1",
            userProfileName: "默认身份"
        )
    }

    func getConversation(id _: String) async throws -> Components.Schemas.ConversationResponse { conversation }
    func listModelPresets(presetType _: String?) async throws -> [Components.Schemas.ModelPresetResponse] { presets }

    func updateConversationModel(
        id _: String,
        modelPresetId: String,
        generationConfig: Components.Schemas.GenerationConfigRequest
    ) async throws -> Components.Schemas.ConversationResponse {
        lastModelSwitchConfig = generationConfig
        conversation.modelPresetId = modelPresetId
        conversation.presetName = presets.first { $0.id == modelPresetId }?.name
        conversation.generationConfig = generationConfig
        return conversation
    }

    func updateConversationGenerationConfig(
        id _: String,
        generationConfig: Components.Schemas.GenerationConfigRequest
    ) async throws -> Components.Schemas.ConversationResponse {
        conversation.generationConfig = generationConfig
        return conversation
    }
}

private final class Gen16ArchiveURLProtocol: URLProtocol {
    final class Scenario: @unchecked Sendable {
        var status: String = "active"
    }

    nonisolated(unsafe) static var scenario = Scenario()

    override class func canInit(with _: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        let url = request.url!
        let path = url.path
        let method = request.httpMethod ?? "GET"
        let scenario = Self.scenario

        var responseJSON = "{}"
        if path.hasSuffix("/user-profiles") {
            responseJSON = """
            [{"id":"profile-1","user_id":"user-1","username":"默认身份","avatar_url":null,"birthday":null,"persona":null,"signature":null,"is_default":true,"created_at":"2026-12-19T00:00:00Z","updated_at":"2026-12-19T00:00:00Z"}]
            """
        } else if path.hasSuffix("/auth/me") {
            responseJSON = """
            {"id":"user-1","email":"u@example.com","username":"宁日","timezone":"Asia/Shanghai","display_settings":{"font_scale":"md","chat_timestamp_format":"time_only","theme_preset":"warm_gold"},"status":"active","role":"user","last_online_at":null,"bark_url":null,"bark_enabled":false,"bark_notify_chat":false}
            """
        } else if path.hasSuffix("/characters") {
            responseJSON = """
            [{"id":"char-1","created_at":"2026-12-19T00:00:00Z","updated_at":"2026-12-19T00:00:00Z","name":"小满","avatar_url":null,"is_default":false,"memory_enabled":true,"diary_enabled":false,"diary_auto_rule":{},"moment_enabled":false,"moment_auto_rule":{},"festivals_enabled":false}]
            """
        } else if path.hasSuffix("/conversations") && method == "GET" {
            let wantsArchived = url.query?.contains("status_filter=archived") == true
            let matches = wantsArchived ? (scenario.status == "archived") : (scenario.status == "active")
            if matches {
                responseJSON = """
                {"items":[{"id":"conv-1","created_at":"2026-12-19T00:00:00Z","updated_at":"2026-12-19T00:00:00Z","character_id":"char-1","title":"冬日茶叙","status":"\(scenario.status)","user_profile_id":"profile-1","user_profile_name":"默认身份","last_message_content":"喝茶吧","message_count":1,"model_preset_id":"p1","preset_name":"模型","provider":"openai","model":"gpt","generation_config":{"max_tokens":4096,"thinking_mode":"auto"},"model_configuration_invalidated_at":null,"model_available":true}],"next_cursor":null,"has_more":false}
                """
            } else {
                responseJSON = """
                {"items":[],"next_cursor":null,"has_more":false}
                """
            }
        } else if path.contains("/conversations/conv-1") && method == "PATCH" {
            let bodyData = request.httpBody ?? Self.readBody(from: request.httpBodyStream)
            if let data = bodyData,
               let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
               let nextStatus = obj["status"] as? String {
                scenario.status = nextStatus
            }
            responseJSON = """
            {"id":"conv-1","created_at":"2026-12-19T00:00:00Z","updated_at":"2026-12-19T00:00:00Z","character_id":"char-1","title":"冬日茶叙","status":"\(scenario.status)","user_profile_id":"profile-1","user_profile_name":"默认身份","last_message_content":"喝茶吧","message_count":1,"model_preset_id":"p1","preset_name":"模型","provider":"openai","model":"gpt","generation_config":{"max_tokens":4096,"thinking_mode":"auto"},"model_configuration_invalidated_at":null,"model_available":true}
            """
        }

        let response = HTTPURLResponse(
            url: url,
            statusCode: 200,
            httpVersion: nil,
            headerFields: ["Content-Type": "application/json"]
        )!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(responseJSON.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}

    private static func readBody(from stream: InputStream?) -> Data? {
        guard let stream else { return nil }
        stream.open()
        defer { stream.close() }
        var data = Data()
        var buffer = [UInt8](repeating: 0, count: 4096)
        while stream.hasBytesAvailable {
            let read = stream.read(&buffer, maxLength: buffer.count)
            if read > 0 { data.append(buffer, count: read) } else { break }
        }
        return data
    }
}

private actor SearchSuspensionGate {
    private var started = false
    private var startWaiter: CheckedContinuation<Void, Never>?
    private var resumeContinuation: CheckedContinuation<Void, Never>?

    func waitUntilStarted() async {
        if started { return }
        await withCheckedContinuation { startWaiter = $0 }
    }

    func wait() async {
        started = true
        startWaiter?.resume()
        startWaiter = nil
        await withCheckedContinuation { resumeContinuation = $0 }
    }

    func resume() {
        resumeContinuation?.resume()
        resumeContinuation = nil
    }
}
