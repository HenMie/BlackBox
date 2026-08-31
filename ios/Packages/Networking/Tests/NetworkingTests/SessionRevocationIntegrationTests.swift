import Foundation
import XCTest
@testable import Networking

/// 会话吊销真链路集成测试(打本地 Rust 后端,默认 http://127.0.0.1:8080)。
/// 手动验证通道,与 IntegrationTests 同样不参与 make test-ios;
/// 后端不可达时整体 graceful skip,可达时不用 skip 代替契约断言。
final class SessionRevocationIntegrationTests: XCTestCase {

    private var baseURL: URL {
        if let value = ProcessInfo.processInfo.environment["BLACKBOX_TEST_BASE_URL"],
           let url = URL(string: value) {
            return url
        }
        return URL(string: "http://127.0.0.1:8080")!
    }

    private func makeClient() -> BlackBoxClient {
        BlackBoxClient(
            baseURL: baseURL,
            refreshTokenStorage: InMemoryRefreshTokenStorage(),
            urlSession: URLSession(configuration: .ephemeral)
        )
    }

    private func requireBackend(_ client: BlackBoxClient) async throws {
        do {
            _ = try await client.registerStatus()
        } catch {
            throw XCTSkip("后端不可达(\(baseURL)): \(error.localizedDescription),跳过集成测试")
        }
    }

    private func registerThrowaway(_ client: BlackBoxClient, tag: String) async throws {
        let suffix = UUID().uuidString.prefix(8).lowercased()
        try await client.register(
            email: "it-sr-\(tag)-\(suffix)@example.com",
            password: "test-pass-\(suffix)",
            username: "it-sr-\(tag)-\(suffix)"
        )
    }

    private func expectUnauthenticated(
        _ expression: () async throws -> Void,
        _ message: String
    ) async {
        do {
            try await expression()
            XCTFail(message)
        } catch let error as APIError {
            XCTAssertEqual(error, .unauthenticated, "\(message)(实际错误: \(error))")
        } catch {
            XCTFail("\(message)(非 APIError: \(error))")
        }
    }

    /// login -> refresh(轮换)-> logout -> 旧 refresh token 重放 401。
    func testLoginRefreshLogoutFlow() async throws {
        let client = makeClient()
        try await requireBackend(client)
        try await registerThrowaway(client, tag: "flow")

        // refresh:一次性 token 轮换,本地落新 token 对。
        let before = await client.session.tokenStore.currentRefreshToken()
        try await client.session.refreshNow()
        let rotated = await client.session.tokenStore.currentRefreshToken()
        XCTAssertNotNil(rotated)
        XCTAssertNotEqual(before, rotated, "refresh 应轮换出新的 refresh token")

        // logout:吊销当前会话并清本机。
        try await client.logout()
        let loggedIn = await client.isLoggedIn
        XCTAssertFalse(loggedIn)

        // 重放已吊销的 refresh token:401。
        await expectUnauthenticated(
            { try await client.refreshWithTokenForTesting(rotated!, urlSession: URLSession(configuration: .ephemeral)) },
            "logout 后的 refresh token 重放应返回 401"
        )
    }

    /// login(设备 A)-> login(设备 B)-> B 调 logout-all -> 两台设备的
    /// refresh 都 401(auth_session_revoked),本机 token 被清空。
    func testLogoutAllRevokesEverySession() async throws {
        let deviceA = makeClient()
        try await requireBackend(deviceA)
        let suffix = UUID().uuidString.prefix(8).lowercased()
        let email = "it-sr-all-\(suffix)@example.com"
        let password = "test-pass-\(suffix)"
        try await deviceA.register(email: email, password: password, username: "it-sr-all-\(suffix)")

        // 第二台"设备":独立 token 存储 + 独立会话。
        let deviceB = makeClient()
        try await deviceB.login(email: email, password: password)

        // B 退出所有设备:204,本机清空。
        try await deviceB.logoutAll()
        let bLoggedIn = await deviceB.isLoggedIn
        XCTAssertFalse(bLoggedIn, "logout-all 后本机 token 应立即清空")

        // A 的会话同样被吊销:refresh 401,本地 token 清空,稳定错误码记录。
        await expectUnauthenticated(
            { try await deviceA.session.refreshNow() },
            "logout-all 后其他设备的 refresh 应返回 401"
        )
        let aLoggedIn = await deviceA.isLoggedIn
        XCTAssertFalse(aLoggedIn, "refresh 401 后设备 A 的本地 token 应被清空")
        let code = await deviceA.session.lastRefreshFailureCode
        XCTAssertEqual(code, "auth_session_revoked")
    }

    /// refresh 重放检测:旧 token 重放 -> auth_refresh_replayed,
    /// 整个 session family 被吊销 -> 轮换出的新 token 也 401。
    func testRefreshReplayRevokesWholeFamily() async throws {
        let client = makeClient()
        try await requireBackend(client)
        try await registerThrowaway(client, tag: "replay")

        // 正常轮换一次:rt-old 作废,rt-new 入库。
        let old = await client.session.tokenStore.currentRefreshToken()
        XCTAssertNotNil(old)
        try await client.session.refreshNow()
        let rotated = await client.session.tokenStore.currentRefreshToken()
        XCTAssertNotNil(rotated)
        XCTAssertNotEqual(old, rotated)

        // 重放旧 token:401。
        await expectUnauthenticated(
            { try await client.refreshWithTokenForTesting(old!, urlSession: URLSession(configuration: .ephemeral)) },
            "重放已轮换的旧 refresh token 应返回 401"
        )

        // 重放检测吊销整个 family:轮换出的新 token 同样 401,本机清空。
        await expectUnauthenticated(
            { try await client.session.refreshNow() },
            "重放检测后整个 session family 应被吊销"
        )
        let loggedIn = await client.isLoggedIn
        XCTAssertFalse(loggedIn)
        let code = await client.session.lastRefreshFailureCode
        XCTAssertEqual(code, "auth_session_revoked")
    }

    /// admin 将用户设为 disabled:该用户全部会话被同事务吊销,
    /// refresh 返回 401(auth_account_disabled),本机 token 清空。
    /// 需要 BLACKBOX_TEST_ADMIN_EMAIL / BLACKBOX_TEST_ADMIN_PASSWORD
    /// (make bootstrap-admin 创建的 dev 管理员),未配置时 graceful skip。
    func testAdminDisableRevokesSession() async throws {
        guard let adminEmail = ProcessInfo.processInfo.environment["BLACKBOX_TEST_ADMIN_EMAIL"],
              let adminPassword = ProcessInfo.processInfo.environment["BLACKBOX_TEST_ADMIN_PASSWORD"],
              !adminEmail.isEmpty, !adminPassword.isEmpty
        else {
            throw XCTSkip("未配置 BLACKBOX_TEST_ADMIN_EMAIL/PASSWORD,跳过 admin 真链路")
        }

        let victim = makeClient()
        try await requireBackend(victim)
        let suffix = UUID().uuidString.prefix(8).lowercased()
        let victimEmail = "it-sr-admin-\(suffix)@example.com"
        try await victim.register(
            email: victimEmail,
            password: "test-pass-\(suffix)",
            username: "it-sr-admin-\(suffix)"
        )
        let victimId = try await victim.me().id

        let admin = makeClient()
        try await admin.login(email: adminEmail, password: adminPassword)
        let adminAccessToken = await admin.session.tokenStore.currentAccessToken
        let adminToken = try XCTUnwrap(adminAccessToken)

        // admin 将 victim 设为 disabled(原始请求:iOS 不消费 admin 契约)。
        var patch = URLRequest(url: baseURL.appendingPathComponent("api/v1/admin/users/\(victimId)"))
        patch.httpMethod = "PATCH"
        patch.setValue("application/json", forHTTPHeaderField: "Content-Type")
        patch.setValue("Bearer \(adminToken)", forHTTPHeaderField: "Authorization")
        patch.httpBody = Data(#"{"status":"disabled"}"#.utf8)
        let (_, patchResponse) = try await URLSession(configuration: .ephemeral).data(for: patch)
        XCTAssertEqual((patchResponse as? HTTPURLResponse)?.statusCode, 200, "admin 禁用用户应成功")
        defer {
            // 收尾:删除临时用户(级联清掉会话记录),失败不影响测试结果。
            var delete = URLRequest(url: baseURL.appendingPathComponent("api/v1/admin/users/\(victimId)"))
            delete.httpMethod = "DELETE"
            delete.setValue("Bearer \(adminToken)", forHTTPHeaderField: "Authorization")
            Task { _ = try? await URLSession(configuration: .ephemeral).data(for: delete) }
        }

        // victim 的 refresh 立即 401,稳定错误码 auth_account_disabled,本机清空。
        await expectUnauthenticated(
            { try await victim.session.refreshNow() },
            "被禁用用户的 refresh 应返回 401"
        )
        let loggedIn = await victim.isLoggedIn
        XCTAssertFalse(loggedIn, "refresh 401 后本机 token 应被清空")
        let code = await victim.session.lastRefreshFailureCode
        XCTAssertEqual(code, "auth_account_disabled")
    }
}
