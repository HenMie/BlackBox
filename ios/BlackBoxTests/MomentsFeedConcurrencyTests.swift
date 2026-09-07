import XCTest
import Networking
@testable import BlackBox

@MainActor
final class MomentsFeedConcurrencyTests: XCTestCase {
    func testLikeIsSerializedAndCountFollowsTheConfirmedState() async throws {
        let gate = MomentGate<Bool>()
        let client = MomentTransport(feeds: [try feed(["a"])], likeGate: gate)
        let store = MomentsFeedStore(client: client, characterFilter: "character", onSessionExpired: {})
        await store.load()
        let card = try XCTUnwrap(store.items.first)
        let first = Task { await store.toggleLike(card) }
        await gate.waitForRequest()
        await store.toggleLike(card)
        XCTAssertTrue(store.likingIds.contains("a"))
        await gate.finish(true)
        await first.value
        let calls = await client.likeCalls
        XCTAssertEqual(calls, 1)
        XCTAssertEqual(store.items.first?.userLiked, true)
        XCTAssertEqual(store.items.first?.likeCount, 1)
        XCTAssertTrue(store.likingIds.isEmpty)
    }

    func testCommentResponseFindsItsCardAfterFeedReorders() async throws {
        let gate = MomentGate<Components.Schemas.MomentInteractionResponse>()
        let client = MomentTransport(feeds: [try feed(["a", "b"]), try feed(["b"])], commentGate: gate)
        let store = MomentsFeedStore(client: client, characterFilter: "character", onSessionExpired: {})
        await store.load()
        let task = Task { await store.submitComment(momentId: "b", content: "新评论", profileId: "profile") }
        await gate.waitForRequest()
        await store.load()
        await gate.finish(try interaction("new", moment: "b"))
        let submitted = await task.value
        XCTAssertTrue(submitted)
        XCTAssertEqual(store.items.first?.id, "b")
        XCTAssertEqual(store.items.first?.comments.map(\.id), ["new"])
        store.cancelPendingRefreshes()
    }

    func testLateInteractionReadCannotEraseANewerComment() async throws {
        let gate = MomentGate<[Components.Schemas.MomentInteractionResponse]>()
        let client = MomentTransport(feeds: [try feed(["a"])], interactionGate: gate, comment: try interaction("new", moment: "a"))
        let store = MomentsFeedStore(client: client, characterFilter: "character", onSessionExpired: {})
        await store.load()
        let refresh = Task { await store.refreshInteractions(momentId: "a") }
        await gate.waitForRequest()
        let submitted = await store.submitComment(momentId: "a", content: "新评论", profileId: "profile")
        XCTAssertTrue(submitted)
        await gate.finish([])
        await refresh.value
        XCTAssertEqual(store.items.first?.comments.map(\.id), ["new"])
        XCTAssertEqual(store.items.first?.commentCount, 1)
        store.cancelPendingRefreshes()
    }

    func testLatePaginationCannotReplaceTheReloadCursor() async throws {
        let gate = MomentGate<Components.Schemas.MomentFeedResponse>()
        let client = MomentTransport(feeds: [try feed(["a"], cursor: "old"), try feed(["b"], cursor: "new")], pageGate: gate)
        let store = MomentsFeedStore(client: client, characterFilter: "character", onSessionExpired: {})
        await store.load()
        let paging = Task { await store.loadMoreIfAvailable() }
        await gate.waitForRequest()
        await store.load()
        await gate.finish(try feed(["c"]))
        await paging.value
        XCTAssertEqual(store.items.map(\.id), ["b"])
        XCTAssertTrue(store.hasMore)
    }

    private func feed(_ ids: [String], cursor: String? = nil) throws -> Components.Schemas.MomentFeedResponse {
        let moments = ids.map { id in
            ["id":id,"character_id":"character","user_id":"user","content":"正文","published_at":"2026-09-06T00:00:00Z",
             "created_at":"2026-09-06T00:00:00Z","trigger_type":"manual","like_count":0,"comment_count":0,"user_liked":false,"interactions":[],"media":[]] as [String:Any]
        }
        var object: [String:Any] = ["moments":moments]
        if let cursor { object["next_cursor"] = cursor }
        return try decode(object)
    }

    private func interaction(_ id: String, moment: String) throws -> Components.Schemas.MomentInteractionResponse {
        try decode(["id":id,"moment_id":moment,"actor_type":"user","user_id":"user","user_profile_id":"profile",
            "interaction_type":"comment","content":"新评论","created_at":"2026-09-06T00:00:00Z"])
    }

    private func decode<T: Decodable>(_ object: [String:Any]) throws -> T {
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        return try decoder.decode(T.self, from: JSONSerialization.data(withJSONObject: object))
    }
}

private actor MomentGate<Value: Sendable> {
    private var continuation: CheckedContinuation<Value, Never>?
    private var observer: CheckedContinuation<Void, Never>?
    func call() async -> Value {
        await withCheckedContinuation { continuation in
            self.continuation = continuation
            observer?.resume()
            observer = nil
        }
    }
    func waitForRequest() async {
        if continuation != nil { return }
        await withCheckedContinuation { observer = $0 }
    }
    func finish(_ value: Value) {
        continuation?.resume(returning: value)
        continuation = nil
    }
}

private actor MomentTransport: MomentsTransporting {
    var feeds: [Components.Schemas.MomentFeedResponse]
    let likeGate: MomentGate<Bool>?
    let commentGate: MomentGate<Components.Schemas.MomentInteractionResponse>?
    let interactionGate: MomentGate<[Components.Schemas.MomentInteractionResponse]>?
    let pageGate: MomentGate<Components.Schemas.MomentFeedResponse>?
    let comment: Components.Schemas.MomentInteractionResponse?
    private(set) var likeCalls = 0

    init(feeds: [Components.Schemas.MomentFeedResponse], likeGate: MomentGate<Bool>? = nil,
         commentGate: MomentGate<Components.Schemas.MomentInteractionResponse>? = nil,
         interactionGate: MomentGate<[Components.Schemas.MomentInteractionResponse]>? = nil,
         pageGate: MomentGate<Components.Schemas.MomentFeedResponse>? = nil,
         comment: Components.Schemas.MomentInteractionResponse? = nil) {
        self.feeds = feeds; self.likeGate = likeGate; self.commentGate = commentGate
        self.interactionGate = interactionGate; self.pageGate = pageGate; self.comment = comment
    }
    func momentsFeed(characterId: String?, cursor: String?, limit: Int64?) async throws -> Components.Schemas.MomentFeedResponse {
        if cursor != nil, let pageGate { return await pageGate.call() }
        return feeds.removeFirst()
    }
    func listCharacters() async throws -> [Components.Schemas.CharacterResponse] { [] }
    func likeMoment(momentId: String) async throws -> Bool {
        likeCalls += 1
        return await likeGate!.call()
    }
    func commentOnMoment(momentId: String, content: String, userProfileId: String) async throws -> Components.Schemas.MomentInteractionResponse {
        if let commentGate { return await commentGate.call() }
        return comment!
    }
    func listMomentInteractions(momentId: String) async throws -> [Components.Schemas.MomentInteractionResponse] {
        await interactionGate!.call()
    }
}
