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
        XCTAssertEqual(capture.end, "1970-01-01")
        await store.load(timeZone: TimeZone(identifier: "America/Los_Angeles")!)
        XCTAssertEqual(capture.end, "1969-12-31")
    }

    func testEntrySummaryMapsMemorySyncStatus() async throws {
        stubListFailed(retryStatus: 409, retryBody: #"{"code":"conflict","message":"x","retryable":false}"#)
        let store = makeStore(client: makeClient())

        await store.load()

        let entry = try XCTUnwrap(store.entries.first)
        XCTAssertEqual(entry.memorySyncStatus, "failed")
    }

    func testRetrySuccessUpdatesEntryStatus() async throws {
        stubListFailed(retryStatus: 200, retryBody: entryJSON(status: "processing"))
        let store = makeStore(client: makeClient())
        await store.load()

        let updated = await store.retryMemorySync(entryId: entryId)

        XCTAssertEqual(updated?.memorySyncStatus, "processing")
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

        let updated = await store.retryMemorySync(entryId: entryId)

        XCTAssertNil(updated)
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

        let updated = await store.retryMemorySync(entryId: entryId)

        XCTAssertNil(updated)
        XCTAssertEqual(store.entries.first?.memorySyncStatus, "failed")
    }
}

nonisolated private final class DiaryRequestCapture: @unchecked Sendable {
    private let lock = NSLock()
    private var value: String?
    func record(_ request: URLRequest) {
        lock.lock()
        defer { lock.unlock() }
        value = URLComponents(url: request.url!, resolvingAgainstBaseURL: false)?.queryItems?.first { $0.name == "to" }?.value
    }
    var end: String? {
        lock.lock()
        defer { lock.unlock() }
        return value
    }
}
