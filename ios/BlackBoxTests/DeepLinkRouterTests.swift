import XCTest
import Networking
@testable import BlackBox

final class DeepLinkRouterTests: XCTestCase {
    private let sampleConversationId = "11111111-2222-3333-4444-555555555555"
    private let sampleCharacterId = "66666666-7777-8888-9999-aaaaaaaaaaaa"
    private let sampleMomentId = "bbbbbbbb-cccc-dddd-eeee-ffffffffffff"

    func testParsesChatDeepLinkAndNormalizesUUID() throws {
        let url = try XCTUnwrap(URL(string: "BLACKBOX://CHAT/\(sampleConversationId.uppercased())"))
        let parsed = BlackBoxDeepLink.parse(url)
        XCTAssertEqual(parsed, .chat(conversationId: sampleConversationId))
        XCTAssertEqual(parsed?.targetTab, .conversations)
    }

    func testParsesDiaryDeepLinkWithAndWithoutDate() throws {
        let withDate = try XCTUnwrap(URL(string: "blackbox://diary/\(sampleCharacterId)/2026-12-07"))
        XCTAssertEqual(
            BlackBoxDeepLink.parse(withDate),
            .diary(characterId: sampleCharacterId, date: "2026-12-07")
        )
        XCTAssertEqual(BlackBoxDeepLink.parse(withDate)?.targetTab, .discover)

        let withoutDate = try XCTUnwrap(URL(string: "blackbox://diary/\(sampleCharacterId)"))
        XCTAssertEqual(
            BlackBoxDeepLink.parse(withoutDate),
            .diary(characterId: sampleCharacterId, date: nil)
        )

        let leapYear = try XCTUnwrap(URL(string: "blackbox://diary/\(sampleCharacterId)/2024-02-29"))
        XCTAssertEqual(
            BlackBoxDeepLink.parse(leapYear),
            .diary(characterId: sampleCharacterId, date: "2024-02-29")
        )
    }

    func testParsesMomentsAndSettingsDeepLinks() throws {
        let bare = try XCTUnwrap(URL(string: "blackbox://moments"))
        XCTAssertEqual(BlackBoxDeepLink.parse(bare), .moments(characterId: nil, momentId: nil))
        XCTAssertEqual(BlackBoxDeepLink.parse(bare)?.targetTab, .discover)

        let full = try XCTUnwrap(
            URL(string: "blackbox://moments?character_id=\(sampleCharacterId.uppercased())&moment_id=\(sampleMomentId)")
        )
        XCTAssertEqual(
            BlackBoxDeepLink.parse(full),
            .moments(characterId: sampleCharacterId, momentId: sampleMomentId)
        )

        let settings = try XCTUnwrap(URL(string: "blackbox://settings"))
        XCTAssertEqual(BlackBoxDeepLink.parse(settings), .settings)
        XCTAssertEqual(BlackBoxDeepLink.parse(settings)?.targetTab, .profile)
    }

    func testRejectsMalformedAndUnsupportedURLs() throws {
        let invalidURLs = [
            "https://example.com/chat/\(sampleConversationId)",
            "blackbox://chat/not-a-uuid",
            "blackbox://chat/\(sampleConversationId)/extra",
            "blackbox://diary/\(sampleCharacterId)/2026-02-29",
            "blackbox://diary/\(sampleCharacterId)/2026-13-01",
            "blackbox://diary/\(sampleCharacterId)/not-a-date",
            "blackbox://moments?moment_id=bad-uuid",
            "blackbox://moments/extra-segment",
            "blackbox://settings/extra",
            "blackbox://unknown/\(sampleConversationId)",
        ]
        for raw in invalidURLs {
            let url = try XCTUnwrap(URL(string: raw))
            XCTAssertNil(BlackBoxDeepLink.parse(url), "Expected nil for \(raw)")
        }
    }

    @MainActor
    func testAppStateStoresDeepLinkAndClearsOnSignOut() async throws {
        let client = BlackBoxClient(baseURL: try XCTUnwrap(URL(string: "https://deep-link-test.invalid")))
        let state = AppState(client: client)

        let badURL = try XCTUnwrap(URL(string: "blackbox://chat/invalid"))
        state.handleIncomingURL(badURL)
        XCTAssertNil(state.pendingDeepLink)

        let chatURL = try XCTUnwrap(URL(string: "blackbox://chat/\(sampleConversationId)"))
        state.handleIncomingURL(chatURL)
        XCTAssertEqual(state.pendingDeepLink, .chat(conversationId: sampleConversationId))

        await state.signOutLocally()
        XCTAssertNil(state.pendingDeepLink)
    }
}
