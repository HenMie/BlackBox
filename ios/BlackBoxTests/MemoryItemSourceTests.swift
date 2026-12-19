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
        XCTAssertNil(MemoryItem.parseSource(from: ["source:future_kind"]))
        XCTAssertNil(MemoryItem.parseSource(from: ["source:"]))
    }

    func testAllBackendSourceTagsParseCleanly() {
        XCTAssertEqual(MemoryItem.parseSource(from: ["source:diary"]), .diary)
        XCTAssertEqual(MemoryItem.parseSource(from: ["source:moment"]), .moment)
        XCTAssertEqual(MemoryItem.parseSource(from: ["source:calendar"]), .calendar)
        XCTAssertEqual(MemoryItem.parseSource(from: ["source:manual"]), .manual)
        XCTAssertEqual(MemoryItem.parseSource(from: ["source:chat"]), .chat)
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
    private actor MemoryPageGate {
        private var continuation: CheckedContinuation<Void, Never>?
        private var observer: CheckedContinuation<Void, Never>?

        func wait() async {
            await withCheckedContinuation { continuation in
                self.continuation = continuation
                observer?.resume()
                observer = nil
            }
        }

        func waitForArrival() async {
            if continuation != nil { return }
            await withCheckedContinuation { observer = $0 }
        }

        func release() {
            continuation?.resume()
            continuation = nil
        }
    }

    private actor StubMemoryTransport: MemoryTransporting {
        let total: Int64
        let rawItems: [Components.Schemas.MemoryListItem]
        private var paginationGates: [MemoryPageGate]
        private(set) var recordedRequests: [(limit: Int32?, offset: Int32?, q: String?)] = []
        private(set) var recordedEdits: [(memoryId: String, text: String)] = []
        var editError: APIError?

        init(
            rawItems: [Components.Schemas.MemoryListItem],
            total: Int64? = nil,
            editError: APIError? = nil,
            paginationGates: [MemoryPageGate] = []
        ) {
            self.rawItems = rawItems
            self.total = total ?? Int64(rawItems.count)
            self.editError = editError
            self.paginationGates = paginationGates
        }

        func memoryOverview(characterId: String) async throws -> Components.Schemas.MemoryOverviewResponse {
            .init(
                counts: .init(documents: 0, memories: total, mentalModels: 0, operations: 0),
                memoryEnabled: true,
                status: "healthy"
            )
        }

        func listMemories(
            characterId: String,
            limit: Int32?,
            offset: Int32?,
            q: String?,
            types: [String]?,
            tags: [String]?,
            tagsMatch: String?,
            status: String?
        ) async throws -> Components.Schemas.MemoryListResponse {
            recordedRequests.append((limit: limit, offset: offset, q: q))
            if (offset ?? 0) > 0, !paginationGates.isEmpty {
                let gate = paginationGates.removeFirst()
                await gate.wait()
            }
            let source: [Components.Schemas.MemoryListItem]
            let reportedTotal: Int64
            if let q, !q.isEmpty {
                source = rawItems.filter { ($0.text ?? "").localizedCaseInsensitiveContains(q) }
                reportedTotal = Int64(source.count)
            } else {
                source = rawItems
                reportedTotal = total
            }
            let start = max(0, Int(offset ?? 0))
            let count = max(0, Int(limit ?? 50))
            let end = min(source.count, start + count)
            let slice = start < end ? Array(source[start..<end]) : []
            return .init(items: slice, limit: limit, offset: offset, total: reportedTotal)
        }

        func updateMemoryText(characterId: String, memoryId: String, text: String) async throws {
            if let editError { throw editError }
            recordedEdits.append((memoryId: memoryId, text: text))
        }

        func invalidateMemory(characterId: String, memoryId: String) async throws {}

        func restoreMemory(characterId: String, memoryId: String) async throws {}

        func createManualMemory(characterId: String, content: String, userProfileId: String) async throws -> String {
            "op-1"
        }

        func queryMemory(
            characterId: String,
            query: String,
            mode: String,
            profileId: String?,
            maxTokens: Int32?
        ) async throws -> Components.Schemas.MemoryQueryResponse {
            .init()
        }

        func listMentalModels(
            characterId: String,
            detail: String?,
            limit: Int32?,
            offset: Int32?
        ) async throws -> Components.Schemas.MentalModelListResponse {
            .init(items: [])
        }

        func createMentalModel(
            characterId: String,
            name: String,
            sourceQuery: String,
            tags: [String]?,
            maxTokens: Int32?
        ) async throws -> Components.Schemas.MentalModelItem {
            .init(id: "mm-1", name: name, sourceQuery: sourceQuery)
        }

        func updateMentalModel(
            characterId: String,
            mentalModelId: String,
            name: String?,
            sourceQuery: String?,
            tags: [String]?,
            maxTokens: Int32?
        ) async throws -> Components.Schemas.MentalModelItem {
            .init(id: mentalModelId, name: name, sourceQuery: sourceQuery)
        }

        func deleteMentalModel(characterId: String, mentalModelId: String) async throws {}

        func refreshMentalModel(
            characterId: String,
            mentalModelId: String
        ) async throws -> Components.Schemas.MentalModelRefreshResponse {
            .init(operationId: "op-mm", status: "pending")
        }

        func getMemoryOperation(
            characterId: String,
            operationId: String
        ) async throws -> Components.Schemas.MemoryOperationItem {
            .init(id: operationId, status: "completed")
        }

        func retryMemoryOperation(
            characterId: String,
            operationId: String
        ) async throws -> Components.Schemas.MemoryOperationItem {
            .init(id: operationId, status: "pending")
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

    func testServerSearchQueriesBackendAndRestoresFullList() async {
        var raw = (1...60).map { makeRawItem(id: "m-\($0)", text: "日常记忆 \($0)") }
        raw.append(makeRawItem(id: "deep-cat", text: "家里养了一只橘猫叫阿橘"))
        let transport = StubMemoryTransport(rawItems: raw, total: Int64(raw.count))
        let store = MemoryListStore(client: transport, characterId: "char-1", onSessionExpired: {})

        await store.load()
        XCTAssertEqual(store.items.count, 50)
        XCTAssertFalse(store.items.contains { $0.id == "deep-cat" })

        await store.search("橘猫")
        XCTAssertEqual(store.activeQuery, "橘猫")
        XCTAssertEqual(store.searchResultCount, 1)
        XCTAssertEqual(store.totalCount, 61)
        XCTAssertEqual(store.items.map(\.id), ["deep-cat"])
        XCTAssertFalse(store.hasMore)

        await store.search("")
        XCTAssertEqual(store.activeQuery, "")
        XCTAssertEqual(store.items.count, 50)
        XCTAssertTrue(store.hasMore)

        let requests = await transport.recordedRequests
        XCTAssertEqual(requests.map(\.q), [nil, "橘猫", nil])
    }

    func testEditMemoryUpdatesTextInPlaceAndRejectsObservation() async {
        let fact = makeRawItem(id: "m-1", text: "喜欢喝美式")
        let obs = Components.Schemas.MemoryListItem(
            createdAt: "2026-09-01T12:00:00Z",
            factType: "observation",
            id: "obs-1",
            state: "valid",
            text: "偏好苦味饮品"
        )
        let transport = StubMemoryTransport(rawItems: [fact, obs], total: 2)
        let store = MemoryListStore(client: transport, characterId: "char-1", onSessionExpired: {})
        await store.load()

        let factItem = store.items[0]
        let obsItem = store.items[1]

        let obsResult = await store.edit(obsItem, newText: "改成别的")
        if case .failed = obsResult {} else { XCTFail("observation 不应允许修改") }

        let unchangedResult = await store.edit(factItem, newText: "  喜欢喝美式  ")
        XCTAssertEqual(unchangedResult, .accepted)
        let editsAfterNoOp = await transport.recordedEdits
        XCTAssertTrue(editsAfterNoOp.isEmpty)

        let editedResult = await store.edit(factItem, newText: "现在更喜欢拿铁")
        XCTAssertEqual(editedResult, .accepted)
        XCTAssertEqual(store.items[0].text, "现在更喜欢拿铁")
        XCTAssertEqual(store.toast?.text, "已更新记忆")
        let edits = await transport.recordedEdits
        XCTAssertEqual(edits.count, 1)
        XCTAssertEqual(edits.first?.memoryId, "m-1")
        XCTAssertEqual(edits.first?.text, "现在更喜欢拿铁")
    }

    func testStalePaginationDoesNotClearNewerPaginationIsLoadingMore() async {
        let raw = (1...120).map { makeRawItem(id: "m-\($0)", text: "记忆 \($0)") }
        let staleGate = MemoryPageGate()
        let freshGate = MemoryPageGate()
        let transport = StubMemoryTransport(
            rawItems: raw,
            total: 120,
            paginationGates: [staleGate, freshGate]
        )
        let store = MemoryListStore(client: transport, characterId: "char-1", onSessionExpired: {})

        await store.load()
        XCTAssertEqual(store.items.count, 50)
        XCTAssertTrue(store.hasMore)

        let stalePaging = Task { await store.loadMoreIfAvailable() }
        await staleGate.waitForArrival()
        XCTAssertTrue(store.isLoadingMore)

        // Reload advances loadGeneration and resets isLoadingMore.
        await store.load()
        XCTAssertFalse(store.isLoadingMore)
        XCTAssertEqual(store.items.count, 50)

        let freshPaging = Task { await store.loadMoreIfAvailable() }
        await freshGate.waitForArrival()
        XCTAssertTrue(store.isLoadingMore)

        // Finishing the stale generation-1 pagination must NOT clear isLoadingMore for generation 2.
        await staleGate.release()
        await stalePaging.value
        XCTAssertTrue(store.isLoadingMore, "Stale MemoryListStore pagination must not clobber newer generation isLoadingMore")
        XCTAssertEqual(store.items.count, 50)

        await freshGate.release()
        await freshPaging.value
        XCTAssertFalse(store.isLoadingMore)
        XCTAssertEqual(store.items.count, 100)
    }
}
