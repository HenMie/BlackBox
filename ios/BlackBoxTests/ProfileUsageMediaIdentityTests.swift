import Foundation
import Networking
import XCTest
@testable import BlackBox

@MainActor
final class ProfileUsageMediaIdentityTests: XCTestCase {
    // MARK: - ChatTimestampFormatter

    func testChatTimestampFormatterCoversAllFormatsAndTimeZones() throws {
        var utc = Calendar(identifier: .gregorian)
        utc.timeZone = try XCTUnwrap(TimeZone(secondsFromGMT: 0))
        let tokyo = try XCTUnwrap(TimeZone(identifier: "Asia/Tokyo"))

        let now = try XCTUnwrap(utc.date(from: DateComponents(year: 2026, month: 3, day: 15, hour: 16, minute: 30)))
        let twoMinutesAgo = now.addingTimeInterval(-120)
        let threeHoursAgo = now.addingTimeInterval(-3 * 3600)
        let yesterday = try XCTUnwrap(utc.date(from: DateComponents(year: 2026, month: 3, day: 14, hour: 21, minute: 5)))
        let lastYear = try XCTUnwrap(utc.date(from: DateComponents(year: 2025, month: 12, day: 31, hour: 23, minute: 45)))

        XCTAssertEqual(ChatTimestampFormat.allCases.map(\.rawValue), ["time_only", "time_with_date", "relative"])
        XCTAssertEqual(ChatTimestampFormat.from(raw: "unknown"), .timeOnly)
        XCTAssertEqual(ChatTimestampFormat.from(raw: "time_with_date"), .timeWithDate)
        XCTAssertEqual(ChatTimestampFormat.from(raw: "relative"), .relative)

        // time_only respects timezone boundary
        XCTAssertEqual(
            ChatTimestampFormatter.string(for: now, format: .timeOnly, now: now, timeZone: utc.timeZone),
            "16:30"
        )
        XCTAssertEqual(
            ChatTimestampFormatter.string(for: now, format: .timeOnly, now: now, timeZone: tokyo),
            "01:30"
        )
        XCTAssertEqual(
            ChatTimestampFormatter.string(for: yesterday, format: .timeOnly, now: now, timeZone: utc.timeZone),
            "3月14日"
        )
        XCTAssertEqual(
            ChatTimestampFormatter.string(for: lastYear, format: .timeOnly, now: now, timeZone: utc.timeZone),
            "2025年12月31日"
        )

        // time_with_date includes date + time in target timezone
        XCTAssertEqual(
            ChatTimestampFormatter.string(for: now, format: .timeWithDate, now: now, timeZone: utc.timeZone),
            "3月15日 16:30"
        )
        XCTAssertEqual(
            ChatTimestampFormatter.string(for: now, format: .timeWithDate, now: now, timeZone: tokyo),
            "3月16日 01:30"
        )
        XCTAssertEqual(
            ChatTimestampFormatter.string(for: lastYear, format: .timeWithDate, now: now, timeZone: utc.timeZone),
            "2025年12月31日 23:45"
        )

        // relative covers just now / minutes / hours / yesterday / older
        XCTAssertEqual(
            ChatTimestampFormatter.string(for: now.addingTimeInterval(-20), format: .relative, now: now, timeZone: utc.timeZone),
            "刚刚"
        )
        XCTAssertEqual(
            ChatTimestampFormatter.string(for: twoMinutesAgo, format: .relative, now: now, timeZone: utc.timeZone),
            "2分钟前"
        )
        XCTAssertEqual(
            ChatTimestampFormatter.string(for: threeHoursAgo, format: .relative, now: now, timeZone: utc.timeZone),
            "3小时前"
        )
        XCTAssertEqual(
            ChatTimestampFormatter.string(for: yesterday, format: .relative, now: now, timeZone: utc.timeZone),
            "昨天 21:05"
        )
        XCTAssertEqual(
            ChatTimestampFormatter.string(for: lastYear, format: .relative, now: now, timeZone: utc.timeZone),
            "2025年12月31日 23:45"
        )
    }

    // MARK: - CharacterCreateIdempotencyTracker

    func testCharacterCreateIdempotencyKeyStableAcrossRetriesAndResetsOnChangeOrSuccess() {
        final class CounterBox: @unchecked Sendable {
            private let lock = NSLock()
            private var value = 0
            func next() -> String {
                lock.withLock {
                    value += 1
                    return "uuid-\(value)"
                }
            }
        }
        let counter = CounterBox()
        var tracker = CharacterCreateIdempotencyTracker {
            counter.next()
        }

        let first = tracker.keyForAttempt(name: "小满", imageData: nil)
        let retry = tracker.keyForAttempt(name: " 小满 ", imageData: nil)
        XCTAssertEqual(first, "uuid-1")
        XCTAssertEqual(retry, "uuid-1", "Retry with identical input must reuse Idempotency-Key")

        tracker.recordUploadedAvatar(url: "https://example.invalid/api/v1/media/m1", name: "小满", imageData: nil)
        XCTAssertEqual(tracker.uploadedAvatarUrl, "https://example.invalid/api/v1/media/m1")

        // Changing name resets key and cached upload/character
        let renamed = tracker.keyForAttempt(name: "小禾", imageData: nil)
        XCTAssertEqual(renamed, "uuid-2")
        XCTAssertNil(tracker.uploadedAvatarUrl)

        // Changing image resets key
        let withImage = tracker.keyForAttempt(name: "小禾", imageData: Data([1, 2, 3]))
        XCTAssertEqual(withImage, "uuid-3")
        let sameImageRetry = tracker.keyForAttempt(name: "小禾", imageData: Data([1, 2, 3]))
        XCTAssertEqual(sameImageRetry, "uuid-3")

        // Reset after successful creation forces new key next time
        tracker.reset()
        XCTAssertNil(tracker.currentKey)
        let nextCreate = tracker.keyForAttempt(name: "小禾", imageData: Data([1, 2, 3]))
        XCTAssertEqual(nextCreate, "uuid-4")
    }

    // MARK: - UsageStore Daily Trend, Non-Flashing Switch & Breakdown Filters

    func testUsageStoreDailyTrendFillsMissingDaysAndAggregatesModels() throws {
        var utc = Calendar(identifier: .gregorian)
        utc.timeZone = try XCTUnwrap(TimeZone(secondsFromGMT: 0))
        let rows: [Components.Schemas.TokenUsageSummary] = [
            .init(cacheReadPromptTokens: 0, cacheWritePromptTokens: 0, completionTokens: 20, date: "2026-03-01", estimatedCost: 0.01, promptTokens: 80, taskType: "main_chat", totalTokens: 100),
            .init(cacheReadPromptTokens: 0, cacheWritePromptTokens: 0, completionTokens: 10, date: "2026-03-01", estimatedCost: 0.02, promptTokens: 40, taskType: "vision", totalTokens: 50),
            .init(cacheReadPromptTokens: 0, cacheWritePromptTokens: 0, completionTokens: 50, date: "2026-03-03", estimatedCost: 0.05, promptTokens: 150, taskType: "diary", totalTokens: 200),
        ]

        let points = UsageStore.aggregateByDay(rows, from: "2026-03-01", to: "2026-03-04", timeZone: utc.timeZone)
        XCTAssertEqual(points.map(\.dateKey), ["2026-03-01", "2026-03-02", "2026-03-03", "2026-03-04"])
        XCTAssertEqual(points.map(\.totalTokens), [150, 0, 200, 0])
        XCTAssertEqual(UsageFormatting.taskTypeLabel("vision"), "识图")
        XCTAssertFalse(UsageFormatting.compactAxisTokenCount(12_500).contains("~"))
        XCTAssertFalse(UsageFormatting.tokenCount(12_500).contains("~"))

        let entries: [Components.Schemas.TokenUsageEntry] = [
            .init(cacheReadPromptTokens: 0, cacheWritePromptTokens: 0, completionTokens: 40, createdAt: .now, effectiveConfig: nil, estimatedCost: 0.01, id: "1", model: "gpt-5.6-terra", promptTokens: 60, provider: "openai", taskType: "main_chat", totalTokens: 100),
            .init(cacheReadPromptTokens: 0, cacheWritePromptTokens: 0, completionTokens: 20, createdAt: .now, effectiveConfig: nil, estimatedCost: 0.02, id: "2", model: "claude-sonnet-4", promptTokens: 80, provider: "anthropic", taskType: "diary", totalTokens: 100),
            .init(cacheReadPromptTokens: 0, cacheWritePromptTokens: 0, completionTokens: 100, createdAt: .now, effectiveConfig: nil, estimatedCost: 0.04, id: "3", model: "gpt-5.6-terra", promptTokens: 100, provider: "openai", taskType: "main_chat", totalTokens: 200),
        ]
        let models = UsageStore.aggregateByModel(entries)
        XCTAssertEqual(models.count, 2)
        XCTAssertEqual(models[0].model, "gpt-5.6-terra")
        XCTAssertEqual(models[0].totalTokens, 300)
        XCTAssertEqual(models[0].requestCount, 2)
        XCTAssertEqual(models[1].model, "claude-sonnet-4")
    }

    func testUsageStoreMonthSwitchKeepsLoadedPhaseWithoutSkeletonFlash() async throws {
        let scenario = UsageSwitchScenario()
        UsageSwitchURLProtocol.scenario = scenario
        defer { UsageSwitchURLProtocol.scenario = nil }

        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [UsageSwitchURLProtocol.self]
        let client = BlackBoxClient(
            baseURL: URL(string: "https://example.invalid")!,
            refreshTokenStorage: InMemoryRefreshTokenStorage(),
            urlSession: URLSession(configuration: config)
        )
        let store = UsageStore(client: client, onSessionExpired: {})
        await store.load()
        XCTAssertEqual(store.phase, .loaded)
        XCTAssertEqual(store.monthTokens, 1_500)
        XCTAssertEqual(store.displayedMonthOffset, 0)

        let initialTitle = store.monthTitle
        scenario.holdNextMonth = true
        let switchTask = Task { await store.selectPreviousMonth() }
        let deadline = Date().addingTimeInterval(2)
        while !scenario.hasHeldRequest && Date() < deadline {
            try await Task.sleep(for: .milliseconds(10))
        }
        XCTAssertTrue(scenario.hasHeldRequest)
        XCTAssertEqual(store.phase, .loaded, "Switching months must keep existing data rendered instead of flashing full-screen skeleton")
        XCTAssertTrue(store.isRefreshing)
        XCTAssertEqual(store.monthTitle, initialTitle, "Displayed title must match visible data until new month commits")
        XCTAssertEqual(store.monthTokens, 1_500)

        scenario.releaseHeldRequest()
        await switchTask.value
        XCTAssertEqual(store.phase, .loaded)
        XCTAssertFalse(store.isRefreshing)
        XCTAssertEqual(store.displayedMonthOffset, -1)
        XCTAssertEqual(store.monthTokens, 600)

        // Toggle model filter and task filter cleanly
        store.toggleModelFilter("gpt-5.6-terra")
        XCTAssertEqual(store.selectedModelFilter, "gpt-5.6-terra")
        XCTAssertTrue(store.hasActiveFilter)
        XCTAssertEqual(store.displayedHistory.count, 1)
        store.toggleModelFilter("gpt-5.6-terra")
        XCTAssertNil(store.selectedModelFilter)
        XCTAssertFalse(store.hasActiveFilter)

        await store.toggleTaskFilter(.mainChat)
        XCTAssertEqual(store.selectedTaskFilter, .mainChat)
        await store.clearAllFilters()
        XCTAssertEqual(store.selectedTaskFilter, .all)
    }

    func testUsageDailyTrendChartDayLabelAndSummaryRespectTimeZoneAndMonth() throws {
        var utc = Calendar(identifier: .gregorian)
        utc.timeZone = try XCTUnwrap(TimeZone(secondsFromGMT: 0))
        let tokyo = try XCTUnwrap(TimeZone(identifier: "Asia/Tokyo"))

        let boundaryInstant = try XCTUnwrap(
            utc.date(from: DateComponents(year: 2026, month: 3, day: 15, hour: 16, minute: 0))
        )
        XCTAssertEqual(UsageDailyTrendChart.dayLabel(for: boundaryInstant, timeZone: utc.timeZone), "15日")
        XCTAssertEqual(UsageDailyTrendChart.dayLabel(for: boundaryInstant, timeZone: tokyo), "16日")

        let points = [
            UsageStore.DailyUsagePoint(dateKey: "2026-02-01", date: boundaryInstant, label: "2/1", totalTokens: 500, estimatedCost: 0.01)
        ]
        XCTAssertTrue(UsageDailyTrendChart.summaryText(points: points, isCurrentMonth: true).hasPrefix("本月"))
        XCTAssertTrue(UsageDailyTrendChart.summaryText(points: points, isCurrentMonth: false).hasPrefix("该月"))
    }

    func testUsageStoreLoadMoreHistoryIsNoOpWhileRefreshingAndMonthSwitchFailureKeepsLoadedData() async throws {
        let scenario = UsageSwitchScenario()
        scenario.historyPageCount = 20
        UsageSwitchURLProtocol.scenario = scenario
        defer { UsageSwitchURLProtocol.scenario = nil }

        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [UsageSwitchURLProtocol.self]
        let client = BlackBoxClient(
            baseURL: URL(string: "https://example.invalid")!,
            refreshTokenStorage: InMemoryRefreshTokenStorage(),
            urlSession: URLSession(configuration: config)
        )
        let store = UsageStore(client: client, onSessionExpired: {})
        await store.load()
        XCTAssertEqual(store.phase, .loaded)
        XCTAssertFalse(store.historyExhausted)
        let historyCallsBeforeRefresh = scenario.historyCallCount

        scenario.holdNextMonth = true
        let refreshTask = Task { await store.selectPreviousMonth() }
        let deadline = Date().addingTimeInterval(2)
        while !scenario.hasHeldRequest && Date() < deadline {
            try await Task.sleep(for: .milliseconds(10))
        }
        XCTAssertTrue(store.isRefreshing)

        // Calling loadMoreHistory while isRefreshing must be a strict no-op (no extra history call).
        let callsDuringRefreshStart = scenario.historyCallCount
        await store.loadMoreHistory()
        XCTAssertEqual(scenario.historyCallCount, callsDuringRefreshStart)
        XCTAssertFalse(store.isLoadingMore)

        // Calling selectTaskFilter while isRefreshing must be a no-op and never strand isRefreshing at true.
        await store.selectTaskFilter(.diary)
        XCTAssertEqual(store.selectedTaskFilter, .all)
        XCTAssertEqual(scenario.historyCallCount, callsDuringRefreshStart)
        XCTAssertTrue(store.isRefreshing)

        // Transient month-switch failure preserves .loaded UI, reverts selectedMonthOffset, and sets toast.
        scenario.failNextSummary = true
        scenario.releaseHeldRequest()
        await refreshTask.value
        XCTAssertEqual(store.phase, .loaded)
        XCTAssertFalse(store.isRefreshing)
        XCTAssertEqual(store.selectedMonthOffset, 0)
        XCTAssertEqual(store.displayedMonthOffset, 0)
        XCTAssertEqual(store.toast?.isError, true)
        XCTAssertGreaterThanOrEqual(scenario.historyCallCount, historyCallsBeforeRefresh)
    }

    // MARK: - MediaGalleryStore

    func testMediaGalleryStoreGuardsLoadMoreWhileRefreshingAndDeletePreventsStaleResurrection() async throws {
        let asset1 = makeMediaAsset(id: "m1", filename: "a.png", fileSize: 1024)
        let asset2 = makeMediaAsset(id: "m2", filename: "b.png", fileSize: 2048)
        let asset3 = makeMediaAsset(id: "m3", filename: "c.png", fileSize: 4096)

        let transport = FakeMediaGalleryTransport(pages: [
            .init(hasMore: true, items: [asset1, asset2], nextCursor: "c1", totalBytes: 7168, totalCount: 3),
            .init(hasMore: false, items: [asset2, asset3], totalBytes: 7168, totalCount: 3),
        ])
        let store = MediaGalleryStore(client: transport, onSessionExpired: {})
        await store.load()
        XCTAssertEqual(store.phase, .loaded)
        XCTAssertEqual(store.totalCount, 3)
        XCTAssertEqual(store.totalBytes, 7168)

        // 1. loadMore is guarded while refresh is in flight
        await transport.setHoldFirstPage(true)
        let refreshTask = Task { await store.refresh() }
        let refreshDeadline = Date().addingTimeInterval(2)
        while await !transport.hasHeldFirstPage() && Date() < refreshDeadline {
            try await Task.sleep(for: .milliseconds(10))
        }
        XCTAssertTrue(store.isRefreshing)
        let callsBeforeBlockedLoadMore = await transport.loadMoreCalls()
        await store.loadMore()
        let callsAfterBlockedLoadMore = await transport.loadMoreCalls()
        XCTAssertEqual(callsAfterBlockedLoadMore, callsBeforeBlockedLoadMore)

        // Transient refresh failure preserves loaded items and shows toast
        await transport.setFailList(true)
        await transport.releaseFirstPage()
        await refreshTask.value
        XCTAssertEqual(store.phase, .loaded)
        XCTAssertEqual(store.items.map(\.id), ["m1", "m2"])
        XCTAssertEqual(store.toast?.isError, true)

        // 2. Stale loadMore resolving after delete cannot resurrect deleted asset or revert totals
        await transport.setFailList(false)
        await transport.setHoldNextPage(true)
        let loadMoreTask = Task { await store.loadMore() }
        let pageDeadline = Date().addingTimeInterval(2)
        while await !transport.hasHeldNextPage() && Date() < pageDeadline {
            try await Task.sleep(for: .milliseconds(10))
        }
        let deleted = await store.delete(asset2)
        XCTAssertTrue(deleted)
        XCTAssertEqual(store.items.map(\.id), ["m1"])
        XCTAssertEqual(store.totalCount, 2)
        XCTAssertEqual(store.totalBytes, 5120)

        await transport.releaseNextPage()
        await loadMoreTask.value
        XCTAssertEqual(store.items.map(\.id), ["m1", "m3"], "Stale loadMore must not resurrect deleted asset m2")
        XCTAssertEqual(store.totalCount, 2, "Stale loadMore must not revert totalCount")
        XCTAssertEqual(store.totalBytes, 5120, "Stale loadMore must not revert totalBytes")
    }

    func testMediaGalleryStoreLoadPaginateDeleteAndErrorTransitions() async {
        let asset1 = makeMediaAsset(id: "m1", filename: "a.png", fileSize: 1024)
        let asset2 = makeMediaAsset(id: "m2", filename: "b.png", fileSize: 2048)
        let asset3 = makeMediaAsset(id: "m3", filename: "doc.pdf", mimeType: "application/pdf", fileSize: 4096)

        let transport = FakeMediaGalleryTransport(pages: [
            .init(hasMore: true, items: [asset1, asset2], nextCursor: "c1", totalBytes: 7168, totalCount: 3),
            .init(hasMore: false, items: [asset3], totalBytes: 7168, totalCount: 3),
        ])
        var invalidated: [String] = []
        let store = MediaGalleryStore(
            client: transport,
            onInvalidateImage: { invalidated.append($0) },
            onSessionExpired: {}
        )

        XCTAssertEqual(store.phase, .loading)
        await store.load()
        XCTAssertEqual(store.phase, .loaded)
        XCTAssertEqual(store.items.count, 2)
        XCTAssertEqual(store.totalCount, 3)
        XCTAssertEqual(store.totalBytes, 7168)
        XCTAssertTrue(store.hasMore)

        await store.loadMore()
        XCTAssertEqual(store.items.count, 3)
        XCTAssertFalse(store.hasMore)
        XCTAssertTrue(MediaGalleryStore.isImageMimeType(asset1.mimeType))
        XCTAssertFalse(MediaGalleryStore.isImageMimeType(asset3.mimeType))

        let deleted = await store.delete(asset2)
        XCTAssertTrue(deleted)
        XCTAssertEqual(store.items.map(\.id), ["m1", "m3"])
        XCTAssertEqual(store.totalCount, 2)
        XCTAssertEqual(store.totalBytes, 5120)
        XCTAssertEqual(invalidated, ["m2"])

        // Delete error keeps item and surfaces error toast
        await transport.setFailDelete(true)
        let failedDelete = await store.delete(asset1)
        XCTAssertFalse(failedDelete)
        XCTAssertEqual(store.items.map(\.id), ["m1", "m3"])
        XCTAssertEqual(store.toast?.isError, true)

        // Load error transitions to failed state
        await transport.setFailList(true)
        await store.load()
        XCTAssertEqual(store.phase, .failed)
        XCTAssertNotNil(store.errorMessage)
    }

    private func makeMediaAsset(
        id: String,
        filename: String,
        mimeType: String = "image/png",
        fileSize: Int64
    ) -> Components.Schemas.MediaAssetResponse {
        .init(
            checksum: "abc",
            createdAt: Date(timeIntervalSince1970: 1_773_592_200),
            fileSize: fileSize,
            filename: filename,
            height: 100,
            id: id,
            mimeType: mimeType,
            width: 100
        )
    }
}

private actor FakeMediaGalleryTransport: MediaGalleryTransporting {
    private let pages: [Components.Schemas.MediaPageResponse]
    private var failList = false
    private var failDelete = false
    private var holdFirstPage = false
    private var holdNextPage = false
    private var heldFirstPage: [CheckedContinuation<Void, Never>] = []
    private var heldNextPage: [CheckedContinuation<Void, Never>] = []
    private var nextPageCallCount = 0

    init(pages: [Components.Schemas.MediaPageResponse]) {
        self.pages = pages
    }

    func setFailList(_ value: Bool) { failList = value }
    func setFailDelete(_ value: Bool) { failDelete = value }
    func setHoldFirstPage(_ value: Bool) { holdFirstPage = value }
    func setHoldNextPage(_ value: Bool) { holdNextPage = value }
    func hasHeldFirstPage() -> Bool { !heldFirstPage.isEmpty }
    func hasHeldNextPage() -> Bool { !heldNextPage.isEmpty }
    func loadMoreCalls() -> Int { nextPageCallCount }

    func releaseFirstPage() {
        holdFirstPage = false
        let copy = heldFirstPage
        heldFirstPage.removeAll()
        copy.forEach { $0.resume() }
    }

    func releaseNextPage() {
        holdNextPage = false
        let copy = heldNextPage
        heldNextPage.removeAll()
        copy.forEach { $0.resume() }
    }

    func listMedia(cursor: String?, limit: Int32?) async throws -> Components.Schemas.MediaPageResponse {
        if cursor == nil {
            if holdFirstPage {
                await withCheckedContinuation { heldFirstPage.append($0) }
            }
            if failList { throw URLError(.notConnectedToInternet) }
            return pages[0]
        }
        nextPageCallCount += 1
        if holdNextPage {
            await withCheckedContinuation { heldNextPage.append($0) }
        }
        if failList { throw URLError(.notConnectedToInternet) }
        return pages[1]
    }

    func deleteMedia(id: String) async throws {
        if failDelete { throw URLError(.cannotConnectToHost) }
    }
}

private final class UsageSwitchScenario: @unchecked Sendable {
    private let lock = NSLock()
    var holdNextMonth = false
    var failNextSummary = false
    var historyPageCount = 1
    private var heldContinuations: [CheckedContinuation<Void, Never>] = []
    private var summaryCallCount = 0
    private var _historyCallCount = 0

    var hasHeldRequest: Bool {
        lock.withLock { !heldContinuations.isEmpty }
    }

    var historyCallCount: Int {
        lock.withLock { _historyCallCount }
    }

    func consumeShouldFailSummary() -> Bool {
        lock.withLock {
            let value = failNextSummary
            failNextSummary = false
            return value
        }
    }

    func recordHistoryCall() -> Data {
        let count = lock.withLock {
            _historyCallCount += 1
            return historyPageCount
        }
        let entries = (0 ..< count).map { idx in
            """
            {"id":"e-\(idx)","conversation_id":null,"provider":"openai","model":"gpt-5.6-terra","task_type":"main_chat","prompt_tokens":400,"cache_write_prompt_tokens":0,"cache_read_prompt_tokens":0,"completion_tokens":200,"total_tokens":600,"estimated_cost":0.01,"effective_config":{},"created_at":"2026-03-01T10:00:00Z"}
            """
        }.joined(separator: ",")
        return Data("[\(entries)]".utf8)
    }

    func nextSummaryPayload() -> Data {
        let count = lock.withLock {
            summaryCallCount += 1
            return summaryCallCount
        }
        let tokens = count == 1 ? 1500 : 600
        return Data("""
        [{"date":"2026-03-01","task_type":"main_chat","prompt_tokens":\(tokens - 200),"cache_write_prompt_tokens":0,"cache_read_prompt_tokens":0,"completion_tokens":200,"total_tokens":\(tokens),"estimated_cost":0.02}]
        """.utf8)
    }

    func waitIfHeld() async {
        let shouldHold = lock.withLock { holdNextMonth }
        guard shouldHold else { return }
        await withCheckedContinuation { continuation in
            lock.withLock {
                heldContinuations.append(continuation)
            }
        }
    }

    func releaseHeldRequest() {
        let pending = lock.withLock {
            holdNextMonth = false
            let copy = heldContinuations
            heldContinuations.removeAll()
            return copy
        }
        pending.forEach { $0.resume() }
    }
}

private final class UsageSwitchURLProtocol: URLProtocol {
    nonisolated(unsafe) static var scenario: UsageSwitchScenario?

    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        let url = request.url!
        let scenario = Self.scenario
        struct ProtocolBox: @unchecked Sendable {
            let instance: UsageSwitchURLProtocol
        }
        let box = ProtocolBox(instance: self)
        Task {
            let status: Int
            let body: Data
            if url.path.contains("/usage/tokens/summary") {
                await scenario?.waitIfHeld()
                if scenario?.consumeShouldFailSummary() == true {
                    status = 500
                    body = Data(#"{"code":"internal","message":"boom","request_id":"r1","retryable":true}"#.utf8)
                } else {
                    status = 200
                    body = scenario?.nextSummaryPayload() ?? Data("[]".utf8)
                }
            } else {
                status = 200
                body = scenario?.recordHistoryCall() ?? Data("[]".utf8)
            }
            let response = HTTPURLResponse(
                url: url,
                statusCode: status,
                httpVersion: nil,
                headerFields: ["Content-Type": "application/json"]
            )!
            box.instance.client?.urlProtocol(box.instance, didReceive: response, cacheStoragePolicy: .notAllowed)
            box.instance.client?.urlProtocol(box.instance, didLoad: body)
            box.instance.client?.urlProtocolDidFinishLoading(box.instance)
        }
    }

    override func stopLoading() {}
}
