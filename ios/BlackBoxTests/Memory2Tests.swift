import XCTest
import Networking
@testable import BlackBox

@MainActor
final class Memory2Tests: XCTestCase {
    private actor StubMemory2Transport: MemoryTransporting {
        struct ListCall: Equatable {
            let q: String?
            let types: [String]?
            let tags: [String]?
            let tagsMatch: String?
            let status: String?
        }

        var rawItems: [Components.Schemas.MemoryListItem]
        var invalidatedItems: [Components.Schemas.MemoryListItem]
        var operationStatuses: [String]
        var operationPollCount = 0
        var retriedOperationIDs: [String] = []
        var restoredIDs: [String] = []
        var listCalls: [ListCall] = []
        var failNextList = false
        var filteredItemsOverride: [Components.Schemas.MemoryListItem]?
        var queryCalls: [(query: String, mode: String)] = []
        var queryResponse: Components.Schemas.MemoryQueryResponse = .init(
            results: [.init(id: "f1", tags: ["source:diary"], text: "上周去看了海")],
            text: "你最近很喜欢海边和手冲咖啡。"
        )
        var queryError: Error?
        var queryDelay: Duration?
        var mentalModels: [Components.Schemas.MentalModelItem] = [
            .init(
                content: "你温和而专注，最近在推进毕业论文。",
                id: "mm-1",
                lastRefreshedAt: "2026-12-19T12:00:00Z",
                name: "我对 TA 来说是怎样的人",
                sourceQuery: "TA 眼里的我是怎样的人"
            ),
        ]
        var refreshedMentalModelIDs: [String] = []
        var deletedMentalModelIDs: [String] = []

        init(
            rawItems: [Components.Schemas.MemoryListItem] = [],
            invalidatedItems: [Components.Schemas.MemoryListItem] = [],
            operationStatuses: [String] = ["completed"]
        ) {
            self.rawItems = rawItems
            self.invalidatedItems = invalidatedItems
            self.operationStatuses = operationStatuses
        }

        func setOperationStatuses(_ statuses: [String]) {
            operationStatuses = statuses
        }

        func appendRawItem(_ item: Components.Schemas.MemoryListItem) {
            rawItems.append(item)
        }

        func memoryOverview(characterId: String) async throws -> Components.Schemas.MemoryOverviewResponse {
            .init(
                counts: .init(
                    documents: 0,
                    memories: Int64(rawItems.count + invalidatedItems.count),
                    mentalModels: Int64(mentalModels.count),
                    operations: 0
                ),
                memoryEnabled: true,
                status: "healthy"
            )
        }

        func setFailNextList(_ value: Bool) {
            failNextList = value
        }

        func setFilteredItemsOverride(_ items: [Components.Schemas.MemoryListItem]?) {
            filteredItemsOverride = items
        }

        func setQueryError(_ error: Error?) {
            queryError = error
        }

        func setQueryDelay(_ delay: Duration?) {
            queryDelay = delay
        }

        func setQueryResponse(_ response: Components.Schemas.MemoryQueryResponse) {
            queryResponse = response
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
            listCalls.append(ListCall(q: q, types: types, tags: tags, tagsMatch: tagsMatch, status: status))
            if failNextList {
                failNextList = false
                throw APIError.http(statusCode: 503, code: "unavailable", message: "down", retryable: true)
            }
            if status == "invalidated" {
                return .init(items: invalidatedItems, limit: limit, offset: offset, total: Int64(invalidatedItems.count))
            }
            if let filteredItemsOverride, (types != nil || tags != nil || q != nil) {
                return .init(items: filteredItemsOverride, limit: limit, offset: offset, total: Int64(filteredItemsOverride.count))
            }
            let combined = rawItems + invalidatedItems
            return .init(items: combined, limit: limit, offset: offset, total: Int64(combined.count))
        }

        func updateMemoryText(characterId: String, memoryId: String, text: String) async throws {}

        func invalidateMemory(characterId: String, memoryId: String) async throws {
            if let index = rawItems.firstIndex(where: { $0.id == memoryId }) {
                let item = rawItems.remove(at: index)
                invalidatedItems.insert(
                    .init(
                        createdAt: item.createdAt,
                        factType: item.factType,
                        id: item.id,
                        state: "invalidated",
                        tags: item.tags,
                        text: item.text
                    ),
                    at: 0
                )
            }
        }

        func restoreMemory(characterId: String, memoryId: String) async throws {
            restoredIDs.append(memoryId)
            if let index = invalidatedItems.firstIndex(where: { $0.id == memoryId }) {
                let item = invalidatedItems.remove(at: index)
                rawItems.insert(
                    .init(
                        createdAt: item.createdAt,
                        factType: item.factType,
                        id: item.id,
                        state: "valid",
                        tags: item.tags,
                        text: item.text
                    ),
                    at: 0
                )
            }
        }

        func createManualMemory(characterId: String, content: String, userProfileId: String) async throws -> String {
            "op-manual-1"
        }

        func queryMemory(
            characterId: String,
            query: String,
            mode: String,
            profileId: String?,
            maxTokens: Int32?
        ) async throws -> Components.Schemas.MemoryQueryResponse {
            queryCalls.append((query: query, mode: mode))
            if let queryDelay {
                try await Task.sleep(for: queryDelay)
            }
            if let queryError {
                throw queryError
            }
            return queryResponse
        }

        func listMentalModels(
            characterId: String,
            detail: String?,
            limit: Int32?,
            offset: Int32?
        ) async throws -> Components.Schemas.MentalModelListResponse {
            .init(items: mentalModels)
        }

        func createMentalModel(
            characterId: String,
            name: String,
            sourceQuery: String,
            tags: [String]?,
            maxTokens: Int32?
        ) async throws -> Components.Schemas.MentalModelItem {
            let item = Components.Schemas.MentalModelItem(
                content: "",
                id: "mm-new",
                name: name,
                sourceQuery: sourceQuery
            )
            mentalModels.insert(item, at: 0)
            return item
        }

        func updateMentalModel(
            characterId: String,
            mentalModelId: String,
            name: String?,
            sourceQuery: String?,
            tags: [String]?,
            maxTokens: Int32?
        ) async throws -> Components.Schemas.MentalModelItem {
            guard let index = mentalModels.firstIndex(where: { $0.id == mentalModelId }) else {
                throw APIError.http(statusCode: 404, code: nil, message: "not found", retryable: false)
            }
            let current = mentalModels[index]
            let updated = Components.Schemas.MentalModelItem(
                content: current.content,
                id: current.id,
                name: name ?? current.name,
                sourceQuery: sourceQuery ?? current.sourceQuery
            )
            mentalModels[index] = updated
            return updated
        }

        func deleteMentalModel(characterId: String, mentalModelId: String) async throws {
            deletedMentalModelIDs.append(mentalModelId)
            mentalModels.removeAll { $0.id == mentalModelId }
        }

        func refreshMentalModel(
            characterId: String,
            mentalModelId: String
        ) async throws -> Components.Schemas.MentalModelRefreshResponse {
            refreshedMentalModelIDs.append(mentalModelId)
            return .init(operationId: "op-refresh-1", status: "pending")
        }

        func getMemoryOperation(
            characterId: String,
            operationId: String
        ) async throws -> Components.Schemas.MemoryOperationItem {
            operationPollCount += 1
            let status = operationStatuses.isEmpty ? "pending" : operationStatuses.removeFirst()
            return .init(id: operationId, status: status)
        }

        func retryMemoryOperation(
            characterId: String,
            operationId: String
        ) async throws -> Components.Schemas.MemoryOperationItem {
            retriedOperationIDs.append(operationId)
            return .init(id: operationId, status: "pending")
        }
    }

    func testVisibleCountExcludesInvalidatedEntriesAndUpdatesOnDeleteAndRestore() async {
        let valid1 = Components.Schemas.MemoryListItem(id: "v1", state: "valid", tags: ["source:manual"], text: "喜欢抹茶")
        let valid2 = Components.Schemas.MemoryListItem(id: "v2", state: "valid", tags: ["source:diary"], text: "周三下了雨")
        let inv1 = Components.Schemas.MemoryListItem(id: "i1", state: "invalidated", tags: ["source:chat"], text: "旧记忆")
        let transport = StubMemory2Transport(rawItems: [valid1, valid2], invalidatedItems: [inv1])
        let store = MemoryListStore(client: transport, characterId: "char-1", onSessionExpired: {})

        await store.load()
        XCTAssertEqual(store.items.count, 2)
        XCTAssertEqual(store.visibleCount, 2, "invalidated entries must never inflate visibleCount")
        XCTAssertEqual(store.totalCount, 2)

        await store.delete(store.items[0])
        XCTAssertEqual(store.items.count, 1)
        XCTAssertEqual(store.visibleCount, 1)
        XCTAssertEqual(store.totalCount, 1)
        XCTAssertEqual(store.lastDeletedItem?.id, "v1")

        await store.loadForgottenMemories()
        XCTAssertEqual(store.forgottenItems.map(\.id), ["v1", "i1"])

        let toRestore = try! XCTUnwrap(store.forgottenItems.first(where: { $0.id == "v1" }))
        let restored = await store.restore(toRestore)
        XCTAssertTrue(restored)
        XCTAssertEqual(store.items.count, 2)
        XCTAssertEqual(store.visibleCount, 2)
        XCTAssertNil(store.lastDeletedItem)
        let restoredIDs = await transport.restoredIDs
        XCTAssertEqual(restoredIDs, ["v1"])
    }

    func testFacetSelectionSendsMatchingBackendFilterParameters() async {
        let transport = StubMemory2Transport(
            rawItems: [.init(id: "v1", state: "valid", tags: ["source:diary"], text: "日记记忆")]
        )
        let store = MemoryListStore(client: transport, characterId: "char-1", onSessionExpired: {})
        await store.load()

        await store.selectFacet(.facts)
        await store.selectFacet(.observations)
        await store.selectFacet(.manual)
        await store.selectFacet(.social)
        await store.selectFacet(.currentIdentity, currentProfileId: "profile-42")

        let calls = await transport.listCalls
        XCTAssertEqual(calls.count, 6)
        XCTAssertEqual(calls[1].types, ["world", "experience"])
        XCTAssertEqual(calls[2].types, ["observation"])
        XCTAssertEqual(calls[3].tags, ["source:manual"])
        XCTAssertEqual(calls[3].tagsMatch, "all_strict")
        XCTAssertEqual(calls[4].tags, ["source:diary", "source:moment", "source:calendar"])
        XCTAssertEqual(calls[4].tagsMatch, "any")
        XCTAssertEqual(calls[5].tags, ["profile:profile-42"])
        XCTAssertEqual(calls[5].tagsMatch, "all_strict")
    }

    func testAddManualMemoryPollsOperationUntilCompletedAndReloads() async {
        let transport = StubMemory2Transport(
            rawItems: [],
            operationStatuses: ["pending", "processing", "completed"]
        )
        let store = MemoryListStore(
            client: transport,
            characterId: "char-1",
            operationPollDelays: [.milliseconds(1), .milliseconds(1), .milliseconds(1)],
            onSessionExpired: {}
        )
        await store.load()

        await transport.appendRawItem(.init(id: "new-1", state: "valid", tags: ["source:manual"], text: "生日是 3 月 12 日"))
        let accepted = await store.addManualMemory(content: "生日是 3 月 12 日", userProfileId: "p1")
        XCTAssertTrue(accepted)
        XCTAssertEqual(store.pendingOperation?.status, .processing)

        try? await Task.sleep(for: .milliseconds(80))
        XCTAssertNil(store.pendingOperation)
        XCTAssertEqual(store.items.map(\.id), ["new-1"])
        XCTAssertEqual(store.toast?.text, "好，TA 记住了")
        let pollCount = await transport.operationPollCount
        XCTAssertEqual(pollCount, 3)
    }

    func testAddManualMemorySurfacesFailureAndRetriesOperation() async {
        let transport = StubMemory2Transport(
            rawItems: [],
            operationStatuses: ["failed"]
        )
        let store = MemoryListStore(
            client: transport,
            characterId: "char-1",
            operationPollDelays: [.milliseconds(1)],
            onSessionExpired: {}
        )
        await store.load()

        let accepted = await store.addManualMemory(content: "不吃香菜", userProfileId: "p1")
        XCTAssertTrue(accepted)

        try? await Task.sleep(for: .milliseconds(60))
        if case .failed = store.pendingOperation?.status {
            // expected
        } else {
            XCTFail("Expected failed pendingOperation status, got \(String(describing: store.pendingOperation?.status))")
        }

        await transport.setOperationStatuses(["completed"])
        await store.retryPendingOperation()
        try? await Task.sleep(for: .milliseconds(60))

        let retried = await transport.retriedOperationIDs
        XCTAssertEqual(retried, ["op-manual-1"])
        XCTAssertNil(store.pendingOperation)
        XCTAssertEqual(store.toast?.text, "好，TA 记住了")
    }

    func testAddManualMemoryReportsTimedOutCalmlyWhenStillProcessing() async {
        let transport = StubMemory2Transport(
            rawItems: [],
            operationStatuses: ["pending", "running"]
        )
        let store = MemoryListStore(
            client: transport,
            characterId: "char-1",
            operationPollDelays: [.milliseconds(1), .milliseconds(1)],
            onSessionExpired: {}
        )
        await store.load()

        let accepted = await store.addManualMemory(content: "明天早起", userProfileId: "p1")
        XCTAssertTrue(accepted)

        try? await Task.sleep(for: .milliseconds(60))
        XCTAssertEqual(store.pendingOperation?.status, .timedOut)
        XCTAssertEqual(store.toast?.text, "已提交，TA 正在整理这段记忆")
    }

    func testMentalModelStoreCRUDAndRefresh() async {
        let transport = StubMemory2Transport()
        let store = MentalModelStore(client: transport, characterId: "char-1", onSessionExpired: {})

        await store.load()
        XCTAssertEqual(store.phase, .loaded)
        XCTAssertEqual(store.items.count, 1)

        let createResult = await store.create(name: "生活节奏", sourceQuery: "我最近在忙什么")
        XCTAssertEqual(createResult, .accepted)
        XCTAssertEqual(store.items.first?.id, "mm-new")

        let created = store.items[0]
        let updateResult = await store.update(created, name: "近期节奏", sourceQuery: "我最近的状态")
        XCTAssertEqual(updateResult, .accepted)
        XCTAssertEqual(store.items[0].name, "近期节奏")

        await store.refresh(store.items[0])
        let refreshed = await transport.refreshedMentalModelIDs
        XCTAssertEqual(refreshed, ["mm-new"])

        await store.delete(store.items[0])
        let deleted = await transport.deletedMentalModelIDs
        XCTAssertEqual(deleted, ["mm-new"])
        XCTAssertEqual(store.items.count, 1)
    }

    func testMemoryAskStoreQueriesReflectAndParsesSupportingFacts() async {
        let transport = StubMemory2Transport()
        let store = MemoryAskStore(client: transport, characterId: "char-1", onSessionExpired: {})

        XCTAssertEqual(store.mode, .reflect)
        store.query = "   "
        await store.submit()
        XCTAssertEqual(store.errorMessage, "先写下你想问的问题吧")

        store.query = "我最近喜欢什么"
        await store.submit()
        XCTAssertNil(store.errorMessage)
        XCTAssertEqual(store.answerText, "你最近很喜欢海边和手冲咖啡。")
        XCTAssertEqual(store.recalledFacts.count, 1)
        XCTAssertEqual(store.recalledFacts.first?.source, .diary)
        let calls = await transport.queryCalls
        XCTAssertEqual(calls.count, 1)
        XCTAssertEqual(calls[0].mode, "reflect")
    }

    func testCancelPendingTasksClearsProcessingPendingOperation() async {
        let transport = StubMemory2Transport(
            rawItems: [],
            operationStatuses: ["pending", "pending", "pending"]
        )
        let store = MemoryListStore(
            client: transport,
            characterId: "char-1",
            operationPollDelays: [.seconds(5), .seconds(5)],
            onSessionExpired: {}
        )
        await store.load()

        let accepted = await store.addManualMemory(content: "晚上十点喝温水", userProfileId: "p1")
        XCTAssertTrue(accepted)
        XCTAssertEqual(store.pendingOperation?.status, .processing)

        store.cancelPendingTasks()
        XCTAssertNil(store.pendingOperation, "cancelPendingTasks must never strand pendingOperation in .processing")
    }

    func testFacetSwitchDoesNotCancelOrStrandInFlightManualOperationPolling() async {
        let transport = StubMemory2Transport(
            rawItems: [.init(id: "m1", state: "valid", tags: ["source:manual"], text: "喜欢红茶")],
            operationStatuses: ["pending", "completed"]
        )
        let store = MemoryListStore(
            client: transport,
            characterId: "char-1",
            operationPollDelays: [.milliseconds(20), .milliseconds(20)],
            onSessionExpired: {}
        )
        await store.load()

        let accepted = await store.addManualMemory(content: "喜欢乌龙茶", userProfileId: "p1")
        XCTAssertTrue(accepted)
        XCTAssertEqual(store.pendingOperation?.status, .processing)

        await store.selectFacet(.manual)
        try? await Task.sleep(for: .milliseconds(120))

        XCTAssertNil(store.pendingOperation)
        XCTAssertEqual(store.activeFacet, .manual)
        XCTAssertEqual(store.toast?.text, "好，TA 记住了")
    }

    func testFailedFacetSwitchPreservesPreviousCriteriaItemsAndCount() async {
        let initial = Components.Schemas.MemoryListItem(id: "v1", state: "valid", tags: ["source:manual"], text: "喜欢乌龙茶")
        let transport = StubMemory2Transport(rawItems: [initial])
        let store = MemoryListStore(client: transport, characterId: "char-1", onSessionExpired: {})
        await store.load()
        XCTAssertEqual(store.activeFacet, .all)
        XCTAssertEqual(store.visibleCount, 1)

        await transport.setFailNextList(true)
        await store.selectFacet(.observations)

        XCTAssertEqual(store.activeFacet, .all, "failed facet switch must keep previous activeFacet")
        XCTAssertEqual(store.items.map(\.id), ["v1"])
        XCTAssertEqual(store.visibleCount, 1)
        XCTAssertEqual(store.searchError, "筛选暂时没响应，请重试")

        await transport.setFilteredItemsOverride([])
        await store.retryLastFailedCriteria()
        XCTAssertEqual(store.activeFacet, .observations)
        XCTAssertNil(store.searchError)
        XCTAssertTrue(store.items.isEmpty)
        XCTAssertEqual(store.visibleCount, 0)
    }

    func testRestoreUnderActiveFacetDoesNotInjectNonMatchingItem() async {
        let manualItem = Components.Schemas.MemoryListItem(id: "m1", state: "valid", tags: ["source:manual"], text: "不吃辣")
        let forgottenDiary = Components.Schemas.MemoryListItem(id: "d1", state: "invalidated", tags: ["source:diary"], text: "周二看了电影")
        let transport = StubMemory2Transport(rawItems: [manualItem], invalidatedItems: [forgottenDiary])
        await transport.setFilteredItemsOverride([manualItem])
        let store = MemoryListStore(client: transport, characterId: "char-1", onSessionExpired: {})
        await store.load()
        await store.selectFacet(.manual)
        XCTAssertEqual(store.items.map(\.id), ["m1"])

        await store.loadForgottenMemories()
        let diaryToRestore = try! XCTUnwrap(store.forgottenItems.first(where: { $0.id == "d1" }))
        let restored = await store.restore(diaryToRestore)
        XCTAssertTrue(restored)
        XCTAssertEqual(store.items.map(\.id), ["m1"], "restoring a diary item under .manual filter must not inject it")
        XCTAssertEqual(store.visibleCount, 1)
    }

    func testCurrentIdentityFacetRejectsNilOrBlankProfileId() async {
        XCTAssertFalse(MemoryFacet.visibleFacets(showsIdentityUI: true, currentProfileId: nil).contains(.currentIdentity))
        XCTAssertFalse(MemoryFacet.visibleFacets(showsIdentityUI: true, currentProfileId: "   ").contains(.currentIdentity))
        XCTAssertTrue(MemoryFacet.visibleFacets(showsIdentityUI: true, currentProfileId: "p-1").contains(.currentIdentity))

        let transport = StubMemory2Transport(rawItems: [.init(id: "v1", state: "valid", tags: [], text: "记忆")])
        let store = MemoryListStore(client: transport, characterId: "char-1", onSessionExpired: {})
        await store.load()
        let callsBefore = await transport.listCalls.count

        await store.selectFacet(.currentIdentity, currentProfileId: nil)
        await store.selectFacet(.currentIdentity, currentProfileId: "   ")

        let callsAfter = await transport.listCalls.count
        XCTAssertEqual(callsBefore, callsAfter, "guard must block .currentIdentity requests without a profileId")
        XCTAssertEqual(store.activeFacet, .all)
    }

    func testMemoryAskStoreParsesBasedOnAndCancelPreventsStaleSessionExpired() async {
        let parsed = MemoryRecalledFact.parseBasedOn([
            "memories": [
                ["id": "b1", "text": "喜欢桂花乌龙", "tags": ["source:manual"], "mentioned_at": "2026-12-10T09:00:00Z"],
            ],
        ])
        XCTAssertEqual(parsed.count, 1)
        XCTAssertEqual(parsed.first?.id, "b1")
        XCTAssertEqual(parsed.first?.source, .manual)

        let transport = StubMemory2Transport()
        await transport.setQueryDelay(.milliseconds(40))
        await transport.setQueryError(APIError.unauthenticated)
        var sessionExpiredCalled = false
        let store = MemoryAskStore(client: transport, characterId: "char-1") {
            sessionExpiredCalled = true
        }
        store.query = "我喜欢喝什么"
        let task = Task { await store.submit() }
        try? await Task.sleep(for: .milliseconds(10))
        store.cancel()
        await task.value

        XCTAssertFalse(sessionExpiredCalled, "cancelled MemoryAskStore must not fire stale onSessionExpired")
        XCTAssertFalse(store.isLoading)
    }
}
