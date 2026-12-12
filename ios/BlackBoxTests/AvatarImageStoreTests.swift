import Foundation
import Networking
import UIKit
import XCTest
@testable import BlackBox

/// AvatarImageStore 加载韧性(贴纸卡住问题的回归测试):
/// 失败自动重试一次、仍失败记冷却、冷却期内不重复发请求。
@MainActor
final class AvatarImageStoreTests: XCTestCase {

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

    /// 请求计数(stub handler 逃逸闭包安全共享)。
    private final class Counter {
        var value = 0
    }

    private let baseURL = URL(string: "http://127.0.0.1:8080")!

    /// 1×1 红点 PNG(最小合法图,UIImage(data:) 可解码)。
    private let pngData = Data(base64Encoded: "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")!

    private func makeClient() -> BlackBoxClient {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [StubURLProtocol.self]
        return BlackBoxClient(
            baseURL: baseURL,
            refreshTokenStorage: InMemoryRefreshTokenStorage(),
            urlSession: URLSession(configuration: configuration)
        )
    }

    /// 媒体端点前 N 次 500,之后 200 给图。
    /// nonisolated:handler 会被 CFNetwork 在后台线程调用,MainActor 闭包会直接崩。
    private nonisolated func stubMedia(failures: Int, count: Counter) {
        StubURLProtocol.handler = { [pngData] request in
            let url = try XCTUnwrap(request.url)
            if url.path.contains("/api/v1/media/") {
                count.value += 1
                let status = count.value <= failures ? 500 : 200
                let body = count.value <= failures
                    ? #"{"code":"internal","message":"x","request_id":"r","retryable":true,"detail":"x"}"#
                    : nil
                let response = HTTPURLResponse(
                    url: url, statusCode: status, httpVersion: nil,
                    headerFields: ["Content-Type": status == 200 ? "application/octet-stream" : "application/json"]
                )!
                return (response, body.map { Data($0.utf8) } ?? pngData)
            }
            let response = HTTPURLResponse(url: url, statusCode: 404, httpVersion: nil, headerFields: nil)!
            return (response, Data())
        }
    }

    /// update 走非结构化 Task:轮询直到满足条件或超时(宽限 10s,全量并发跑时机器很慢)。
    private func waitFor(
        _ condition: @MainActor @escaping () -> Bool,
        file: StaticString = #filePath,
        line: UInt = #line
    ) async {
        for _ in 0 ..< 1_000 {
            if condition() { return }
            try? await Task.sleep(for: .milliseconds(10))
        }
        XCTFail("等待条件超时", file: file, line: line)
    }

    func testFailedLoadRetriesOnceAndCaches() async throws {
        let count = Counter()
        stubMedia(failures: 1, count: count) // 第一次 500,重试成功
        let store = AvatarImageStore(client: makeClient(), retryDelay: .zero)

        XCTAssertNil(store.image(forMediaId: "m1"))
        await waitFor { store.image(forMediaId: "m1") != nil }

        XCTAssertEqual(count.value, 2) // 首发失败 + 一次重试
    }

    func testPersistentFailureRecordsCooldown() async throws {
        let count = Counter()
        stubMedia(failures: .max, count: count) // 永远 500
        let store = AvatarImageStore(client: makeClient(), failureCooldown: 60, retryDelay: .zero)

        XCTAssertNil(store.image(forMediaId: "m1"))
        await waitFor { count.value >= 2 } // 首发 + 重试都失败

        XCTAssertNotNil(store.failure(forMediaId: "m1"))
        let callsAfterFailure = count.value
        // 冷却期内再次取值:不再发请求,格子保持占位而非打爆网络。
        XCTAssertNil(store.image(forMediaId: "m1"))
        try await Task.sleep(for: .milliseconds(50))
        XCTAssertEqual(count.value, callsAfterFailure)
    }

    func testSuccessfulLoadClearsFailureMark() async throws {
        let count = Counter()
        stubMedia(failures: 2, count: count) // 两轮失败,第三轮(冷却后再试)成功
        let store = AvatarImageStore(client: makeClient(), failureCooldown: 0.05, retryDelay: .zero)

        XCTAssertNil(store.image(forMediaId: "m1"))
        await waitFor { count.value >= 2 }
        try await Task.sleep(for: .milliseconds(100)) // 过冷却期

        await waitFor { store.image(forMediaId: "m1") != nil }
        XCTAssertEqual(count.value, 3)
        XCTAssertNil(store.failure(forMediaId: "m1"))
    }

    func testManualRetryOverridesCooldownAndRecovers() async throws {
        let count = Counter()
        stubMedia(failures: 2, count: count) // 前两次失败进入冷却，手动 retry 第三次成功
        let store = AvatarImageStore(client: makeClient(), failureCooldown: 60, retryDelay: .zero)

        XCTAssertNil(store.image(forMediaId: "m2"))
        await waitFor { !store.isLoading(mediaId: "m2") && store.failure(forMediaId: "m2") != nil }
        XCTAssertEqual(count.value, 2)

        store.retry(mediaId: "m2")
        await waitFor { count.value == 3 && !store.isLoading(mediaId: "m2") }
        XCTAssertNotNil(store.image(forMediaId: "m2"))
        XCTAssertEqual(count.value, 3)
        XCTAssertNil(store.failure(forMediaId: "m2"))
        XCTAssertFalse(store.isLoading(mediaId: "m2"))
    }
}
