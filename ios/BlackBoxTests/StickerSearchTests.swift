import Foundation
import Networking
import XCTest
@testable import BlackBox

/// 贴纸面板搜索(三期 search/match 端点接入)的 App 层测试:
/// 搜索结果映射、search 空结果走 match 推荐、双空、401 退登。
@MainActor
final class StickerSearchTests: XCTestCase {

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

    private func makeClient() -> BlackBoxClient {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [StubURLProtocol.self]
        return BlackBoxClient(
            baseURL: baseURL,
            refreshTokenStorage: InMemoryRefreshTokenStorage(),
            urlSession: URLSession(configuration: configuration)
        )
    }

    private func stickerJSON(id: String, mediaId: String, tags: String) -> String {
        """
        {"id":"\(id)","created_at":"2026-08-01T08:00:00Z","pack_id":"p1",\
        "media_asset_id":"\(mediaId)","tags":"\(tags)"}
        """
    }

    private func respond(_ request: URLRequest, status: Int, json: String = "") -> (HTTPURLResponse, Data) {
        let response = HTTPURLResponse(
            url: request.url!,
            statusCode: status,
            httpVersion: nil,
            headerFields: ["Content-Type": "application/json"]
        )!
        return (response, Data(json.utf8))
    }

    /// search 返回 searchBody;match 按 matchStatus/matchBody 响应。
    private func stubSearch(
        searchBody: String,
        matchStatus: Int,
        matchBody: String = ""
    ) {
        StubURLProtocol.handler = { request in
            let url = try XCTUnwrap(request.url)
            if url.path.hasSuffix("/stickers/search") {
                return self.respond(request, status: 200, json: searchBody)
            }
            if url.path.hasSuffix("/stickers/match") {
                return self.respond(request, status: matchStatus, json: matchBody)
            }
            return self.respond(request, status: 404, json: #"{"code":"not_found","message":"x","request_id":"r","retryable":false,"detail":"x"}"#)
        }
    }

    private func makeStore(
        client: BlackBoxClient,
        onSessionExpired: @escaping () -> Void = {}
    ) -> StickerPickerStore {
        StickerPickerStore(
            client: client,
            searchDebounce: .zero,
            onSessionExpired: onSessionExpired
        )
    }

    /// updateSearch 走非结构化 Task:轮询直到满足条件或超时。
    private func waitFor(
        _ condition: @MainActor @escaping () -> Bool,
        file: StaticString = #filePath,
        line: UInt = #line
    ) async {
        for _ in 0 ..< 200 {
            if condition() { return }
            try? await Task.sleep(for: .milliseconds(10))
        }
        XCTFail("等待条件超时", file: file, line: line)
    }

    func testSearchFailureIsNotPresentedAsAnEmptySearch() async {
        StubURLProtocol.handler = { @Sendable request in
            (HTTPURLResponse(url: request.url!, statusCode: 503, httpVersion: nil,
                headerFields: ["Content-Type":"application/json"])!,
             Data(#"{"code":"unavailable","message":"search failed","retryable":true}"#.utf8))
        }
        let store = makeStore(client: makeClient())
        store.updateSearch("开心")
        await waitFor { store.errorMessage != nil }
        XCTAssertNil(store.searchResults)
        XCTAssertNil(store.matchResult)
    }

    func testSearchReturnsMappedResults() async throws {
        stubSearch(
            searchBody: "[\(stickerJSON(id: "s1", mediaId: "m1", tags: "开心 笑脸"))]",
            matchStatus: 204
        )
        let store = makeStore(client: makeClient())

        store.updateSearch("开心")
        await waitFor { store.searchResults != nil }

        let results = try XCTUnwrap(store.searchResults)
        XCTAssertEqual(results.count, 1)
        XCTAssertEqual(results.first?.id, "s1")
        XCTAssertEqual(results.first?.mediaId, "m1")
        XCTAssertNil(store.matchResult)
    }

    func testEmptySearchFallsBackToMatchRecommendation() async throws {
        stubSearch(
            searchBody: "[]",
            matchStatus: 200,
            matchBody: #"{"sticker_id":"s9","media_asset_id":"m9","tags":"捂脸","score":0.8}"#
        )
        let store = makeStore(client: makeClient())

        store.updateSearch("哭笑")
        await waitFor { store.searchResults != nil }

        XCTAssertEqual(store.searchResults, [])
        XCTAssertEqual(store.matchResult?.id, "s9")
        XCTAssertEqual(store.matchResult?.mediaId, "m9")
    }

    func testEmptySearchAndEmptyMatchStaysEmpty() async throws {
        stubSearch(searchBody: "[]", matchStatus: 204)
        let store = makeStore(client: makeClient())

        store.updateSearch("不存在")
        await waitFor { store.searchResults != nil }

        XCTAssertEqual(store.searchResults, [])
        XCTAssertNil(store.matchResult)
    }

    func testSearchUnauthorizedReportsSessionExpired() async throws {
        StubURLProtocol.handler = { request in
            self.respond(
                request,
                status: 401,
                json: #"{"code":"auth_session_expired","message":"x","request_id":"r","retryable":false,"detail":"x"}"#
            )
        }
        var sessionExpiredCount = 0
        let store = makeStore(client: makeClient()) { sessionExpiredCount += 1 }

        store.updateSearch("开心")
        await waitFor { sessionExpiredCount == 1 }

        XCTAssertNil(store.searchResults)
    }

    func testClearingSearchExitsSearchStateWithoutRequest() async throws {
        stubSearch(
            searchBody: "[\(stickerJSON(id: "s1", mediaId: "m1", tags: "开心"))]",
            matchStatus: 204
        )
        let store = makeStore(client: makeClient())

        store.updateSearch("开心")
        await waitFor { store.searchResults != nil }
        store.updateSearch("   ")

        XCTAssertNil(store.searchResults)
        XCTAssertNil(store.matchResult)
    }
}
