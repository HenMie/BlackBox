import Foundation
import SwiftData
import XCTest
@testable import Persistence

@MainActor
final class ChatDraftStoreTests: XCTestCase {
    private func makeContainer() throws -> ModelContainer {
        try PersistenceModelContainer.makeContainer(inMemory: true)
    }

    func testSaveLoadAndWhitespaceRemoval() throws {
        let container = try makeContainer()
        let store = ChatDraftStore(container: container, serverKey: "srv-a", ownerUserId: "user-1")

        XCTAssertEqual(store.load(conversationId: "conv-1"), "")
        XCTAssertTrue(store.loadAll().isEmpty)

        store.save(text: "今晚一起去看星星吧", conversationId: "conv-1")
        XCTAssertEqual(store.load(conversationId: "conv-1"), "今晚一起去看星星吧")
        XCTAssertEqual(store.loadAll(), ["conv-1": "今晚一起去看星星吧"])

        // Overwrite existing draft
        store.save(text: "改一下，明天去看海 ", conversationId: "conv-1")
        XCTAssertEqual(store.load(conversationId: "conv-1"), "改一下，明天去看海 ")

        // Whitespace-only trims to empty and removes persisted record
        store.save(text: "   \n\t  ", conversationId: "conv-1")
        XCTAssertEqual(store.load(conversationId: "conv-1"), "")
        XCTAssertTrue(store.loadAll().isEmpty)
        let remaining = try ModelContext(container).fetch(FetchDescriptor<CachedChatDraft>())
        XCTAssertTrue(remaining.isEmpty)
    }

    func testServerAndOwnerIsolation() throws {
        let container = try makeContainer()
        let serverAUser1 = ChatDraftStore(container: container, serverKey: "srv-a", ownerUserId: "user-1")
        let serverAUser2 = ChatDraftStore(container: container, serverKey: "srv-a", ownerUserId: "user-2")
        let serverBUser1 = ChatDraftStore(container: container, serverKey: "srv-b", ownerUserId: "user-1")

        serverAUser1.save(text: "A-1 草稿", conversationId: "same-conv")
        serverAUser2.save(text: "A-2 草稿", conversationId: "same-conv")
        serverBUser1.save(text: "B-1 草稿", conversationId: "same-conv")

        XCTAssertEqual(serverAUser1.load(conversationId: "same-conv"), "A-1 草稿")
        XCTAssertEqual(serverAUser2.load(conversationId: "same-conv"), "A-2 草稿")
        XCTAssertEqual(serverBUser1.load(conversationId: "same-conv"), "B-1 草稿")
        XCTAssertEqual(serverAUser1.loadAll(), ["same-conv": "A-1 草稿"])

        // Removing one owner's drafts does not affect other owners or servers
        serverAUser1.removeAllForOwner()
        XCTAssertEqual(serverAUser1.load(conversationId: "same-conv"), "")
        XCTAssertEqual(serverAUser2.load(conversationId: "same-conv"), "A-2 草稿")
        XCTAssertEqual(serverBUser1.load(conversationId: "same-conv"), "B-1 草稿")
    }

    func testRemoveSingleConversationLeavesOthersIntact() throws {
        let container = try makeContainer()
        let store = ChatDraftStore(container: container, serverKey: "srv-a", ownerUserId: "user-1")

        store.save(text: "第一段", conversationId: "conv-1")
        store.save(text: "第二段", conversationId: "conv-2")

        store.remove(conversationId: "conv-1")
        XCTAssertEqual(store.load(conversationId: "conv-1"), "")
        XCTAssertEqual(store.load(conversationId: "conv-2"), "第二段")
    }

    func testPreviewSnippetCollapsesNewlinesAndWhitespace() {
        XCTAssertNil(ChatDraftStore.previewSnippet(for: ""))
        XCTAssertNil(ChatDraftStore.previewSnippet(for: "  \n\t "))
        XCTAssertEqual(
            ChatDraftStore.previewSnippet(for: "  明天\n  记得带伞   呀 "),
            "明天 记得带伞 呀"
        )
    }

    func testDraftKeyAvoidsDelimiterCollision() {
        let k1 = ChatDraftStore.draftKey(serverKey: "a.b", ownerUserId: "c", conversationId: "d")
        let k2 = ChatDraftStore.draftKey(serverKey: "a", ownerUserId: "b.c", conversationId: "d")
        XCTAssertNotEqual(k1, k2)
    }
}
