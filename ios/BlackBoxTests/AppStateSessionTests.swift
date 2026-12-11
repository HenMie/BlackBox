import Foundation
import Networking
import XCTest
@testable import BlackBox

/// 会话吊销的 App 层测试:冷启动 refresh 失败落到 LoginView(sessionExpired: true)、
/// 稳定错误码驱动登录页文案、瞬时网络错误不退登。
@MainActor
final class AppStateSessionTests: XCTestCase {

    /// 拦截全部 HTTP 请求的 stub;handler 按 URL 返回响应或直接抛传输错误。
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

    private func makeStubbedSession() -> URLSession {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [StubURLProtocol.self]
        return URLSession(configuration: configuration)
    }

    private func stubRefresh401(code: String) {
        StubURLProtocol.handler = { request in
            let url = try XCTUnwrap(request.url)
            let body = Data(
                #"{"code":"\#(code)","message":"revoked","retryable":false}"#.utf8
            )
            let response = HTTPURLResponse(
                url: url, statusCode: 401, httpVersion: nil, headerFields: ["Content-Type": "application/json"]
            )!
            return (response, body)
        }
    }

    private func makeClient(storage: InMemoryRefreshTokenStorage) -> BlackBoxClient {
        BlackBoxClient(
            baseURL: baseURL,
            refreshTokenStorage: storage,
            urlSession: makeStubbedSession()
        )
    }

    private func seed(_ client: BlackBoxClient) async throws {
        try await client.session.tokenStore.setTokens(
            TokenPair(accessToken: "at-old", refreshToken: "rt-old")
        )
    }

    // MARK: - 冷启动 refresh 401 → sessionExpired

    func testColdStartRevokedRefreshLandsOnSessionExpiredLogin() async throws {
        stubRefresh401(code: "auth_session_revoked")
        let storage = InMemoryRefreshTokenStorage()
        let client = makeClient(storage: storage)
        try await seed(client)
        let appState = AppState(client: client)

        await appState.start()

        XCTAssertEqual(appState.authState, .unauthenticated(sessionExpired: true))
        XCTAssertEqual(appState.sessionRevocationCode, "auth_session_revoked")
        let hasTokens = try await client.session.tokenStore.hasTokens
        XCTAssertFalse(hasTokens, "不可恢复的 refresh 401 后本地不得残留 token")
    }

    func testColdStartDisabledAccountMapsToUniformMessage() async throws {
        stubRefresh401(code: "auth_account_disabled")
        let client = makeClient(storage: InMemoryRefreshTokenStorage())
        try await seed(client)
        let appState = AppState(client: client)

        await appState.start()

        XCTAssertEqual(appState.authState, .unauthenticated(sessionExpired: true))
        XCTAssertEqual(appState.sessionRevocationCode, "auth_account_disabled")
        XCTAssertEqual(
            AuthErrorMapper.sessionExpiredMessage(revocationCode: appState.sessionRevocationCode),
            AuthErrorMapper.accountUnavailableMessage
        )
    }

    // MARK: - 边界:无 token / 瞬时网络错误

    func testColdStartWithoutRefreshTokenIsPlainSignedOut() async {
        let client = makeClient(storage: InMemoryRefreshTokenStorage())
        let appState = AppState(client: client)

        await appState.start()

        XCTAssertEqual(appState.authState, .unauthenticated(sessionExpired: false))
        XCTAssertNil(appState.sessionRevocationCode)
    }

    func testColdStartTransportErrorKeepsSession() async throws {
        StubURLProtocol.handler = { _ in throw URLError(.notConnectedToInternet) }
        let client = makeClient(storage: InMemoryRefreshTokenStorage())
        try await seed(client)
        let appState = AppState(client: client)

        await appState.start()

        guard case .failed = appState.authState else {
            return XCTFail("冷启动断网必须显示可重试错误，不能读取身份未确认的缓存")
        }
        XCTAssertNil(appState.modelContainer)
        let refresh = try await client.session.tokenStore.currentRefreshToken()
        XCTAssertEqual(refresh, "rt-old")
    }

    // MARK: - 文案映射(纯逻辑)

    func testSessionExpiredMessageMapping() {
        XCTAssertEqual(
            AuthErrorMapper.sessionExpiredMessage(revocationCode: "auth_account_disabled"),
            AuthErrorMapper.accountUnavailableMessage
        )
        for code in ["auth_refresh_revoked", "auth_refresh_replayed", "auth_session_revoked", nil] {
            let message = AuthErrorMapper.sessionExpiredMessage(revocationCode: code)
            XCTAssertTrue(message.contains("重新登录"), "普通过期文案应引导重新登录: \(message)")
            XCTAssertFalse(message.contains("token"), "文案不得出现 token 细节")
        }
    }

    func testLoginMessageMaps403ToAccountUnavailable() {
        let error = APIError.http(statusCode: 403, code: "auth_account_disabled", message: "disabled", retryable: false)
        XCTAssertEqual(AuthErrorMapper.loginMessage(for: error), AuthErrorMapper.accountUnavailableMessage)
    }

    // MARK: - 本机退出 Keychain 清理失败显式暴露

    private final class FailingClearRefreshTokenStorage: RefreshTokenStorage, @unchecked Sendable {
        struct KeychainDeleteFailure: LocalizedError {
            var errorDescription: String? { "Keychain remove failed (-25308)" }
        }

        private let lock = NSLock()
        private var token: String?
        private var failClear = true

        var shouldFailClear: Bool {
            get { lock.withLock { failClear } }
            set { lock.withLock { failClear = newValue } }
        }

        init(initialToken: String? = "rt-stuck") {
            self.token = initialToken
        }

        func load() throws -> String? {
            lock.withLock { token }
        }

        func save(_ token: String?) throws {
            try lock.withLock {
                if token == nil, failClear {
                    throw KeychainDeleteFailure()
                }
                self.token = token
            }
        }
    }

    func testSignOutLocallySurfacesKeychainClearErrorAndStillClearsSessionState() async throws {
        let storage = FailingClearRefreshTokenStorage(initialToken: "rt-stuck")
        let client = BlackBoxClient(
            baseURL: baseURL,
            refreshTokenStorage: storage,
            urlSession: makeStubbedSession()
        )
        try await client.session.tokenStore.setTokens(
            TokenPair(accessToken: "at-active", refreshToken: "rt-stuck")
        )
        let appState = AppState(client: client)

        await appState.signOutLocally()

        XCTAssertNotNil(appState.signOutError, "Keychain deletion error during signOutLocally() must be surfaced rather than silently swallowed")
        XCTAssertEqual(appState.authState, .unauthenticated(sessionExpired: false))
        XCTAssertNil(appState.modelContainer)
        XCTAssertNil(appState.sessionRevocationCode)
        let remainingAccessToken = await client.session.tokenStore.currentAccessToken
        XCTAssertNil(remainingAccessToken, "In-memory access token must still be cleared even when Keychain deletion fails")

        // Retrying once Keychain succeeds clears the surfaced signOutError.
        storage.shouldFailClear = false
        await appState.signOutLocally()
        XCTAssertNil(appState.signOutError)
        XCTAssertEqual(appState.authState, .unauthenticated(sessionExpired: false))
    }
}
