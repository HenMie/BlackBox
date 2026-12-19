import Foundation
import Networking
import XCTest
@testable import BlackBox

/// 日记记忆同步(五期 Hindsight 降级)的 App 层测试:
/// 重试成功更新条目状态、401 统一走 session 过期、409 保持原状。
@MainActor
final class DiaryMemorySyncTests: XCTestCase {

    private final class StubURLProtocol: URLProtocol {
        nonisolated(unsafe) static var handler: ((URLRequest) throws -> (HTTPURLResponse, Data))?

        override class func canInit(with request: URLRequest) -> Bool { true }
        override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

        override func startLoading() {
            guard let handler = Self.handler else {
                client?.urlProtocol(self, didFailWithError: URLError(.unknown))
                return
            }
            do {
                let (response, data) = try handler(request)
                client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
                client?.urlProtocol(self, didLoad: data)
                client?.urlProtocolDidFinishLoading(self)
            } catch {
                client?.urlProtocol(self, didFailWithError: error)
            }
        }

        override func stopLoading() {}
    }

    private let baseURL = URL(string: "http://127.0.0.1:8080")!
    private let entryId = "d1111111-2222-3333-4444-555555555555"
    private let characterId = "c1111111-2222-3333-4444-555555555555"
    private let userId = "u1111111-2222-3333-4444-555555555555"

    private func makeClient() -> BlackBoxClient {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [StubURLProtocol.self]
        return BlackBoxClient(
            baseURL: baseURL,
            refreshTokenStorage: InMemoryRefreshTokenStorage(),
            urlSession: URLSession(configuration: configuration)
        )
    }

    private func entryJSON(status: String) -> String {
        """
        {"id":"\(entryId)","user_id":"\(userId)","character_id":"\(characterId)",\
        "entry_date":"2026-02-09","content":"今天晒太阳。","scope":"diary",\
        "created_at":"2026-02-09T08:00:00Z","memory_sync_status":"\(status)",\
        "memory_operation_id":null,"memory_sync_error":null}
        """
    }

    private func respond(_ request: URLRequest, status: Int, json: String) -> (HTTPURLResponse, Data) {
        let response = HTTPURLResponse(
            url: request.url!,
            statusCode: status,
            httpVersion: nil,
            headerFields: ["Content-Type": "application/json"]
        )!
        return (response, Data(json.utf8))
    }

    /// 默认 stub:list 返回一条 failed 条目;memory-sync 按给定状态/码响应;
    /// 401 路径会触发 AuthMiddleware 刷新,refresh 统一按会话吊销 401。
    private func stubListFailed(retryStatus: Int, retryBody: String) {
        StubURLProtocol.handler = { request in
            let url = try XCTUnwrap(request.url)
            if url.path.hasSuffix("/auth/refresh") {
                return self.respond(
                    request,
                    status: 401,
                    json: #"{"code":"auth_session_revoked","message":"revoked","retryable":false}"#
                )
            }
            if url.path.hasSuffix("/memory-sync") {
                return self.respond(request, status: retryStatus, json: retryBody)
            }
            return self.respond(
                request,
                status: 200,
                json: #"{"entries":[\#(self.entryJSON(status: "failed"))],"total":1}"#
            )
        }
    }

    private func seedTokens(_ client: BlackBoxClient) async throws {
        try await client.session.tokenStore.setTokens(
            TokenPair(accessToken: "at-test", refreshToken: "rt-test")
        )
    }

    private func makeStore(
        client: BlackBoxClient,
        onSessionExpired: @escaping () -> Void = {}
    ) -> DiaryStore {
        DiaryStore(
            client: client,
            characterId: characterId,
            diaryEnabled: true,
            memoryEnabled: true,
            onSessionExpired: onSessionExpired
        )
    }

    func testDiaryRangeUsesTheSelectedTimeZoneAtMidnight() async throws {
        let capture = DiaryRequestCapture()
        StubURLProtocol.handler = { @Sendable request in
            capture.record(request)
            return (HTTPURLResponse(url: request.url!, statusCode: 200, httpVersion: nil,
                headerFields: ["Content-Type":"application/json"])!, Data("{\"entries\":[],\"total\":0}".utf8))
        }
        let store = DiaryStore(client: makeClient(), characterId: characterId, diaryEnabled: true,
            timeZone: TimeZone(identifier: "Asia/Tokyo")!,
            now: { Date(timeIntervalSince1970: 0) }, onSessionExpired: {})
        await store.load()
        XCTAssertEqual(capture.start, "1970-01-01")
        XCTAssertEqual(capture.end, "1970-01-31")
        await store.load(timeZone: TimeZone(identifier: "America/Los_Angeles")!)
        XCTAssertEqual(capture.start, "1969-12-01")
        XCTAssertEqual(capture.end, "1969-12-31")
    }

    func testDisabledAutomaticDiaryStillLoadsHistory() async throws {
        stubListFailed(retryStatus: 409, retryBody: "{}")
        let store = DiaryStore(client: makeClient(), characterId: characterId,
            diaryEnabled: false, onSessionExpired: {})

        await store.load()

        XCTAssertEqual(store.phase, .loaded)
        XCTAssertEqual(store.entries.first?.id, entryId)
    }

    func testHomePreviewLoadsExcerptsThenFetchesFullEntryOnlyOnOpen() async throws {
        let requests = DiaryRequestCapture()
        StubURLProtocol.handler = { request in
            requests.record(request)
            if request.url?.path == "/api/v1/diary/recent" {
                return self.respond(request, status: 200, json:
                    "{\"entries\":[{\"id\":\"\(self.entryId)\",\"entry_date\":\"2026-02-09\",\"excerpt\":\"# 今天\"}]}")
            }
            return self.respond(request, status: 200, json: self.entryJSON(status: "completed"))
        }
        let store = DiaryPreviewStore(client: makeClient(), characterId: characterId, onSessionExpired: {})

        await store.load()

        XCTAssertEqual(requests.paths, ["/api/v1/diary/recent"])
        let preview = try XCTUnwrap(store.entries.first)
        XCTAssertEqual(preview.excerpt, "今天")
        let entry = await store.open(preview)
        XCTAssertEqual(requests.paths, ["/api/v1/diary/recent", "/api/v1/diary"])
        XCTAssertEqual(entry?.content, "今天晒太阳。")
        XCTAssertNil(store.loadingEntryId)
    }

    func testFailedFullEntryLoadDoesNotOpenExcerptAsDiary() async throws {
        StubURLProtocol.handler = { request in
            if request.url?.path == "/api/v1/diary/recent" {
                return self.respond(request, status: 200, json:
                    "{\"entries\":[{\"id\":\"\(self.entryId)\",\"entry_date\":\"2026-02-09\",\"excerpt\":\"今天\"}]}")
            }
            throw URLError(.notConnectedToInternet)
        }
        let store = DiaryPreviewStore(client: makeClient(), characterId: characterId, onSessionExpired: {})
        await store.load()
        let preview = try XCTUnwrap(store.entries.first)

        let entry = await store.open(preview)

        XCTAssertNil(entry)
        XCTAssertNotNil(store.errorMessage)
        XCTAssertEqual(store.entries.first?.id, entryId)
        XCTAssertNil(store.loadingEntryId)
    }

    func testMonthNavigationIncludesLeapDayAndPreservesSelectionAcrossTimezoneChanges() async throws {
        let capture = DiaryRequestCapture()
        StubURLProtocol.handler = { @Sendable request in
            capture.record(request)
            return (HTTPURLResponse(url: request.url!, statusCode: 200, httpVersion: nil,
                headerFields: ["Content-Type":"application/json"])!, Data("{\"entries\":[],\"total\":0}".utf8))
        }
        let fixedDate = ISO8601DateFormatter().date(from: "2024-03-01T00:00:00Z")!
        let store = DiaryStore(client: makeClient(), characterId: characterId, diaryEnabled: true,
            timeZone: TimeZone(secondsFromGMT: 0)!, now: { fixedDate }, onSessionExpired: {})

        await store.moveMonth(-1)
        XCTAssertEqual(capture.start, "2024-02-01")
        XCTAssertEqual(capture.end, "2024-02-29")
        await store.moveMonth(-2)
        XCTAssertEqual(capture.start, "2023-12-01")
        await store.load(timeZone: TimeZone(identifier: "Asia/Tokyo")!)
        XCTAssertEqual(capture.start, "2023-12-01")
        await store.jumpToCurrentMonth()
        XCTAssertEqual(capture.start, "2024-03-01")
    }

    func testDateSelectionLoadsItsMonthInAccountTimezoneAndSurvivesRefresh() async throws {
        let capture = DiaryRequestCapture()
        StubURLProtocol.handler = { @Sendable request in
            capture.record(request)
            return (HTTPURLResponse(url: request.url!, statusCode: 200, httpVersion: nil,
                headerFields: ["Content-Type":"application/json"])!, Data("{\"entries\":[],\"total\":0}".utf8))
        }
        let selected = ISO8601DateFormatter().date(from: "2024-03-01T00:30:00Z")!
        let store = DiaryStore(client: makeClient(), characterId: characterId, diaryEnabled: false,
            timeZone: TimeZone(identifier: "America/Los_Angeles")!, onSessionExpired: {})

        await store.selectMonth(containing: selected)
        XCTAssertEqual(capture.start, "2024-02-01")
        XCTAssertEqual(capture.end, "2024-02-29")
        await store.load()
        XCTAssertEqual(store.year, 2024)
        XCTAssertEqual(store.month, 2)
        XCTAssertEqual(capture.start, "2024-02-01")
    }

    func testRefreshFailureKeepsEntriesAndExposesErrorThenRecovers() async throws {
        stubListFailed(retryStatus: 409, retryBody: "{}")
        let store = makeStore(client: makeClient())
        await store.load()
        StubURLProtocol.handler = { _ in throw URLError(.notConnectedToInternet) }

        await store.load()

        XCTAssertEqual(store.phase, .loaded)
        XCTAssertEqual(store.entries.first?.id, entryId)
        XCTAssertNotNil(store.errorMessage)

        stubListFailed(retryStatus: 409, retryBody: "{}")
        await store.load()
        XCTAssertNil(store.errorMessage)
    }

    func testFailedMonthChangeDoesNotShowPreviousMonthsEntries() async throws {
        stubListFailed(retryStatus: 409, retryBody: "{}")
        let store = makeStore(client: makeClient())
        await store.load()
        StubURLProtocol.handler = { _ in throw URLError(.notConnectedToInternet) }

        await store.moveMonth(-1)

        XCTAssertEqual(store.phase, .failed)
        XCTAssertTrue(store.entries.isEmpty)
        XCTAssertNotNil(store.errorMessage)
    }

    func testLateMonthResponseCannotReplaceTheSelectedMonth() async throws {
        let gate = DiaryMonthGate()
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        let oldEntries = try decoder.decode(Components.Schemas.DiaryListResponse.self,
            from: Data("{\"entries\":[\(entryJSON(status: "completed"))],\"total\":1}".utf8))
        let client = DiaryMonthTransport(gate: gate)
        let store = DiaryStore(client: client, characterId: characterId, diaryEnabled: true,
            timeZone: TimeZone(secondsFromGMT: 0)!, now: { Date(timeIntervalSince1970: 0) }, onSessionExpired: {})
        let first = Task { await store.load() }
        await gate.waitForRequest()

        await store.moveMonth(-1)
        await gate.finish(.success(oldEntries))
        await first.value

        XCTAssertEqual(store.year, 1969)
        XCTAssertEqual(store.month, 12)
        XCTAssertTrue(store.entries.isEmpty)
        XCTAssertEqual(store.phase, .loaded)
    }

    func testLateMonthUnauthorizedDoesNotExpireTheNewRequest() async throws {
        let gate = DiaryMonthGate()
        var expired = false
        let store = DiaryStore(client: DiaryMonthTransport(gate: gate), characterId: characterId,
            diaryEnabled: true, onSessionExpired: { expired = true })
        let first = Task { await store.load() }
        await gate.waitForRequest()

        await store.moveMonth(-1)
        await gate.finish(.failure(APIError.unauthenticated))
        await first.value

        XCTAssertFalse(expired)
        XCTAssertNil(store.errorMessage)
        XCTAssertEqual(store.phase, .loaded)
    }

    func testEntrySummaryMapsMemorySyncStatus() async throws {
        stubListFailed(retryStatus: 409, retryBody: #"{"code":"conflict","message":"x","retryable":false}"#)
        let store = makeStore(client: makeClient())

        await store.load()

        let entry = try XCTUnwrap(store.entries.first)
        XCTAssertEqual(entry.memorySyncStatus, "failed")
    }

    private func detailEntry(_ status: String) throws -> Components.Schemas.DiaryEntryResponse {
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        return try decoder.decode(Components.Schemas.DiaryEntryResponse.self, from: Data(entryJSON(status: status).utf8))
    }

    func testDetailObservesProcessingUntilCompletedAndUpdatesTheReadingSource() async throws {
        let processing = try detailEntry("processing")
        let complete = try detailEntry("completed")
        let client = DiaryDetailTransport(responses: [.success(try detailEntry("pending")), .success(processing), .success(complete)])
        var updates: [String] = []
        let store = DiaryDetailStore(entry: DiaryEntrySummary(processing), characterId: characterId,
            client: client, sleep: {}, onSessionExpired: {}, onUpdate: { updates.append($0.memorySyncStatus) })

        await store.observe()

        XCTAssertEqual(updates, ["pending", "processing", "completed"])
        XCTAssertEqual(store.entry.memorySyncStatus, "completed")
        let calls = await client.readCount
        XCTAssertEqual(calls, 3)
        XCTAssertNil(store.errorMessage)
    }

    func testDetailReadFailurePreservesContentAndDoesNotRetryMemoryAutomatically() async throws {
        let initial = try detailEntry("processing")
        let client = DiaryDetailTransport(responses: [.failure(.http(statusCode: 503, code: nil, message: "unavailable", retryable: true))])
        let store = DiaryDetailStore(entry: DiaryEntrySummary(initial), characterId: characterId,
            client: client, sleep: {}, onSessionExpired: {})

        await store.observe()

        XCTAssertEqual(store.entry.content, initial.content)
        XCTAssertEqual(store.entry.memorySyncStatus, "processing")
        XCTAssertNotNil(store.errorMessage)
        let writes = await client.retryCount
        XCTAssertEqual(writes, 0)
    }

    func testDetailRetryUsesMemoryEndpointThenReconcilesWithoutRegeneration() async throws {
        let initial = try detailEntry("failed")
        let client = DiaryDetailTransport(responses: [.success(try detailEntry("completed"))],
            retry: .success(try detailEntry("processing")))
        let store = DiaryDetailStore(entry: DiaryEntrySummary(initial), characterId: characterId,
            client: client, sleep: {}, onSessionExpired: {})

        await store.retryMemorySync()

        XCTAssertEqual(store.entry.memorySyncStatus, "processing")
        XCTAssertEqual(store.observationRevision, 1)
        XCTAssertFalse(store.isRetrying)
        await store.observe()
        XCTAssertEqual(store.entry.memorySyncStatus, "completed")
        let writes = await client.retryCount
        XCTAssertEqual(writes, 1)
    }

    func testDetailRetryFailureRemainsVisibleAndPreservesEntry() async throws {
        let initial = try detailEntry("failed")
        let client = DiaryDetailTransport(responses: [], retry: .failure(.http(statusCode: 409, code: nil, message: "failed", retryable: false)))
        let store = DiaryDetailStore(entry: DiaryEntrySummary(initial), characterId: characterId,
            client: client, sleep: {}, onSessionExpired: {})

        await store.retryMemorySync()

        XCTAssertEqual(store.entry, DiaryEntrySummary(initial))
        XCTAssertNotNil(store.retryErrorMessage)
        XCTAssertFalse(store.isRetrying)
        XCTAssertEqual(store.observationRevision, 0)
    }

    func testDetailPauseFencesLateResponseAndResumeReadsServerAgain() async throws {
        let initial = try detailEntry("processing")
        let gate = DiaryEntryGate()
        let client = DiaryDetailTransport(responses: [.success(try detailEntry("completed"))], firstRead: gate)
        let store = DiaryDetailStore(entry: DiaryEntrySummary(initial), characterId: characterId,
            client: client, sleep: {}, onSessionExpired: {})
        let observation = Task { await store.observe() }
        await gate.waitForRequest()

        store.invalidate()
        await gate.finish(.success(try detailEntry("failed")))
        await observation.value

        XCTAssertEqual(store.entry.memorySyncStatus, "processing")
        await store.observe()
        XCTAssertEqual(store.entry.memorySyncStatus, "completed")
    }

    func testDetailLateUnauthorizedCannotExpireSessionAfterLeaving() async throws {
        let gate = DiaryEntryGate()
        let client = DiaryDetailTransport(responses: [], firstRead: gate)
        var expired = false
        let store = DiaryDetailStore(entry: DiaryEntrySummary(try detailEntry("processing")), characterId: characterId,
            client: client, sleep: {}, onSessionExpired: { expired = true })
        let observation = Task { await store.observe() }
        await gate.waitForRequest()
        store.invalidate()
        await gate.finish(.failure(.unauthenticated))
        await observation.value
        XCTAssertFalse(expired)
        XCTAssertNil(store.errorMessage)
    }

    func testDetailReconciliationUpdatesExistingMonthEntry() async throws {
        stubListFailed(retryStatus: 409, retryBody: "{}")
        let month = makeStore(client: makeClient())
        await month.load()
        let initial = try XCTUnwrap(month.entries.first)
        let client = DiaryDetailTransport(responses: [.success(try detailEntry("completed"))])
        let detail = DiaryDetailStore(entry: initial, characterId: characterId, client: client,
            onSessionExpired: {}, onUpdate: { month.noteUpdated($0) })

        await detail.observe()

        XCTAssertEqual(month.entries.first?.memorySyncStatus, "completed")
    }

    func testRetrySuccessUpdatesEntryStatus() async throws {
        stubListFailed(retryStatus: 200, retryBody: entryJSON(status: "processing"))
        let store = makeStore(client: makeClient())
        await store.load()

        let detail = DiaryDetailStore(entry: try XCTUnwrap(store.entries.first), characterId: characterId,
            client: makeClient(), onSessionExpired: {}, onUpdate: { store.noteUpdated($0) })
        await detail.retryMemorySync()

        XCTAssertEqual(detail.entry.memorySyncStatus, "processing")
        XCTAssertEqual(store.entries.first?.memorySyncStatus, "processing")
    }

    func testRetryUnauthorizedReportsSessionExpired() async throws {
        stubListFailed(
            retryStatus: 401,
            retryBody: #"{"code":"auth_session_revoked","message":"revoked","retryable":false}"#
        )
        var sessionExpiredCount = 0
        let client = makeClient()
        try await seedTokens(client)
        let store = makeStore(client: client) { sessionExpiredCount += 1 }
        await store.load()

        let detail = DiaryDetailStore(entry: try XCTUnwrap(store.entries.first), characterId: characterId,
            client: client, onSessionExpired: { sessionExpiredCount += 1 }, onUpdate: { store.noteUpdated($0) })
        await detail.retryMemorySync()

        XCTAssertEqual(detail.entry.memorySyncStatus, "failed")
        XCTAssertEqual(sessionExpiredCount, 1)
        XCTAssertEqual(store.entries.first?.memorySyncStatus, "failed")
    }

    func testRetryConflictKeepsEntryUntouched() async throws {
        stubListFailed(
            retryStatus: 409,
            retryBody: #"{"code":"conflict","message":"nothing to retry","retryable":false}"#
        )
        let store = makeStore(client: makeClient())
        await store.load()

        let detail = DiaryDetailStore(entry: try XCTUnwrap(store.entries.first), characterId: characterId,
            client: makeClient(), onSessionExpired: {}, onUpdate: { store.noteUpdated($0) })
        await detail.retryMemorySync()

        XCTAssertNotNil(detail.retryErrorMessage)
        XCTAssertEqual(store.entries.first?.memorySyncStatus, "failed")
    }

    func testSearchQueryForwardsQParameterAndOmitsWhenBlank() async throws {
        let capture = DiaryRequestCapture()
        StubURLProtocol.handler = { @Sendable request in
            capture.record(request)
            return (HTTPURLResponse(url: request.url!, statusCode: 200, httpVersion: nil,
                headerFields: ["Content-Type":"application/json"])!, Data("{\"entries\":[],\"total\":0}".utf8))
        }
        let store = DiaryStore(
            client: makeClient(),
            characterId: characterId,
            diaryEnabled: true,
            timeZone: TimeZone(identifier: "UTC")!,
            now: { ISO8601DateFormatter().date(from: "2026-12-19T12:00:00Z")! },
            onSessionExpired: {}
        )
        await store.load()
        XCTAssertNil(capture.q)

        await store.setSearchQuery("  海边  ")
        XCTAssertEqual(store.searchQuery, "海边")
        XCTAssertEqual(capture.q, "海边")

        await store.setSearchQuery("   ")
        XCTAssertEqual(store.searchQuery, "")
        XCTAssertNil(capture.q)
    }

    func testMonthPositionAndWriteDateRangeGuardFutureDates() async throws {
        let fixedNow = ISO8601DateFormatter().date(from: "2026-12-19T12:00:00Z")!
        stubListFailed(retryStatus: 409, retryBody: "{}")
        let store = DiaryStore(
            client: makeClient(),
            characterId: characterId,
            diaryEnabled: true,
            timeZone: TimeZone(identifier: "UTC")!,
            now: { fixedNow },
            onSessionExpired: {}
        )
        XCTAssertEqual(store.monthPosition, .current)
        XCTAssertTrue(store.isViewingCurrentMonth)

        await store.moveMonth(-1)
        XCTAssertEqual(store.monthPosition, .past)
        XCTAssertFalse(store.isViewingCurrentMonth)
        XCTAssertEqual(
            CalendarStore.dateString(for: store.defaultWriteDate(), timeZone: TimeZone(identifier: "UTC")!),
            "2026-11-30"
        )
        XCTAssertLessThanOrEqual(store.writeDateRange().upperBound, fixedNow)

        await store.moveMonth(2)
        XCTAssertEqual(store.monthPosition, .future)
    }

    func testRemoveEntryDeletesLocally() async throws {
        stubListFailed(retryStatus: 409, retryBody: "{}")
        let store = makeStore(client: makeClient())
        await store.load()
        XCTAssertEqual(store.entries.count, 1)
        store.removeEntry(id: entryId)
        XCTAssertTrue(store.entries.isEmpty)
    }
}

private actor DiaryMonthGate {
    private var request: CheckedContinuation<Components.Schemas.DiaryListResponse, any Error>?
    private var observer: CheckedContinuation<Void, Never>?

    func call() async throws -> Components.Schemas.DiaryListResponse {
        try await withCheckedThrowingContinuation {
            request = $0
            observer?.resume()
            observer = nil
        }
    }

    func waitForRequest() async {
        if request != nil { return }
        await withCheckedContinuation { observer = $0 }
    }

    func finish(_ result: Result<Components.Schemas.DiaryListResponse, any Error>) {
        request?.resume(with: result)
        request = nil
    }
}

private actor DiaryEntryGate {
    private var continuation: CheckedContinuation<Components.Schemas.DiaryEntryResponse, any Error>?
    private var observer: CheckedContinuation<Void, Never>?
    func call() async throws -> Components.Schemas.DiaryEntryResponse {
        try await withCheckedThrowingContinuation {
            continuation = $0
            observer?.resume()
            observer = nil
        }
    }
    func waitForRequest() async {
        if continuation != nil { return }
        await withCheckedContinuation { observer = $0 }
    }
    func finish(_ result: Result<Components.Schemas.DiaryEntryResponse, APIError>) {
        continuation?.resume(with: result.mapError { $0 as any Error })
        continuation = nil
    }
}

private actor DiaryDetailTransport: DiaryTransporting {
    private var responses: [Result<Components.Schemas.DiaryEntryResponse, APIError>]
    private let retry: Result<Components.Schemas.DiaryEntryResponse, APIError>?
    private var firstRead: DiaryEntryGate?
    private(set) var readCount = 0
    private(set) var retryCount = 0
    init(responses: [Result<Components.Schemas.DiaryEntryResponse, APIError>],
         retry: Result<Components.Schemas.DiaryEntryResponse, APIError>? = nil, firstRead: DiaryEntryGate? = nil) {
        self.responses = responses
        self.retry = retry
        self.firstRead = firstRead
    }
    func diaryEntry(characterId: String, date: String) async throws -> Components.Schemas.DiaryEntryResponse {
        readCount += 1
        if let gate = firstRead {
            firstRead = nil
            return try await gate.call()
        }
        return try responses.removeFirst().get()
    }
    func retryDiaryMemorySync(entryId: String) async throws -> Components.Schemas.DiaryEntryResponse {
        retryCount += 1
        return try retry!.get()
    }
    func listDiaryEntries(characterId: String, from: String, to: String) async throws -> Components.Schemas.DiaryListResponse {
        throw URLError(.unsupportedURL)
    }
    func recentDiaryEntries(characterId: String) async throws -> [Components.Schemas.DiaryPreviewResponse] {
        throw URLError(.unsupportedURL)
    }
}

private actor DiaryMonthTransport: DiaryTransporting {
    let gate: DiaryMonthGate
    private var requested = false
    init(gate: DiaryMonthGate) { self.gate = gate }

    func listDiaryEntries(characterId: String, from: String, to: String) async throws -> Components.Schemas.DiaryListResponse {
        if !requested {
            requested = true
            return try await gate.call()
        }
        return .init(entries: [], total: 0)
    }

    func recentDiaryEntries(characterId: String) async throws -> [Components.Schemas.DiaryPreviewResponse] {
        throw URLError(.unsupportedURL)
    }

    func diaryEntry(characterId: String, date: String) async throws -> Components.Schemas.DiaryEntryResponse {
        throw URLError(.unsupportedURL)
    }

    func retryDiaryMemorySync(entryId: String) async throws -> Components.Schemas.DiaryEntryResponse {
        throw URLError(.unsupportedURL)
    }
}

nonisolated private final class DiaryRequestCapture: @unchecked Sendable {
    private let lock = NSLock()
    private var value: String?
    private var fromValue: String?
    private var qValue: String?
    private var recordedPaths: [String] = []
    func record(_ request: URLRequest) {
        lock.lock()
        defer { lock.unlock() }
        let items = URLComponents(url: request.url!, resolvingAgainstBaseURL: false)?.queryItems
        value = items?.first { $0.name == "to" }?.value
        fromValue = items?.first { $0.name == "from" }?.value
        qValue = items?.first { $0.name == "q" }?.value
        recordedPaths.append(request.url!.path)
    }
    var q: String? {
        lock.lock()
        defer { lock.unlock() }
        return qValue
    }
    var paths: [String] {
        lock.lock()
        defer { lock.unlock() }
        return recordedPaths
    }
    var start: String? {
        lock.lock()
        defer { lock.unlock() }
        return fromValue
    }
    var end: String? {
        lock.lock()
        defer { lock.unlock() }
        return value
    }
}
