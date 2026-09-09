import XCTest
import Networking
@testable import BlackBox

@MainActor
final class DiscoverStoreTests: XCTestCase {
    func testInitialFailureIsNotAnEmptyAccountAndRetryRecovers() async {
        var fails = true
        let store = DiscoverStore(fetchCharacters: {
            if fails { throw URLError(.notConnectedToInternet) }
            return []
        }, onSessionExpired: {})
        await store.load()
        XCTAssertFalse(store.canOpenHistory)
        XCTAssertNotNil(store.errorMessage)
        fails = false
        await store.load()
        XCTAssertTrue(store.canOpenHistory)
        XCTAssertTrue(store.characters.isEmpty)
        XCTAssertNil(store.errorMessage)
    }

    func testReloadFailurePreservesKnownHistoryEntries() async {
        var fails = false
        let partner = CharacterSummary(id: "character", name: "小禾", avatarUrl: nil, memoryEnabled: false, diaryEnabled: false, createdAt: .now)
        let store = DiscoverStore(fetchCharacters: {
            if fails { throw URLError(.networkConnectionLost) }
            return [partner]
        }, onSessionExpired: {})
        await store.load()
        fails = true
        await store.load()
        XCTAssertEqual(store.characters, [partner])
        XCTAssertTrue(store.canOpenHistory)
        XCTAssertNotNil(store.errorMessage)
    }

    func testLeavingFencesLateUnauthorized() async {
        var continuation: CheckedContinuation<[CharacterSummary], any Error>?
        var expired = false
        let store = DiscoverStore(fetchCharacters: {
            try await withCheckedThrowingContinuation { continuation = $0 }
        }, onSessionExpired: { expired = true })
        let loading = Task { await store.load() }
        while continuation == nil { await Task.yield() }
        store.invalidate()
        continuation?.resume(throwing: APIError.unauthenticated)
        await loading.value
        XCTAssertFalse(expired)
        XCTAssertFalse(store.canOpenHistory)
    }
}
