import Foundation
import Networking
import Persistence
import SwiftData
import XCTest
@testable import BlackBox

@MainActor
final class AccountCacheIsolationTests: XCTestCase {
    func testAccountsAndServersUseSeparatePersistentStores() throws {
        let testPrefix = "review-test-\(UUID().uuidString)"
        let serverA = URL(string: "https://one.example")!
        let serverB = URL(string: "https://two.example")!
        let contexts: [(URL, String)] = [(serverA, "user-a"), (serverA, "user-b"), (serverB, "user-a")]
        let names = contexts.map { "\(testPrefix)-\(ServerIdentity.storageKey(for: $0.0))-\($0.1)" }
        var storeURLs: Set<URL> = []
        defer {
            for url in storeURLs {
                for path in [url.path, url.path + "-wal", url.path + "-shm"] {
                    if FileManager.default.fileExists(atPath: path) {
                        do { try FileManager.default.removeItem(atPath: path) }
                        catch { XCTFail("测试缓存清理失败: \(error)") }
                    }
                }
            }
        }

        let first = try PersistenceModelContainer.makeContainer(namespace: names[0])
        storeURLs.formUnion(first.configurations.map(\.url))
        let firstContext = ModelContext(first)
        firstContext.insert(CachedCharacter(
            id: "same-character-id", name: "仅属于账号 A", isDefault: true,
            memoryEnabled: true, createdAt: .now, updatedAt: .now
        ))
        try firstContext.save()

        for name in names.dropFirst() {
            let other = try PersistenceModelContainer.makeContainer(namespace: name)
            storeURLs.formUnion(other.configurations.map(\.url))
            XCTAssertTrue(try ModelContext(other).fetch(FetchDescriptor<CachedCharacter>()).isEmpty)
        }
        XCTAssertEqual(storeURLs.count, 3)

        let reopened = try PersistenceModelContainer.makeContainer(namespace: names[0])
        let restored = try ModelContext(reopened).fetch(FetchDescriptor<CachedCharacter>())
        XCTAssertEqual(restored.map(\.name), ["仅属于账号 A"])
    }

    func testSignedOutAppDoesNotOpenUnownedCache() {
        let client = BlackBoxClient(
            baseURL: URL(string: "https://example.invalid")!,
            refreshTokenStorage: InMemoryRefreshTokenStorage()
        )
        XCTAssertNil(AppState(client: client).modelContainer)
    }
}
