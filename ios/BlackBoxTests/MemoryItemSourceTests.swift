import XCTest
import Networking
@testable import BlackBox

/// 记忆来源解析(tags `source:{kind}`)纯逻辑单测:
/// 手动「告诉 TA」= manual,对话自动 = chat,未知 kind / 缺 tag 宽容为 nil。
final class MemoryItemSourceTests: XCTestCase {

    func testManualTagParsesToManual() {
        XCTAssertEqual(
            MemoryItem.parseSource(from: ["profile:abc", "source:manual"]),
            .manual
        )
    }

    func testChatTagParsesToChat() {
        XCTAssertEqual(
            MemoryItem.parseSource(from: ["source:chat", "profile:abc"]),
            .chat
        )
    }

    func testMissingTagIsNil() {
        XCTAssertNil(MemoryItem.parseSource(from: ["profile:abc"]))
        XCTAssertNil(MemoryItem.parseSource(from: []))
        XCTAssertNil(MemoryItem.parseSource(from: nil))
    }

    func testUnknownKindIsNil() {
        // 未来新增 kind(如 diary)不crash、不误标,等 UI 支持后再显示。
        XCTAssertNil(MemoryItem.parseSource(from: ["source:diary"]))
        XCTAssertNil(MemoryItem.parseSource(from: ["source:"]))
    }

    func testFirstSourceTagWins() {
        // 与 profile 归因一致的宽容策略:取第一个 `source:` tag。
        XCTAssertEqual(
            MemoryItem.parseSource(from: ["source:manual", "source:chat"]),
            .manual
        )
    }
}

@MainActor
final class MemoryListStorePaginationTests: XCTestCase {
    private actor StubMemoryTransport: MemoryTransporting {
        let total: Int64
        let rawItems: [Components.Schemas.MemoryListItem]
        private(set) var recordedRequests: [(limit: Int32?, offset: Int32?)] = []

        init(rawItems: [Components.Schemas.MemoryListItem], total: Int64? = nil) {
            self.rawItems = rawItems
            self.total = total ?? Int64(rawItems.count)
        }

        func memoryOverview(characterId: String) async throws -> Components.Schemas.MemoryOverviewResponse {
            .init(
                counts: .init(documents: 0, memories: total, mentalModels: 0, operations: 0),
                memoryEnabled: true,
                status: "healthy"
            )
        }

        func listMemories(characterId: String, limit: Int32?, offset: Int32?) async throws -> Components.Schemas.MemoryListResponse {
            recordedRequests.append((limit: limit, offset: offset))
            let start = max(0, Int(offset ?? 0))
            let count = max(0, Int(limit ?? 50))
            let end = min(rawItems.count, start + count)
            let slice = start < end ? Array(rawItems[start..<end]) : []
            return .init(items: slice, limit: limit, offset: offset, total: total)
        }

        func invalidateMemory(characterId: String, memoryId: String) async throws {}

        func createManualMemory(characterId: String, content: String, userProfileId: String) async throws -> String {
            "op-1"
        }
    }

    private func makeRawItem(id: String, text: String, state: String = "valid") -> Components.Schemas.MemoryListItem {
        .init(
            createdAt: "2026-09-01T12:00:00Z",
            factType: "world",
            id: id,
            state: state,
            text: text
        )
    }

    func testPaginatesSequentiallyAndDeduplicatesAcrossPages() async {
        var raw = (1...120).map { makeRawItem(id: "m-\($0)", text: "记忆 \($0)") }
        // 制造跨页重复 ID，验证分页追加时自动去重且不丢失原始偏移进度。
        raw[50] = makeRawItem(id: "m-50", text: "重复记忆 50")
        let transport = StubMemoryTransport(rawItems: raw, total: 120)
        let store = MemoryListStore(client: transport, characterId: "char-1", onSessionExpired: {})

        await store.load()
        XCTAssertEqual(store.phase, .loaded)
        XCTAssertEqual(store.totalCount, 120)
        XCTAssertEqual(store.items.count, 50)
        XCTAssertTrue(store.hasMore)

        await store.loadMoreIfAvailable()
        XCTAssertEqual(store.items.count, 99) // 50 + 49 unique
        XCTAssertTrue(store.hasMore)

        await store.loadMoreIfAvailable()
        XCTAssertEqual(store.items.count, 119)
        XCTAssertFalse(store.hasMore)

        // 无更多页时不再发起请求
        await store.loadMoreIfAvailable()
        let requests = await transport.recordedRequests
        XCTAssertEqual(requests.map(\.offset), [0, 50, 100])
        XCTAssertEqual(requests.map(\.limit), [50, 50, 50])
    }

    func testSkipsAllInvalidatedMiddlePageUsingRawOffset() async {
        var raw: [Components.Schemas.MemoryListItem] = []
        raw += (1...50).map { makeRawItem(id: "p1-\($0)", text: "第1页 \($0)") }
        raw += (1...50).map { makeRawItem(id: "inv-\($0)", text: "已作废 \($0)", state: "invalidated") }
        raw += (1...10).map { makeRawItem(id: "p3-\($0)", text: "第3页 \($0)") }
        let transport = StubMemoryTransport(rawItems: raw, total: 110)
        let store = MemoryListStore(client: transport, characterId: "char-1", onSessionExpired: {})

        await store.load()
        XCTAssertEqual(store.items.count, 50)
        XCTAssertTrue(store.hasMore)

        await store.loadMoreIfAvailable()
        XCTAssertEqual(store.items.count, 60)
        XCTAssertEqual(store.items.last?.id, "p3-10")
        XCTAssertFalse(store.hasMore)

        let requests = await transport.recordedRequests
        XCTAssertEqual(requests.map(\.offset), [0, 50, 100])
    }

    func testPreviewModeRemainsSinglePage() async {
        let raw = (1...20).map { makeRawItem(id: "m-\($0)", text: "预览 \($0)") }
        let transport = StubMemoryTransport(rawItems: raw, total: 20)
        let store = MemoryListStore(client: transport, characterId: "char-1", pageLimit: 3, onSessionExpired: {})

        await store.load()
        XCTAssertEqual(store.items.count, 3)
        XCTAssertEqual(store.totalCount, 20)
        XCTAssertFalse(store.hasMore)

        await store.loadMoreIfAvailable()
        let requests = await transport.recordedRequests
        XCTAssertEqual(requests.count, 1)
        XCTAssertEqual(requests.first?.limit, 3)
        XCTAssertEqual(requests.first?.offset, 0)
    }
}
