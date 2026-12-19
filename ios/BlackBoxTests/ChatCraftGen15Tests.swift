import Foundation
import Networking
import OpenAPIRuntime
import Persistence
import SwiftData
import XCTest
@testable import BlackBox

@MainActor
final class ChatCraftGen15Tests: XCTestCase {
    // MARK: - Objective 2: Non-Destructive refreshFromNetwork() History Merge

    private func makeStoredMessage(
        id: String,
        parentId: String?,
        role: String = "assistant",
        text: String,
        status: String = "complete",
        createdAt: Date
    ) throws -> Components.Schemas.StoredMessageResponse {
        let formatter = ISO8601DateFormatter()
        let json: [String: Any] = [
            "id": id,
            "conversation_id": "conv-1",
            "parent_id": parentId as Any? ?? NSNull(),
            "role": role,
            "status": status,
            "format_version": 2,
            "parts": [["type": "text", "text": text]],
            "metadata": [:],
            "created_at": formatter.string(from: createdAt),
            "updated_at": formatter.string(from: createdAt),
        ]
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        return try decoder.decode(
            Components.Schemas.StoredMessageResponse.self,
            from: JSONSerialization.data(withJSONObject: json)
        )
    }

    func testRefreshFromNetworkPreservesPaginatedOlderHistoryAndReconcilesLatestWindow() async throws {
        let baseDate = Date(timeIntervalSince1970: 1_700_000_000)
        // Page 1 (newest 2 messages): m3, m4 (hasMore: true, nextCursor: "cursor-page-2")
        let m1 = try makeStoredMessage(id: "m1", parentId: nil, role: "user", text: "第一页旧消息1", createdAt: baseDate.addingTimeInterval(10))
        let m2 = try makeStoredMessage(id: "m2", parentId: "m1", role: "assistant", text: "第一页旧消息2", createdAt: baseDate.addingTimeInterval(20))
        let m3 = try makeStoredMessage(id: "m3", parentId: "m2", role: "user", text: "最新窗口消息3", createdAt: baseDate.addingTimeInterval(30))
        let m4 = try makeStoredMessage(id: "m4", parentId: "m3", role: "assistant", text: "最新窗口消息4", createdAt: baseDate.addingTimeInterval(40))

        // After refresh: m3 edited, m4 deleted, m5 added (latest window = [m5, m3], hasMore: true)
        let m3Edited = try makeStoredMessage(id: "m3", parentId: "m2", role: "user", text: "最新窗口消息3（已编辑）", createdAt: baseDate.addingTimeInterval(30))
        let m5 = try makeStoredMessage(id: "m5", parentId: "m3", role: "assistant", text: "新回复5", createdAt: baseDate.addingTimeInterval(50))

        let transport = PaginatedHistoryTransportStub(
            latestPages: [
                .init(hasMore: true, headId: "m4", messages: [m4, m3], nextCursor: "cursor-page-2"),
                .init(hasMore: true, headId: "m5", messages: [m5, m3Edited], nextCursor: "cursor-stale"),
            ],
            olderPagesByCursor: [
                "cursor-page-2": .init(hasMore: false, headId: "m4", messages: [m2, m1], nextCursor: nil),
            ]
        )

        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let suite = "ChatCraftGen15Tests.merge.\(UUID().uuidString)"
        let defaults = UserDefaults(suiteName: suite)!
        defer { defaults.removePersistentDomain(forName: suite) }

        let store = ChatStore(
            transport: transport,
            cache: nil,
            pendingRuns: SwiftDataPendingRunStore(container: container),
            ownerUserId: { "user-1" },
            conversationId: "conv-1",
            serverMessageCount: 4,
            defaults: defaults,
            onSessionExpired: {}
        )

        // 1. Initial load fetches latest window [m3, m4]
        await store.load()
        XCTAssertEqual(store.messages.map(\.id), ["m3", "m4"])
        XCTAssertTrue(store.historyHasMore)

        // 2. Paginate backward to load older history [m1, m2] (all history now loaded: hasMore == false)
        await store.loadEarlierIfNeeded()
        XCTAssertEqual(store.messages.map(\.id), ["m1", "m2", "m3", "m4"])
        XCTAssertFalse(store.historyHasMore)

        // 3. Returning to foreground triggers refreshFromNetwork() with latest page [m5, m3Edited]
        await store.handleBecameActive()

        // Older messages m1 & m2 MUST be preserved, m3 updated, m4 removed, m5 added, and historyHasMore remains false!
        XCTAssertEqual(store.messages.map(\.id), ["m1", "m2", "m3", "m5"])
        XCTAssertEqual(store.messages.first(where: { $0.id == "m3" })?.text, "最新窗口消息3（已编辑）")
        XCTAssertEqual(store.headId, "m5")
        XCTAssertFalse(store.historyHasMore, "Preserving older pages down to the beginning must keep historyHasMore == false")
        XCTAssertEqual(store.readCount, 4)
    }

    func testMergeRefreshedWindowReplacesFullyWhenServerReturnsCompleteHistory() throws {
        let baseDate = Date(timeIntervalSince1970: 1_700_000_000)
        let old = ChatMessage(localId: "old", parentId: nil, role: .user, text: "旧", status: .complete, createdAt: baseDate)
        let only = try makeStoredMessage(id: "only", parentId: nil, role: "user", text: "唯一消息", createdAt: baseDate.addingTimeInterval(10))

        let merged = ChatStore.mergeRefreshedWindow(
            existingMessages: [old],
            freshPage: [only],
            hasMoreBeforePage: false,
            didSyncFromNetwork: true,
            trackedRunMessages: [],
            previousServerStatuses: ["old": "complete"]
        )
        XCTAssertEqual(merged.messages.map(\.id), ["only"])
        XCTAssertEqual(merged.preservedOlderCount, 0)
        XCTAssertEqual(merged.serverMessageStatusById, ["only": "complete"])
    }

    func testMergeRefreshedWindowResetsWhenNoOverlapExists() throws {
        let baseDate = Date(timeIntervalSince1970: 1_700_000_000)
        let old1 = ChatMessage(localId: "m1", parentId: nil, role: .user, text: "旧1", status: .complete, createdAt: baseDate.addingTimeInterval(10))
        let old2 = ChatMessage(localId: "m2", parentId: "m1", role: .assistant, text: "旧2", status: .complete, createdAt: baseDate.addingTimeInterval(20))
        // Disjoint newer window (e.g. >50 new messages arrived while offline): m100, m101
        let m100 = try makeStoredMessage(id: "m100", parentId: "m99", role: "user", text: "新100", createdAt: baseDate.addingTimeInterval(1000))
        let m101 = try makeStoredMessage(id: "m101", parentId: "m100", role: "assistant", text: "新101", createdAt: baseDate.addingTimeInterval(1010))

        let merged = ChatStore.mergeRefreshedWindow(
            existingMessages: [old1, old2],
            freshPage: [m101, m100],
            hasMoreBeforePage: true,
            didSyncFromNetwork: true,
            trackedRunMessages: [],
            previousServerStatuses: ["m1": "complete", "m2": "complete"]
        )
        XCTAssertEqual(merged.preservedOlderCount, 0, "Disjoint windows must not orphan missing intermediate messages")
        XCTAssertEqual(merged.messages.map(\.id), ["m100", "m101"])
    }

    func testReloadAfterImportResetsPaginationCursorAndReplacesOlderPages() async throws {
        let baseDate = Date(timeIntervalSince1970: 1_700_000_000)
        let m1 = try makeStoredMessage(id: "m1", parentId: nil, role: "user", text: "旧1", createdAt: baseDate.addingTimeInterval(10))
        let m2 = try makeStoredMessage(id: "m2", parentId: "m1", role: "assistant", text: "旧2", createdAt: baseDate.addingTimeInterval(20))
        let m3 = try makeStoredMessage(id: "m3", parentId: "m2", role: "user", text: "新3", createdAt: baseDate.addingTimeInterval(30))
        let importedOld = try makeStoredMessage(id: "imp-0", parentId: nil, role: "user", text: "导入的更早历史", createdAt: baseDate.addingTimeInterval(1))

        let transport = PaginatedHistoryTransportStub(
            latestPages: [
                .init(hasMore: true, headId: "m3", messages: [m3, m2], nextCursor: "cursor-before-import"),
                .init(hasMore: true, headId: "m3", messages: [m3, m2], nextCursor: "cursor-after-import"),
            ],
            olderPagesByCursor: [
                "cursor-before-import": .init(hasMore: false, headId: "m3", messages: [m1], nextCursor: nil),
                "cursor-after-import": .init(hasMore: false, headId: "m3", messages: [m1, importedOld], nextCursor: nil),
            ]
        )

        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let suite = "ChatCraftGen15Tests.import.\(UUID().uuidString)"
        let defaults = UserDefaults(suiteName: suite)!
        defer { defaults.removePersistentDomain(forName: suite) }

        let store = ChatStore(
            transport: transport,
            cache: nil,
            pendingRuns: SwiftDataPendingRunStore(container: container),
            ownerUserId: { "user-1" },
            conversationId: "conv-1",
            defaults: defaults,
            onSessionExpired: {}
        )

        await store.load()
        await store.loadEarlierIfNeeded()
        XCTAssertEqual(store.messages.map(\.id), ["m1", "m2", "m3"])
        XCTAssertFalse(store.historyHasMore)

        // Import triggers full pagination reset so newly imported older history is reachable
        await store.reloadAfterImport()
        XCTAssertTrue(store.historyHasMore)
        XCTAssertEqual(store.messages.map(\.id), ["m2", "m3"])

        await store.loadEarlierIfNeeded()
        XCTAssertEqual(store.messages.map(\.id), ["imp-0", "m1", "m2", "m3"])
        XCTAssertFalse(store.historyHasMore)
    }

    // MARK: - Objective 3: Scroll Metrics

    func testChatScrollMetricsAccountsForBottomInsetAndThreshold() {
        // Exactly at bottom with 120pt floating composer inset
        let atBottom = ChatScrollMetrics.distanceFromBottom(
            contentHeight: 1000,
            contentOffsetY: 320,
            containerHeight: 800,
            bottomInset: 120
        )
        XCTAssertEqual(atBottom, 0, accuracy: 0.01)
        XCTAssertFalse(ChatScrollMetrics.shouldShowJumpButton(distance: atBottom))

        // Scrolled 240pt above bottom: threshold is strictly > 240
        XCTAssertFalse(ChatScrollMetrics.shouldShowJumpButton(distance: 240))

        // Scrolled 300pt above bottom: pill should show
        let scrolledUp = ChatScrollMetrics.distanceFromBottom(
            contentHeight: 1000,
            contentOffsetY: 20,
            containerHeight: 800,
            bottomInset: 120
        )
        XCTAssertEqual(scrolledUp, 300, accuracy: 0.01)
        XCTAssertTrue(ChatScrollMetrics.shouldShowJumpButton(distance: scrolledUp))
    }

    // MARK: - Objective 4: Markdown Detection

    func testMarkdownSyntaxDetectionSeparatesPlainProseFromRichFormatting() {
        XCTAssertFalse(MessageRowView.containsMarkdownSyntax("今天过得怎么样？下午喝了杏茶。"))
        XCTAssertFalse(MessageRowView.containsMarkdownSyntax("好的，没问题！"))
        XCTAssertTrue(MessageRowView.containsMarkdownSyntax("这是 **重点** 内容"))
        XCTAssertTrue(MessageRowView.containsMarkdownSyntax("运行 `swift test`"))
        XCTAssertTrue(MessageRowView.containsMarkdownSyntax("# 标题"))
        XCTAssertTrue(MessageRowView.containsMarkdownSyntax("- 第一项\n- 第二项"))
        XCTAssertTrue(MessageRowView.containsMarkdownSyntax("1. 第一步\n2. 第二步"))
        XCTAssertTrue(MessageRowView.containsMarkdownSyntax("> 引用一句"))
        XCTAssertTrue(MessageRowView.containsMarkdownSyntax("看看 [官网](https://example.com)"))
    }

    // MARK: - Objective 5: Fullscreen Image Pan Bounds

    func testFullscreenImagePanMathClampsToZoomedBounds() {
        let container = CGSize(width: 400, height: 800)
        let squareImage = CGSize(width: 1000, height: 1000)

        // At scale 1.0, offset always resets to zero
        XCTAssertEqual(
            FullscreenImagePanMath.clampedOffset(CGSize(width: 100, height: 100), containerSize: container, imageSize: squareImage, scale: 1.0),
            .zero
        )

        // At scale 2.0: fitted square is 400x400 -> scaled 800x800
        // maxX = (800 - 400) / 2 = 200; maxY = max(0, (800 - 800) / 2) = 0
        let clamped = FullscreenImagePanMath.clampedOffset(
            CGSize(width: 350, height: 120),
            containerSize: container,
            imageSize: squareImage,
            scale: 2.0
        )
        XCTAssertEqual(clamped.width, 200, accuracy: 0.01)
        XCTAssertEqual(clamped.height, 0, accuracy: 0.01)

        let negativeClamped = FullscreenImagePanMath.clampedOffset(
            CGSize(width: -999, height: -50),
            containerSize: container,
            imageSize: squareImage,
            scale: 2.0
        )
        XCTAssertEqual(negativeClamped.width, -200, accuracy: 0.01)
        XCTAssertEqual(negativeClamped.height, 0, accuracy: 0.01)
    }

    func testFullscreenImagePresentationIgnoresDragOffsetWhileZoomed() {
        let zoomed = FullscreenImagePresentation.resolve(
            dragOffset: 180,
            scale: 2.0,
            reduceTransparency: false,
            reduceMotion: false
        )
        XCTAssertEqual(zoomed.backdropOpacity, 1.0, accuracy: 0.001)

        let unzoomed = FullscreenImagePresentation.resolve(
            dragOffset: 180,
            scale: 1.0,
            reduceTransparency: false,
            reduceMotion: false
        )
        XCTAssertEqual(unzoomed.backdropOpacity, 0.5, accuracy: 0.001)
    }
}

private final class PaginatedHistoryTransportStub: ChatTransporting, @unchecked Sendable {
    private var latestPages: [Components.Schemas.MessageHistoryResponse]
    private let olderPagesByCursor: [String: Components.Schemas.MessageHistoryResponse]

    init(
        latestPages: [Components.Schemas.MessageHistoryResponse],
        olderPagesByCursor: [String: Components.Schemas.MessageHistoryResponse]
    ) {
        self.latestPages = latestPages
        self.olderPagesByCursor = olderPagesByCursor
    }

    func listMessages(
        conversationId: String,
        cursor: String?,
        limit: Int32?,
        order: Components.Schemas.MessageHistoryOrder?
    ) async throws -> Components.Schemas.MessageHistoryResponse {
        if let cursor, let older = olderPagesByCursor[cursor] {
            return older
        }
        guard !latestPages.isEmpty else {
            return .init(hasMore: false, headId: nil, messages: [], nextCursor: nil)
        }
        return latestPages.count == 1 ? latestPages[0] : latestPages.removeFirst()
    }

    func uploadFile(data: Data, filename: String) async throws -> Components.Schemas.MediaAssetResponse {
        throw APIError.transport("unused")
    }

    func mediaURL(forMediaId id: String) -> URL {
        URL(string: "https://example.invalid/media/\(id)")!
    }

    func streamRun(
        conversationId: String,
        parts: [Components.Schemas.MessagePart],
        parentId: String?,
        userMessageId: String,
        assistantMessageId: String,
        idempotencyKey: String,
        onReconnect: (@Sendable (_ attempt: Int, _ maxAttempts: Int) -> Void)?
    ) -> AsyncThrowingStream<RunEvent, any Error> {
        AsyncThrowingStream { $0.finish() }
    }

    func updateBranchHead(conversationId: String, messageId: String?) async throws {}
    func editMessage(conversationId: String, messageId: String, parts: [Components.Schemas.MessagePart]) async throws -> Components.Schemas.StoredMessageResponse { throw APIError.transport("unused") }
    func upsertMessage(conversationId: String, messageId: String, parentId: String?, parts: [Components.Schemas.MessagePart]) async throws -> Components.Schemas.StoredMessageResponse { throw APIError.transport("unused") }
    func deleteMessage(conversationId: String, messageId: String) async throws {}
    func deleteMessagesFrom(conversationId: String, messageId: String) async throws -> Int { 0 }
    func cancelRun(conversationId: String, assistantMessageId: String) async throws -> String { "cancelled" }
    func searchConversationMessages(conversationId: String, q: String, limit: Int32?) async throws -> Components.Schemas.ConversationMessageSearchResponse { .init(items: [], totalMatches: 0) }
    func setMessageBookmark(conversationId: String, messageId: String, bookmarked: Bool) async throws -> Components.Schemas.StoredMessageResponse { throw APIError.transport("unused") }
    func listBookmarkedMessages(conversationId: String, limit: Int32?) async throws -> Components.Schemas.ConversationBookmarksResponse { .init(items: []) }
}
