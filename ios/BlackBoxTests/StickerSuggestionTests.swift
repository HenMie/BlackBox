import Foundation
import Networking
import XCTest
@testable import BlackBox

/// 智能贴纸推荐(草稿关键词 → match 端点单张推荐)的 App 层测试:
/// 命中映射、204 置空、长度门槛、代际丢弃、dismiss 黑名单。
@MainActor
final class StickerSuggestionTests: XCTestCase {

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

    private func respond(_ request: URLRequest, status: Int, json: String = "") -> (HTTPURLResponse, Data) {
        let response = HTTPURLResponse(
            url: request.url!,
            statusCode: status,
            httpVersion: nil,
            headerFields: ["Content-Type": "application/json"]
        )!
        return (response, Data(json.utf8))
    }

    /// 请求计数(stub handler 逃逸闭包安全共享)。
    private final class Counter {
        var value = 0
    }

    /// match 按 status/body 响应;requestCount 记录 match 端点被调次数。
    private func stubMatch(status: Int, body: String = "", requestCount: Counter? = nil) {
        StubURLProtocol.handler = { request in
            let url = try XCTUnwrap(request.url)
            if url.path.hasSuffix("/stickers/match") {
                requestCount?.value += 1
                return self.respond(request, status: status, json: body)
            }
            return self.respond(request, status: 404, json: #"{"code":"not_found","message":"x","request_id":"r","retryable":false,"detail":"x"}"#)
        }
    }

    private func makeStore(
        client: BlackBoxClient,
        onSessionExpired: @escaping () -> Void = {}
    ) -> StickerSuggestionStore {
        StickerSuggestionStore(client: client, debounce: .zero, onSessionExpired: onSessionExpired)
    }

    /// update 走非结构化 Task:轮询直到满足条件或超时。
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

    private let matchBody = #"{"sticker_id":"s9","media_asset_id":"m9","tags":"捂脸","score":0.8}"#

    func testKeywordHitMapsSuggestion() async throws {
        stubMatch(status: 200, body: matchBody)
        let store = makeStore(client: makeClient())

        store.update(draft: "哭笑不得")
        await waitFor { store.suggestion != nil }

        XCTAssertEqual(store.suggestion?.id, "s9")
        XCTAssertEqual(store.suggestion?.mediaId, "m9")
    }

    func testNoContentClearsSuggestion() async throws {
        stubMatch(status: 204)
        let store = makeStore(client: makeClient())

        store.update(draft: "不存在的词")
        // 等匹配任务跑完(suggestion 保持 nil 且 match 已被调用)。
        try await Task.sleep(for: .milliseconds(100))

        XCTAssertNil(store.suggestion)
    }

    func testLengthGateSkipsRequest() async throws {
        let count = Counter()
        stubMatch(status: 200, body: matchBody, requestCount: count)
        let store = makeStore(client: makeClient())

        store.update(draft: "  ")                 // 空
        store.update(draft: "哈")                 // 1 字
        store.update(draft: String(repeating: "哈", count: 21)) // 超 20 字
        try await Task.sleep(for: .milliseconds(100))

        XCTAssertEqual(count.value, 0)
        XCTAssertNil(store.suggestion)
    }

    func testGenerationDiscardsLateResponse() async throws {
        // 第一词慢 80ms(同步阻塞 stub),第二词立即响应;慢响应后到不得覆盖。
        StubURLProtocol.handler = { request in
            let url = try XCTUnwrap(request.url)
            if url.path.hasSuffix("/stickers/match") {
                let keyword = url.queryValue(for: "keyword") ?? ""
                if keyword == "旧词" {
                    Thread.sleep(forTimeInterval: 0.08)
                    return self.respond(request, status: 200, json: #"{"sticker_id":"old","media_asset_id":"mold","tags":"旧","score":0.9}"#)
                }
                return self.respond(request, status: 200, json: self.matchBody)
            }
            return self.respond(request, status: 404, json: "")
        }
        let store = makeStore(client: makeClient())

        store.update(draft: "旧词")
        try await Task.sleep(for: .milliseconds(20))
        store.update(draft: "哭笑不得")
        await waitFor { store.suggestion?.id == "s9" }
        try await Task.sleep(for: .milliseconds(150))

        XCTAssertEqual(store.suggestion?.id, "s9")
    }

    func testDismissBlocksSameKeywordUntilItChanges() async throws {
        let count = Counter()
        stubMatch(status: 200, body: matchBody, requestCount: count)
        let store = makeStore(client: makeClient())

        store.update(draft: "哭笑不得")
        await waitFor { store.suggestion != nil }
        store.dismiss()
        store.update(draft: "哭笑不得")
        try await Task.sleep(for: .milliseconds(100))

        XCTAssertNil(store.suggestion)
        XCTAssertEqual(count.value, 1) // dismiss 后同关键词不再发请求

        store.update(draft: "哭笑不得呀") // 换词重置
        await waitFor { store.suggestion != nil }
        XCTAssertEqual(store.suggestion?.id, "s9")
    }

    func testNotePickedClearsWithoutBlacklisting() async throws {
        stubMatch(status: 200, body: matchBody)
        let store = makeStore(client: makeClient())

        store.update(draft: "哭笑不得")
        await waitFor { store.suggestion != nil }
        store.notePicked()
        XCTAssertNil(store.suggestion)

        store.update(draft: "哭笑不得") // 采纳后同关键词仍可再次推荐
        await waitFor { store.suggestion != nil }
        XCTAssertEqual(store.suggestion?.id, "s9")
    }
}

private extension URL {
    func queryValue(for key: String) -> String? {
        URLComponents(url: self, resolvingAgainstBaseURL: false)?
            .queryItems?.first { $0.name == key }?.value
    }
}
