import Foundation
import XCTest
@testable import Networking

final class MediaDataTests: XCTestCase {
    private final class MediaProtocol: URLProtocol {
        nonisolated(unsafe) static var response: (Int, Data, [String: String]) = (200, Data(), [:])

        override class func canInit(with request: URLRequest) -> Bool { true }
        override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

        override func startLoading() {
            let (status, data, headers) = Self.response
            let response = HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: nil, headerFields: headers)!
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: data)
            client?.urlProtocolDidFinishLoading(self)
        }

        override func stopLoading() {}
    }

    private func makeClient() -> BlackBoxClient {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [MediaProtocol.self]
        return BlackBoxClient(
            baseURL: URL(string: "https://example.invalid")!,
            refreshTokenStorage: InMemoryRefreshTokenStorage(),
            urlSession: URLSession(configuration: configuration)
        )
    }

    func testLargeMediaIsReturnedWithoutTruncation() async throws {
        let expected = Data(repeating: 0x5A, count: (20 << 20) + 1024)
        MediaProtocol.response = (200, expected, ["Content-Type": "application/octet-stream"])

        let received = try await makeClient().mediaData(id: "large-asset")

        XCTAssertEqual(received.count, expected.count)
        XCTAssertEqual(received.last, 0x5A)
    }

    func testMediaKeepsServerErrorCodeAndRetrySemantics() async throws {
        MediaProtocol.response = (
            403,
            Data(#"{"code":"media_forbidden","message":"无权读取媒体","request_id":"test","retryable":false}"#.utf8),
            ["Content-Type": "application/json"]
        )
        do {
            _ = try await makeClient().mediaData(id: "forbidden")
            XCTFail("应返回真实服务端错误")
        } catch let error as APIError {
            XCTAssertEqual(error, .http(statusCode: 403, code: "media_forbidden", message: "无权读取媒体", retryable: false))
        }
    }

    func testMediaAllowsActualAssetMIME() async throws {
        for contentType in ["image/jpeg", "image/png", "application/pdf", "application/octet-stream"] {
            MediaProtocol.response = (200, Data([1, 2, 3]), ["Content-Type": contentType])
            let received = try await makeClient().mediaData(id: "asset")
            XCTAssertEqual(received, Data([1, 2, 3]))
        }
    }
}
