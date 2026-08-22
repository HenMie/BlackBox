import XCTest
@testable import BlackBox

/// 身份体系(波 A)纯逻辑单测:持久化 key 结构 + 冷启动回落路径(IdentityResolution)。
final class IdentityStoreTests: XCTestCase {
    private func identity(
        _ id: String,
        isDefault: Bool = false
    ) -> IdentityStore.Identity {
        IdentityStore.Identity(id: id, username: "身份\(id)", avatarUrl: nil, isDefault: isDefault)
    }

    // MARK: - storageKey(按 user id 隔离)

    func testStorageKeyContainsUserId() {
        XCTAssertEqual(IdentityResolution.storageKey(userId: "u1"), "bb.currentProfileId.u1")
        XCTAssertEqual(IdentityResolution.storageKey(userId: "u2"), "bb.currentProfileId.u2")
        XCTAssertNotEqual(
            IdentityResolution.storageKey(userId: "u1"),
            IdentityResolution.storageKey(userId: "u2")
        )
    }

    // MARK: - resolveCurrent(冷启动恢复 / 回落)

    func testSavedIdStillInListRestores() {
        let identities = [identity("a", isDefault: true), identity("b")]
        XCTAssertEqual(
            IdentityResolution.resolveCurrent(savedId: "b", identities: identities),
            identities[1]
        )
    }

    func testSavedIdDeletedFallsBackToDefault() {
        // 上次身份已被删(列表里找不到):回落默认身份,不指向幽灵。
        let identities = [identity("a", isDefault: true), identity("b")]
        XCTAssertEqual(
            IdentityResolution.resolveCurrent(savedId: "ghost", identities: identities),
            identities[0]
        )
    }

    func testNoSavedIdFallsBackToDefault() {
        let identities = [identity("a"), identity("b", isDefault: true)]
        XCTAssertEqual(
            IdentityResolution.resolveCurrent(savedId: nil, identities: identities),
            identities[1]
        )
    }

    func testNoDefaultFallsBackToFirst() {
        let identities = [identity("a"), identity("b")]
        XCTAssertEqual(
            IdentityResolution.resolveCurrent(savedId: nil, identities: identities),
            identities[0]
        )
    }

    func testEmptyListResolvesToNil() {
        XCTAssertNil(IdentityResolution.resolveCurrent(savedId: "a", identities: []))
        XCTAssertNil(IdentityResolution.resolveCurrent(savedId: nil, identities: []))
    }
}
