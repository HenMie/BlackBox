import Foundation
import XCTest
@testable import Networking

/// AuthSession / RefreshCoordinator 的确定性单测(注入 refresh 执行体,不走网络)。
/// 覆盖:并发 401 共享单个 refresh、重放不再发送旧 token、401/503 清理、
/// 传输错误边界、旧会话迟到完成不回写新会话。
final class AuthSessionTests: XCTestCase {

    /// 记录每次收到的 refresh token,并按注入的行为返回。
    private final class RefreshStub: @unchecked Sendable {
        enum Behavior: Sendable {
            case succeed
            case fail(RefreshFailure)
            case transport
        }

        private let lock = NSLock()
        private var received: [String] = []
        var behavior: Behavior = .succeed
        /// succeed 模式下生成新 token 对的计数后缀。
        private var rotations = 0

        var sentTokens: [String] {
            lock.lock()
            defer { lock.unlock() }
            return received
        }

        var callCount: Int { sentTokens.count }

        func handle(_ refreshToken: String) async throws -> TokenPair {
            let (currentBehavior, rotation) = record(refreshToken)
            switch currentBehavior {
            case .succeed:
                return TokenPair(accessToken: "at-new-\(rotation)", refreshToken: "rt-new-\(rotation)")
            case let .fail(failure):
                throw failure
            case .transport:
                throw APIError.transport("断网")
            }
        }

        private func record(_ refreshToken: String) -> (Behavior, Int) {
            lock.lock()
            defer { lock.unlock() }
            received.append(refreshToken)
            rotations += 1
            return (behavior, rotations)
        }
    }

    private func makeSession(
        stub: RefreshStub,
        storage: InMemoryRefreshTokenStorage = InMemoryRefreshTokenStorage()
    ) -> AuthSession {
        let store = TokenStore(storage: storage)
        return AuthSession(tokenStore: store) { try await stub.handle($0) }
    }

    private func seed(_ session: AuthSession, access: String = "at-old", refresh: String = "rt-old") async throws {
        try await session.tokenStore.setTokens(TokenPair(accessToken: access, refreshToken: refresh))
    }

    // MARK: - 并发 401 共享单个 refresh

    func testConcurrent401ShareSingleRefreshTask() async throws {
        let stub = RefreshStub()
        let session = makeSession(stub: stub)
        try await seed(session)

        // 8 个并发 401:全部携带同一个失败的 access token。
        await withTaskGroup(of: Void.self) { group in
            for _ in 0 ..< 8 {
                group.addTask {
                    try? await session.refreshAfterUnauthorized(failedAccessToken: "at-old")
                }
            }
        }

        XCTAssertEqual(stub.callCount, 1, "并发 401 必须只触发一次 refresh")
        XCTAssertEqual(stub.sentTokens, ["rt-old"])
        let access = await session.tokenStore.currentAccessToken
        let refresh = try await session.tokenStore.currentRefreshToken()
        XCTAssertEqual(access, "at-new-1")
        XCTAssertEqual(refresh, "rt-new-1")
    }

    // MARK: - 401 清理 + 稳定错误码记录

    func testRefresh401ClearsTokensAndRecordsCode() async throws {
        let stub = RefreshStub()
        stub.behavior = .fail(RefreshFailure(statusCode: 401, code: "auth_refresh_replayed"))
        let session = makeSession(stub: stub)
        try await seed(session)

        do {
            try await session.refreshAfterUnauthorized(failedAccessToken: "at-old")
            XCTFail("refresh 401 应抛 unauthenticated")
        } catch let error as APIError {
            XCTAssertEqual(error, .unauthenticated)
        }

        let hasTokens = try await session.tokenStore.hasTokens
        let refresh = try await session.tokenStore.currentRefreshToken()
        XCTAssertFalse(hasTokens)
        XCTAssertNil(refresh, "401 后 Keychain/storage 里不得残留 refresh token")
        let code = await session.lastRefreshFailureCode
        XCTAssertEqual(code, "auth_refresh_replayed")
    }

    /// 服务端已标记 used 的 refresh token 不得再次发送:
    /// 第一次失败后本地已清空,第二次 401 直接走"无 refresh token"路径,不再发请求。
    func testUsedRefreshTokenIsNeverSentTwice() async throws {
        let stub = RefreshStub()
        stub.behavior = .fail(RefreshFailure(statusCode: 401, code: "auth_refresh_revoked"))
        let session = makeSession(stub: stub)
        try await seed(session)

        for _ in 0 ..< 2 {
            do {
                try await session.refreshAfterUnauthorized(failedAccessToken: "at-old")
                XCTFail("应抛 unauthenticated")
            } catch let error as APIError {
                XCTAssertEqual(error, .unauthenticated)
            }
        }

        XCTAssertEqual(stub.callCount, 1, "旧 refresh token 不得发送第二次")
    }

    // MARK: - 503 暂时不可用不等于会话吊销

    func testRefresh503PreservesTokens() async throws {
        let failure = APIError.http(statusCode: 503, code: "service_unavailable", message: "暂时不可用", retryable: true)
        let session = AuthSession(tokenStore: TokenStore(storage: InMemoryRefreshTokenStorage())) { _ in
            throw failure
        }
        try await seed(session)

        do {
            try await session.refreshAfterUnauthorized(failedAccessToken: "at-old")
            XCTFail("refresh 503 应原样上抛")
        } catch let error as APIError {
            XCTAssertEqual(error, failure)
        }

        let hasTokens = try await session.tokenStore.hasTokens
        XCTAssertTrue(hasTokens)
    }

    // MARK: - 传输错误边界:不清会话

    func testTransportErrorKeepsSession() async throws {
        let stub = RefreshStub()
        stub.behavior = .transport
        let session = makeSession(stub: stub)
        try await seed(session)

        do {
            try await session.refreshAfterUnauthorized(failedAccessToken: "at-old")
            XCTFail("应抛 transport")
        } catch let error as APIError {
            guard case .transport = error else {
                return XCTFail("期望 transport,实际: \(error)")
            }
        }

        let hasTokens = try await session.tokenStore.hasTokens
        let refresh = try await session.tokenStore.currentRefreshToken()
        XCTAssertTrue(hasTokens, "网络临时错误不得清空会话")
        XCTAssertEqual(refresh, "rt-old")
    }

    // MARK: - 旧会话迟到完成不回写新会话(代际隔离)

    func testStaleRefreshCompletionDoesNotOverwriteNewSession() async throws {
        let gate = RefreshGate()
        let store = TokenStore(storage: InMemoryRefreshTokenStorage())
        let session = AuthSession(tokenStore: store) { _ in
            await gate.wait()
            return TokenPair(accessToken: "at-old-refreshed", refreshToken: "rt-old-refreshed")
        }
        try await store.setTokens(TokenPair(accessToken: "at-old", refreshToken: "rt-old"))

        // 旧会话的 refresh 在飞。
        async let refreshResult: Void = session.refreshAfterUnauthorized(failedAccessToken: "at-old")
        await gate.waitUntilEntered()

        // 期间:退登清理 + 新账号登录。
        try await store.clear()
        try await store.setTokens(TokenPair(accessToken: "at-b", refreshToken: "rt-b"))

        await gate.open()
        do {
            try await refreshResult
            XCTFail("旧请求不得以新账号重放")
        } catch is CancellationError {
            // 旧会话的请求停止，避免调用方拿新账号 token 重放旧操作。
        }

        let access = await store.currentAccessToken
        let refresh = try await store.currentRefreshToken()
        XCTAssertEqual(access, "at-b", "旧会话的迟到完成不得覆盖新会话")
        XCTAssertEqual(refresh, "rt-b")
    }

    func testStaleRefreshFailureDoesNotClearNewSession() async throws {
        let gate = RefreshGate()
        let store = TokenStore(storage: InMemoryRefreshTokenStorage())
        let session = AuthSession(tokenStore: store) { _ in
            await gate.wait()
            throw RefreshFailure(statusCode: 401, code: "auth_session_revoked")
        }
        try await store.setTokens(TokenPair(accessToken: "at-old", refreshToken: "rt-old"))

        let refresh = Task { try await session.refreshNow() }
        await gate.waitUntilEntered()
        try await store.setTokens(TokenPair(accessToken: "at-new-account", refreshToken: "rt-new-account"))
        await gate.open()

        do {
            try await refresh.value
            XCTFail("旧账号请求应取消")
        } catch is CancellationError {
            // 不能把旧账号的 401 传成新账号的会话失效。
        } catch {
            XCTFail("应取消旧请求,实际: \(error)")
        }
        let access = await store.currentAccessToken
        let token = try await store.currentRefreshToken()
        XCTAssertEqual(access, "at-new-account")
        XCTAssertEqual(token, "rt-new-account")
        let failureCode = await session.lastRefreshFailureCode
        XCTAssertNil(failureCode, "旧账号错误不得污染新账号提示")
    }

    /// 无 refresh token 时 refreshNow 直接 unauthenticated,不发请求。
    func testRefreshNowWithoutTokenThrowsWithoutRequest() async {
        let stub = RefreshStub()
        let session = makeSession(stub: stub)

        do {
            try await session.refreshNow()
            XCTFail("应抛 unauthenticated")
        } catch let error as APIError {
            XCTAssertEqual(error, .unauthenticated)
        } catch {
            XCTFail("期望 unauthenticated,实际: \(error)")
        }
        XCTAssertEqual(stub.callCount, 0)
    }
}

/// 可控闸门:让测试在 refresh 处理中途插入会话变更。
private final class RefreshGate: @unchecked Sendable {
    private let lock = NSLock()
    private var continuations: [CheckedContinuation<Void, Never>] = []
    private var entered = false
    private var isOpen = false

    private var hasEntered: Bool {
        lock.lock()
        defer { lock.unlock() }
        return entered
    }

    func wait() async {
        await withCheckedContinuation { continuation in
            enqueue(continuation)
        }
    }

    func waitUntilEntered() async {
        while !hasEntered {
            try? await Task.sleep(for: .milliseconds(10))
        }
    }

    func open() {
        lock.lock()
        isOpen = true
        let pending = continuations
        continuations.removeAll()
        lock.unlock()
        pending.forEach { $0.resume() }
    }

    private func enqueue(_ continuation: CheckedContinuation<Void, Never>) {
        lock.lock()
        continuations.append(continuation)
        entered = true
        let open = isOpen
        let pending = open ? continuations : []
        if open { continuations.removeAll() }
        lock.unlock()
        pending.forEach { $0.resume() }
    }
}
