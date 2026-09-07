import Foundation
import HTTPTypes
import OpenAPIRuntime
import XCTest
@testable import Networking

final class ClientSessionIsolationTests: XCTestCase {
    func testResponseBodyFromOldAccountCannotBeReadAfterNewLogin() async throws {
        let baseURL = try XCTUnwrap(URL(string: "https://example.invalid"))
        let tokens = TokenStore(storage: InMemoryRefreshTokenStorage())
        try await tokens.setTokens(.init(accessToken: "old-access", refreshToken: "old-refresh"))
        let session = AuthSession(tokenStore: tokens) { _ in throw APIError.unauthenticated }
        let middleware = AuthMiddleware(session: session)
        let (_, body) = try await middleware.intercept(
            HTTPRequest(method: .get, scheme: "https", authority: "example.invalid", path: "/account-data"),
            body: nil, baseURL: baseURL, operationID: "account_data"
        ) { _, _, _ in
            (HTTPResponse(status: .ok), HTTPBody(Data("old account data".utf8)))
        }
        try await tokens.setTokens(.init(accessToken: "new-access", refreshToken: "new-refresh"))
        do {
            for try await _ in try XCTUnwrap(body) {}
            XCTFail("旧账号响应体应取消，不能交给新会话")
        } catch is CancellationError {}
    }

    func testPinnedAccountCannotSendAnOperationWithNewAccountCredentials() async throws {
        let tokens = TokenStore(storage: InMemoryRefreshTokenStorage())
        try await tokens.setTokens(.init(accessToken: "old-access", refreshToken: "old-refresh"))
        let original = await tokens.sessionGeneration
        let session = AuthSession(tokenStore: tokens) { _ in throw APIError.unauthenticated }
        let middleware = AuthMiddleware(session: session)
        try await tokens.setTokens(.init(accessToken: "new-access", refreshToken: "new-refresh"))
        do {
            _ = try await AuthRequestContext.$sessionGeneration.withValue(original) {
                try await middleware.intercept(
                    HTTPRequest(method: .post, scheme: "https", authority: "example.invalid", path: "/logout-all"),
                    body: nil, baseURL: URL(string: "https://example.invalid")!, operationID: "logout_all"
                ) { _, _, _ in
                    XCTFail("旧账号操作不得携带新账号 token 发出")
                    return (HTTPResponse(status: .noContent), nil)
                }
            }
            XCTFail("必须取消旧账号操作")
        } catch is CancellationError {}
        let access = await tokens.currentAccessToken
        XCTAssertEqual(access, "new-access")
    }

    func testLateLogoutDoesNotClearNewLogin() async throws {
        try await assertLateLogoutPreservesNewSession(allDevices: false)
    }

    func testLateLogoutAllDoesNotClearNewLogin() async throws {
        try await assertLateLogoutPreservesNewSession(allDevices: true)
    }

    private func assertLateLogoutPreservesNewSession(allDevices: Bool) async throws {
        let started = expectation(description: "logout request started")
        let gate = ResponseGate()
        let baseURL = try XCTUnwrap(URL(string: "https://example.invalid"))
        let tokens = TokenStore(storage: InMemoryRefreshTokenStorage())
        try await tokens.setTokens(.init(accessToken: "old-access", refreshToken: "old-refresh"))
        let session = AuthSession(tokenStore: tokens) { _ in
            XCTFail("logout 不应刷新")
            throw APIError.unauthenticated
        }
        let transport = LogoutTransport(started: started, gate: gate)
        let client = BlackBoxClient(
            baseURL: baseURL,
            session: session,
            client: Client(serverURL: baseURL, transport: transport)
        )
        let logout = Task {
            if allDevices { try await client.logoutAll() }
            else { try await client.logout() }
        }
        await fulfillment(of: [started], timeout: 5)
        try await tokens.setTokens(.init(accessToken: "new-access", refreshToken: "new-refresh"))
        await gate.open()
        try await logout.value

        let access = await tokens.currentAccessToken
        let refresh = try await tokens.currentRefreshToken()
        XCTAssertEqual(access, "new-access")
        XCTAssertEqual(refresh, "new-refresh")
    }
}

private actor ResponseGate {
    private var opened = false
    private var continuation: CheckedContinuation<Void, Never>?

    func wait() async {
        guard !opened else { return }
        await withCheckedContinuation { continuation = $0 }
    }

    func open() {
        opened = true
        continuation?.resume()
        continuation = nil
    }
}

private struct LogoutTransport: ClientTransport {
    let started: XCTestExpectation
    let gate: ResponseGate

    func send(
        _ request: HTTPRequest,
        body: HTTPBody?,
        baseURL: URL,
        operationID: String
    ) async throws -> (HTTPResponse, HTTPBody?) {
        started.fulfill()
        await gate.wait()
        return (HTTPResponse(status: .noContent), nil)
    }
}
