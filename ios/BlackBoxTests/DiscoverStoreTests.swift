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

    func testRefreshForAppearUpdatesExistingNonEmptyRosterWithoutFlashingLoading() async {
        let initial = CharacterSummary(id: "char-1", name: "小禾", avatarUrl: nil, memoryEnabled: true, diaryEnabled: true, createdAt: .now)
        let renamed = CharacterSummary(id: "char-1", name: "小禾（新名）", avatarUrl: nil, memoryEnabled: true, diaryEnabled: true, createdAt: .now)
        let added = CharacterSummary(id: "char-2", name: "半夏", avatarUrl: nil, memoryEnabled: true, diaryEnabled: true, createdAt: .now)
        var pendingContinuation: CheckedContinuation<[CharacterSummary], any Error>?
        var shouldSuspend = false
        var immediateRoster = [initial]

        let store = DiscoverStore(fetchCharacters: {
            if shouldSuspend {
                return try await withCheckedThrowingContinuation { pendingContinuation = $0 }
            }
            return immediateRoster
        }, onSessionExpired: {})

        await store.refreshForAppear()
        XCTAssertEqual(store.phase, .loaded)
        XCTAssertEqual(store.characters, [initial])

        // Suspend refresh while in flight and assert phase remains .loaded (never flashes .loading).
        shouldSuspend = true
        let refreshTask = Task { await store.refreshForAppear() }
        while pendingContinuation == nil { await Task.yield() }
        XCTAssertEqual(store.phase, .loaded, "Silent refreshForAppear must remain .loaded while network request is in flight")
        XCTAssertEqual(store.characters, [initial])
        pendingContinuation?.resume(returning: [renamed, added])
        pendingContinuation = nil
        await refreshTask.value
        XCTAssertEqual(store.phase, .loaded)
        XCTAssertEqual(store.characters, [renamed, added])

        // All characters deleted on another tab
        shouldSuspend = false
        immediateRoster = []
        await store.refreshForAppear()
        XCTAssertEqual(store.phase, .loaded)
        XCTAssertTrue(store.characters.isEmpty)
    }

    func testConcurrentLoadAndRefreshForAppearCoalescesAndSurvivesCallerCancellation() async {
        let partner = CharacterSummary(id: "char-1", name: "小满", avatarUrl: nil, memoryEnabled: true, diaryEnabled: true, createdAt: .now)
        var fetchCalls = 0
        var continuation: CheckedContinuation<[CharacterSummary], any Error>?
        let store = DiscoverStore(fetchCharacters: {
            fetchCalls += 1
            return try await withCheckedThrowingContinuation { continuation = $0 }
        }, onSessionExpired: {})

        let first = Task { await store.load() }
        while continuation == nil { await Task.yield() }
        XCTAssertEqual(fetchCalls, 1)
        XCTAssertEqual(store.phase, .loading)

        // Concurrent refreshForAppear coalesces onto the active fetch instead of bumping generation or starting a duplicate call.
        let second = Task { await store.refreshForAppear() }
        await Task.yield()
        XCTAssertEqual(fetchCalls, 1)

        // Cancelling the first caller returns promptly without wedging the store or cancelling the shared fetch.
        first.cancel()
        await first.value
        XCTAssertEqual(store.phase, .loading)

        continuation?.resume(returning: [partner])
        await second.value
        XCTAssertEqual(fetchCalls, 1)
        XCTAssertEqual(store.phase, .loaded)
        XCTAssertEqual(store.characters, [partner])
        XCTAssertTrue(store.canOpenHistory)
    }

    func testMomentsDeepLinkDestinationPreservesCharacterIdWithAndWithoutCachedCharacter() {
        let characterId = "66666666-7777-8888-9999-aaaaaaaaaaaa"
        let momentId = "bbbbbbbb-cccc-dddd-eeee-ffffffffffff"
        let cached = CharacterSummary(
            id: characterId.uppercased(),
            name: "小满",
            avatarUrl: nil,
            memoryEnabled: true,
            diaryEnabled: true,
            createdAt: .now
        )

        let matched = DiscoverMomentsDestination.fromDeepLink(
            characterId: characterId,
            momentId: momentId,
            characters: [cached]
        )
        XCTAssertEqual(matched.characterId, cached.id)
        XCTAssertEqual(matched.character, cached)
        XCTAssertEqual(matched.highlightedMomentId, momentId)
        XCTAssertEqual(matched.title, "小满的动态")

        // Even when the character roster does not contain the target yet, characterId MUST NOT be dropped.
        let uncached = DiscoverMomentsDestination.fromDeepLink(
            characterId: characterId,
            momentId: momentId,
            characters: []
        )
        XCTAssertEqual(uncached.characterId, characterId)
        XCTAssertNil(uncached.character)
        XCTAssertEqual(uncached.highlightedMomentId, momentId)
        XCTAssertEqual(uncached.title, "TA 的动态")

        let unfiltered = DiscoverMomentsDestination.fromDeepLink(
            characterId: nil,
            momentId: momentId,
            characters: [cached]
        )
        XCTAssertNil(unfiltered.characterId)
        XCTAssertNil(unfiltered.character)
        XCTAssertEqual(unfiltered.highlightedMomentId, momentId)
        XCTAssertEqual(unfiltered.title, "动态")
    }
}
