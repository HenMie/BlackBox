import Foundation
import XCTest
@testable import Networking

/// TokenStore 单测:清理幂等、跨账户切换不串 token、storage 失败边界、
/// 代际(会话 epoch)递增与迟到写回拒绝。
final class TokenStoreTests: XCTestCase {

    /// save 永远失败的 storage:模拟 Keychain 不可用。
    private struct FailingStorage: RefreshTokenStorage {
        struct SaveError: Error {}
        func load() throws -> String? { nil }
        func save(_ token: String?) throws { throw SaveError() }
    }

    func testClearIsIdempotent() async throws {
        let store = TokenStore(storage: InMemoryRefreshTokenStorage())
        try await store.setTokens(TokenPair(accessToken: "at", refreshToken: "rt"))
        var hasTokens = await store.hasTokens
        XCTAssertTrue(hasTokens)

        await store.clear()
        await store.clear()

        hasTokens = await store.hasTokens
        let refresh = await store.currentRefreshToken()
        let access = await store.currentAccessToken
        XCTAssertFalse(hasTokens)
        XCTAssertNil(refresh)
        XCTAssertNil(access)
    }

    func testAccountSwitchingDoesNotLeakTokens() async throws {
        let store = TokenStore(storage: InMemoryRefreshTokenStorage())
        try await store.setTokens(TokenPair(accessToken: "at-a", refreshToken: "rt-a"))
        await store.clear()
        try await store.setTokens(TokenPair(accessToken: "at-b", refreshToken: "rt-b"))

        let access = await store.currentAccessToken
        let refresh = await store.currentRefreshToken()
        XCTAssertEqual(access, "at-b")
        XCTAssertEqual(refresh, "rt-b", "换账号后不得残留旧账号的 refresh token")
    }

    func testStorageFailureSurfacesOnSetButClearStillDropsMemoryToken() async throws {
        let store = TokenStore(storage: FailingStorage())
        do {
            try await store.setTokens(TokenPair(accessToken: "at", refreshToken: "rt"))
            XCTFail("storage 失败应上抛")
        } catch {
            // 预期上抛;access token 也不应写入(先持久化后写内存)。
        }
        var hasTokens = await store.hasTokens
        XCTAssertFalse(hasTokens)

        // clear 不因 storage 失败而抛错,且内存 token 一并清掉。
        await store.clear()
        hasTokens = await store.hasTokens
        XCTAssertFalse(hasTokens)
    }

    // MARK: - 代际(会话 epoch)

    func testGenerationAdvancesOnSetAndClear() async throws {
        let store = TokenStore(storage: InMemoryRefreshTokenStorage())
        let g0 = await store.generation
        try await store.setTokens(TokenPair(accessToken: "at", refreshToken: "rt"))
        let g1 = await store.generation
        await store.clear()
        let g2 = await store.generation
        XCTAssertNotEqual(g0, g1)
        XCTAssertNotEqual(g1, g2)
    }

    func testConditionalWriteIsRejectedAfterSessionChange() async throws {
        let store = TokenStore(storage: InMemoryRefreshTokenStorage())
        try await store.setTokens(TokenPair(accessToken: "at-old", refreshToken: "rt-old"))
        let snapshot = await store.generation

        // 会话变更(清理)后,基于旧代际的写回必须被拒绝。
        await store.clear()
        let wrote = try await store.setTokens(
            TokenPair(accessToken: "at-stale", refreshToken: "rt-stale"),
            ifUnchangedSince: snapshot
        )
        XCTAssertFalse(wrote)
        let access = await store.currentAccessToken
        let refresh = await store.currentRefreshToken()
        XCTAssertNil(access)
        XCTAssertNil(refresh)
    }

    func testConditionalWriteAppliesWhenGenerationUnchanged() async throws {
        let store = TokenStore(storage: InMemoryRefreshTokenStorage())
        try await store.setTokens(TokenPair(accessToken: "at-old", refreshToken: "rt-old"))
        let snapshot = await store.generation

        let wrote = try await store.setTokens(
            TokenPair(accessToken: "at-new", refreshToken: "rt-new"),
            ifUnchangedSince: snapshot
        )
        XCTAssertTrue(wrote)
        let access = await store.currentAccessToken
        let refresh = await store.currentRefreshToken()
        XCTAssertEqual(access, "at-new")
        XCTAssertEqual(refresh, "rt-new")
    }
}
