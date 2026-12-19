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
        let targets = await client.likeTargets
        XCTAssertEqual(targets, [true])
        XCTAssertEqual(store.items.first?.userLiked, true)
        XCTAssertEqual(store.items.first?.likeCount, 1)
        XCTAssertTrue(store.likingIds.isEmpty)
    }

    func testCommentResponseFindsItsCardAfterFeedReorders() async throws {
        let gate = MomentGate<Components.Schemas.MomentInteractionResponse>()
        let client = MomentTransport(feeds: [try feed(["a", "b"]), try feed(["b"])], commentGate: gate)
        let store = MomentsFeedStore(client: client, characterFilter: "character", onSessionExpired: {})
        await store.load()
        let task = Task { await store.submitComment(momentId: "b", content: "新评论", profileId: "profile", idempotencyKey: "comment-b") }
        await gate.waitForRequest()
        await store.load()
        await gate.finish(try interaction("new", moment: "b"))
        let submitted = await task.value
        XCTAssertTrue(submitted)
        let keys = await client.commentKeys
        XCTAssertEqual(keys, ["comment-b"])
        XCTAssertEqual(store.items.first?.id, "b")
        XCTAssertEqual(store.items.first?.comments.map(\.id), ["new"])
        store.cancelPendingRefreshes()
    }

    func testLikeTargetUsesLatestConfirmedStateEvenWhenTappedCardIsStale() async throws {
        let gate = MomentGate<Bool>()
        let client = MomentTransport(feeds: [try feed(["a"])], likeGate: gate)
        let store = MomentsFeedStore(client: client, characterFilter: "character", onSessionExpired: {})
        await store.load()
        let staleCard = try XCTUnwrap(store.items.first)
        let first = Task { await store.toggleLike(staleCard) }
        await gate.waitForRequest()
        await gate.finish(true)
        await first.value

        let second = Task { await store.toggleLike(staleCard) }
        await gate.waitForRequest()
        await gate.finish(false)
        await second.value

        let targets = await client.likeTargets
        XCTAssertEqual(targets, [true, false])
        XCTAssertEqual(store.items.first?.userLiked, false)
        XCTAssertEqual(store.items.first?.likeCount, 0)
    }

    func testRestoredCommentObservesSlowReplyUntilCompletionAndInsertsItOnce() async throws {
        let comment = try interaction("user-comment", moment: "a", task: "reply-task")
        let reply = try interaction("reply-result", moment: "a")
        var page = try feed(["a"])
        page.moments[0].interactions = [comment]
        let client = MomentTransport(feeds: [page], taskResponses: [
            try replyTask("queued"), try replyTask("running"), try replyTask("completed")
        ], finalInteractions: [comment, reply])
        let store = MomentsFeedStore(client: client, characterFilter: "character", waitForReplyPoll: {}, onSessionExpired: {})
        await store.load()

        await store.observeReplies(momentId: "a")

        XCTAssertEqual(store.replyTasks["reply-task"]?.status, .completed)
        XCTAssertEqual(store.items.first?.comments.map(\.id), ["user-comment", "reply-result"])
        XCTAssertEqual(store.items.first?.commentCount, 2)
        let reads = await client.taskReadCount
        XCTAssertEqual(reads, 3)
        let interactionReads = await client.interactionReadCount
        XCTAssertEqual(interactionReads, 1)
        XCTAssertNil(store.replyErrors["reply-task"])
    }

    func testReplyFailureCanRetryOriginalTaskWithoutSubmittingAnotherComment() async throws {
        let comment = try interaction("user-comment", moment: "a", task: "reply-task")
        var page = try feed(["a"])
        page.moments[0].interactions = [comment]
        let client = MomentTransport(feeds: [page], taskResponses: [try replyTask("failed")], retryResponse: try replyTask("queued"))
        let store = MomentsFeedStore(client: client, characterFilter: "character", waitForReplyPoll: {}, onSessionExpired: {})
        await store.load()
        await store.observeReplies(momentId: "a")

        await store.retryReply(id: "reply-task")

        XCTAssertEqual(store.replyTasks["reply-task"]?.status, .queued)
        XCTAssertEqual(store.replyObservationRevision, 1)
        XCTAssertEqual(store.items.first?.comments.map(\.id), ["user-comment"])
        let retries = await client.retriedTaskIds
        XCTAssertEqual(retries, ["reply-task"])
    }

    func testUncertainReplyIsVisibleButCannotBeRetried() async throws {
        var page = try feed(["a"])
        page.moments[0].interactions = [try interaction("user-comment", moment: "a", task: "reply-task")]
        let client = MomentTransport(feeds: [page], taskResponses: [try replyTask("uncertain")])
        let store = MomentsFeedStore(client: client, characterFilter: "character", waitForReplyPoll: {}, onSessionExpired: {})
        await store.load()
        await store.observeReplies(momentId: "a")
        await store.retryReply(id: "reply-task")
        XCTAssertEqual(store.replyTasks["reply-task"]?.status, .uncertain)
        let retries = await client.retriedTaskIds
        XCTAssertTrue(retries.isEmpty)
    }

    func testRetryFencesOldObserverBeforeTheNewObservationStarts() async throws {
        var page = try feed(["a"])
        page.moments[0].interactions = [try interaction("user-comment", moment: "a", task: "reply-task")]
        let gate = MomentGate<Components.Schemas.SocialGenerationTask>()
        let client = MomentTransport(feeds: [page], taskResponses: [try replyTask("failed")],
            retryResponse: try replyTask("queued"), taskGate: gate)
        let store = MomentsFeedStore(client: client, characterFilter: "character", waitForReplyPoll: {}, onSessionExpired: {})
        await store.load()
        await store.observeReplies(momentId: "a")
        let oldObservation = Task { await store.observeReplies(momentId: "a") }
        await gate.waitForRequest()
        await store.retryReply(id: "reply-task")
        await gate.finish(try replyTask("failed"))
        await oldObservation.value
        XCTAssertEqual(store.replyTasks["reply-task"]?.status, .queued)
    }

    func testCancelledReplyObservationDiscardsLateServerResponse() async throws {
        var page = try feed(["a"])
        page.moments[0].interactions = [try interaction("user-comment", moment: "a", task: "reply-task")]
        let gate = MomentGate<Components.Schemas.SocialGenerationTask>()
        let client = MomentTransport(feeds: [page], taskGate: gate)
        let store = MomentsFeedStore(client: client, characterFilter: "character", waitForReplyPoll: {}, onSessionExpired: {})
        await store.load()
        let observation = Task { await store.observeReplies(momentId: "a") }
        await gate.waitForRequest()
        observation.cancel()
        store.cancelPendingRefreshes()
        await gate.finish(try replyTask("completed"))
        await observation.value
        XCTAssertNil(store.replyTasks["reply-task"])
        XCTAssertEqual(store.items.first?.comments.map(\.id), ["user-comment"])
    }

    private func replyTask(_ status: String) throws -> Components.Schemas.SocialGenerationTask {
        try decode(["id":"reply-task", "kind":"moment_reply", "character_id":"character", "status":status,
            "source_interaction_id":"user-comment", "result_id":"reply-result", "attempt":1,
            "retryable":status == "failed", "created_at":"2026-09-06T00:00:00Z", "updated_at":"2026-09-06T00:00:00Z"])
    }

    func testMemoryObservationTracksPendingToCompletedWithoutReplacingInteractions() async throws {
        var page = try feed(["a"])
        page.moments[0].userLiked = true
        page.moments[0].likeCount = 1
        page.moments[0].interactions = [try interaction("user-comment", moment: "a")]
        let client = MomentTransport(feeds: [page], memoryResponses: [
            .success(try memoryResponse("pending")), .success(try memoryResponse("processing")), .success(try memoryResponse("completed"))
        ])
        let store = MomentsFeedStore(client: client, characterFilter: "character", waitForReplyPoll: {}, onSessionExpired: {})
        await store.load()
        await store.observeMemory(momentId: "a")
        XCTAssertEqual(store.items.first?.memorySyncStatus, "completed")
        XCTAssertEqual(store.items.first?.comments.map(\.id), ["user-comment"])
        XCTAssertEqual(store.items.first?.likeCount, 1)
        XCTAssertEqual(store.items.first?.userLiked, true)
        let reads = await client.memoryReadCount
        XCTAssertEqual(reads, 3)
    }

    func testMemoryRetryOnlySchedulesSyncAndThenTracksCompletion() async throws {
        var page = try feed(["a"])
        page.moments[0].memorySyncStatus = "failed"
        let client = MomentTransport(feeds: [page], memoryResponses: [.success(try memoryResponse("completed"))],
            memoryRetry: .success(try memoryResponse("pending")))
        let store = MomentsFeedStore(client: client, characterFilter: "character", waitForReplyPoll: {}, onSessionExpired: {})
        await store.load()
        await store.retryMemorySync(momentId: "a")
        XCTAssertEqual(store.items.first?.memorySyncStatus, "pending")
        XCTAssertTrue(store.syncingMemoryIds.isEmpty)
        await store.observeMemory(momentId: "a")
        XCTAssertEqual(store.items.first?.memorySyncStatus, "completed")
        let retries = await client.memoryRetryIds
        XCTAssertEqual(retries, ["a"])
        let comments = await client.commentKeys
        XCTAssertTrue(comments.isEmpty)
    }

    func testMemoryReadFailureKeepsContentAndCanRecover() async throws {
        let client = MomentTransport(feeds: [try feed(["a"])], memoryResponses: [
            .failure(.http(statusCode: 503, code: nil, message: "Unavailable", retryable: true)),
            .success(try memoryResponse("completed"))
        ])
        let store = MomentsFeedStore(client: client, characterFilter: "character", waitForReplyPoll: {}, onSessionExpired: {})
        await store.load()
        await store.observeMemory(momentId: "a")
        XCTAssertNotNil(store.memoryErrors["a"])
        XCTAssertEqual(store.items.first?.content, "正文")
        XCTAssertEqual(store.items.first?.memorySyncStatus, "unconfirmed")
        await store.observeMemory(momentId: "a")
        XCTAssertNil(store.memoryErrors["a"])
        XCTAssertEqual(store.items.first?.memorySyncStatus, "completed")
    }

    func testMemoryRetryRejectsLateStatusFromPreviousObserver() async throws {
        let gate = MomentGate<Components.Schemas.MomentResponse>()
        let client = MomentTransport(feeds: [try feed(["a"])], memoryRetry: .success(try memoryResponse("pending")), memoryGate: gate)
        let store = MomentsFeedStore(client: client, characterFilter: "character", waitForReplyPoll: {}, onSessionExpired: {})
        await store.load()
        let observation = Task { await store.observeMemory(momentId: "a") }
        await gate.waitForRequest()
        await store.retryMemorySync(momentId: "a")
        await gate.finish(try memoryResponse("failed"))
        await observation.value
        XCTAssertEqual(store.items.first?.memorySyncStatus, "pending")
    }

    func testMemoryObservationCancelsOnLeavingFeed() async throws {
        let gate = MomentGate<Components.Schemas.MomentResponse>()
        let client = MomentTransport(feeds: [try feed(["a"])], memoryGate: gate)
        let store = MomentsFeedStore(client: client, characterFilter: "character", waitForReplyPoll: {}, onSessionExpired: {})
        await store.load()
        let observation = Task { await store.observeMemory(momentId: "a") }
        await gate.waitForRequest()
        observation.cancel()
        store.cancelPendingRefreshes()
        await gate.finish(try memoryResponse("completed"))
        await observation.value
        XCTAssertEqual(store.items.first?.memorySyncStatus, "unconfirmed")
        XCTAssertNil(store.memoryErrors["a"])
    }

    private func memoryResponse(_ status: String) throws -> Components.Schemas.MomentResponse {
        var response = try feed(["a"]).moments[0]
        response.memorySyncStatus = status
        return response
    }

    func testLateInteractionReadCannotEraseANewerComment() async throws {
        let gate = MomentGate<[Components.Schemas.MomentInteractionResponse]>()
        let client = MomentTransport(feeds: [try feed(["a"])], interactionGate: gate, comment: try interaction("new", moment: "a"))
        let store = MomentsFeedStore(client: client, characterFilter: "character", onSessionExpired: {})
        await store.load()
        let refresh = Task { await store.refreshInteractions(momentId: "a") }
        await gate.waitForRequest()
        let submitted = await store.submitComment(momentId: "a", content: "新评论", profileId: "profile", idempotencyKey: "comment-a")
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

    func testStalePaginationDoesNotClearNewerPaginationIsLoadingMore() async throws {
        let firstPageGate = MomentGate<Components.Schemas.MomentFeedResponse>()
        let secondPageGate = MomentGate<Components.Schemas.MomentFeedResponse>()
        let client = MomentTransport(
            feeds: [try feed(["a"], cursor: "c1"), try feed(["b"], cursor: "c2")],
            pageGates: [firstPageGate, secondPageGate]
        )
        let store = MomentsFeedStore(client: client, characterFilter: "character", onSessionExpired: {})
        await store.load()

        let stalePaging = Task { await store.loadMoreIfAvailable() }
        await firstPageGate.waitForRequest()
        XCTAssertTrue(store.isLoadingMore)

        // A full reload starts a new generation and clears isLoadingMore for the fresh feed.
        await store.load()
        XCTAssertFalse(store.isLoadingMore)
        XCTAssertEqual(store.items.map(\.id), ["b"])

        // Start a second-generation pagination while the first-generation page is still in flight.
        let freshPaging = Task { await store.loadMoreIfAvailable() }
        await secondPageGate.waitForRequest()
        XCTAssertTrue(store.isLoadingMore)

        // When the stale generation-1 pagination finishes, it MUST NOT clobber generation-2's isLoadingMore.
        await firstPageGate.finish(try feed(["stale-page"]))
        await stalePaging.value
        XCTAssertTrue(store.isLoadingMore, "Stale pagination completion must not clear isLoadingMore of a newer generation")
        XCTAssertEqual(store.items.map(\.id), ["b"])

        // Completing generation-2 pagination clears isLoadingMore and appends generation-2 items.
        await secondPageGate.finish(try feed(["b2"]))
        await freshPaging.value
        XCTAssertFalse(store.isLoadingMore)
        XCTAssertEqual(store.items.map(\.id), ["b", "b2"])
    }

    func testCancelPendingRefreshesResetsIsLoadingMore() async throws {
        let gate = MomentGate<Components.Schemas.MomentFeedResponse>()
        let client = MomentTransport(feeds: [try feed(["a"], cursor: "c1")], pageGate: gate)
        let store = MomentsFeedStore(client: client, characterFilter: "character", onSessionExpired: {})
        await store.load()

        let paging = Task { await store.loadMoreIfAvailable() }
        await gate.waitForRequest()
        XCTAssertTrue(store.isLoadingMore)

        store.cancelPendingRefreshes()
        XCTAssertFalse(store.isLoadingMore)

        await gate.finish(try feed(["stale"]))
        await paging.value
        XCTAssertFalse(store.isLoadingMore)
        XCTAssertEqual(store.items.map(\.id), ["a"])
    }

    func testDeepLinkCharacterFilterForwardsCharacterIdAndLoadsRosterWhenUnpreloaded() async throws {
        let targetCharacterId = "66666666-7777-8888-9999-aaaaaaaaaaaa"
        let client = MomentTransport(feeds: [try feed(["m1"])])
        let store = MomentsFeedStore(
            client: client,
            characterFilter: targetCharacterId,
            loadsCharacterRoster: true,
            onSessionExpired: {}
        )
        await store.load()

        XCTAssertEqual(store.phase, .loaded)
        XCTAssertEqual(store.characterFilter, targetCharacterId)
        let requestedIds = await client.requestedCharacterIds
        XCTAssertEqual(requestedIds, [targetCharacterId])
        let rosterCalls = await client.characterListCalls
        XCTAssertEqual(rosterCalls, 1)
    }

    func testSelectPartnerFilterReloadsWithSelectedCharacter() async throws {
        let client = MomentTransport(feeds: [try feed(["m1"]), try feed(["m2"]), try feed(["m1"])])
        let store = MomentsFeedStore(client: client, characterFilter: nil, loadsCharacterRoster: false, onSessionExpired: {})
        await store.load()
        await store.selectPartnerFilter("char-b")
        XCTAssertEqual(store.activeCharacterFilter, "char-b")
        await store.selectPartnerFilter(nil)
        XCTAssertNil(store.activeCharacterFilter)
        let requestedIds = await client.requestedCharacterIds
        XCTAssertEqual(requestedIds, [nil, "char-b", nil])
    }

    func testEnsureHighlightedMomentLoadedPrependsMissingOlderMoment() async throws {
        var older = try feed(["older-moment"]).moments[0]
        older.authorType = "user"
        let client = MomentTransport(
            feeds: [try feed(["page-1"])],
            memoryResponses: [.success(older)]
        )
        let store = MomentsFeedStore(client: client, characterFilter: nil, loadsCharacterRoster: false, onSessionExpired: {})
        await store.load()
        XCTAssertEqual(store.items.map(\.id), ["page-1"])

        await store.ensureHighlightedMomentLoaded(id: "older-moment")
        XCTAssertEqual(store.items.map(\.id), ["older-moment", "page-1"])
        XCTAssertEqual(store.items.first?.authorType, .user)
    }

    func testDeleteMomentAndCommentUpdateStateCleanly() async throws {
        var page = try feed(["m1"])
        page.moments[0].interactions = [
            try interaction("c1", moment: "m1", task: "reply-c1"),
            try interaction("c2", moment: "m1")
        ]
        page.moments[0].commentCount = 2
        let client = MomentTransport(
            feeds: [page],
            taskResponses: [try replyTask("failed")]
        )
        let store = MomentsFeedStore(client: client, characterFilter: "character", waitForReplyPoll: {}, onSessionExpired: {})
        await store.load()
        await store.observeReplies(momentId: "m1")
        XCTAssertNotNil(store.replyTasks["reply-c1"])

        let commentDeleted = await store.deleteComment(momentId: "m1", commentId: "c1")
        XCTAssertTrue(commentDeleted)
        XCTAssertEqual(store.items.first?.comments.map(\.id), ["c2"])
        XCTAssertEqual(store.items.first?.commentCount, 1)
        XCTAssertNil(store.replyTasks["reply-c1"])
        XCTAssertNil(store.replyErrors["reply-c1"])

        let momentDeleted = await store.deleteMoment(id: "m1")
        XCTAssertTrue(momentDeleted)
        XCTAssertTrue(store.items.isEmpty)

        let deletedMoments = await client.deletedMomentIds
        let deletedInteractions = await client.deletedInteractionIds
        XCTAssertEqual(deletedMoments, ["m1"])
        XCTAssertEqual(deletedInteractions, ["m1:c1"])
    }

    func testPrependCreatedMomentRespectsActivePartnerFilter() async throws {
        let client = MomentTransport(feeds: [try feed(["m1"]), try feed(["m2"])])
        let store = MomentsFeedStore(client: client, characterFilter: nil, loadsCharacterRoster: false, onSessionExpired: {})
        await store.load()
        await store.selectPartnerFilter("char-a")

        var otherPartner = try feed(["m-other"]).moments[0]
        otherPartner.characterId = "char-b"
        store.prependCreatedMoment(otherPartner)
        XCTAssertEqual(store.items.map(\.id), ["m2"])

        var samePartner = try feed(["m-mine"]).moments[0]
        samePartner.characterId = "char-a"
        samePartner.authorType = "user"
        store.prependCreatedMoment(samePartner)
        XCTAssertEqual(store.items.map(\.id), ["m-mine", "m2"])
    }

    private func feed(_ ids: [String], cursor: String? = nil) throws -> Components.Schemas.MomentFeedResponse {
        let moments = ids.map { id in
            ["id":id,"character_id":"character","user_id":"user","content":"正文","published_at":"2026-09-06T00:00:00Z",
             "created_at":"2026-09-06T00:00:00Z","trigger_type":"manual","author_type":"character","like_count":0,"comment_count":0,"user_liked":false,"interactions":[],"media":[],"memory_sync_status":"unconfirmed"] as [String:Any]
        }
        var object: [String:Any] = ["moments":moments]
        if let cursor { object["next_cursor"] = cursor }
        return try decode(object)
    }

    private func interaction(_ id: String, moment: String, task: String? = nil) throws -> Components.Schemas.MomentInteractionResponse {
        var object: [String: Any] = ["id":id,"moment_id":moment,"actor_type":id == "reply-result" ? "ai" : "user","user_id":"user","user_profile_id":"profile",
            "interaction_type":"comment","content":"新评论","created_at":"2026-09-06T00:00:00Z"]
        if let task { object["reply_task_id"] = task }
        return try decode(object)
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
    var pageGates: [MomentGate<Components.Schemas.MomentFeedResponse>]
    let comment: Components.Schemas.MomentInteractionResponse?
    private(set) var likeCalls = 0
    private(set) var likeTargets: [Bool] = []
    private var taskResponses: [Components.Schemas.SocialGenerationTask]
    private let finalInteractions: [Components.Schemas.MomentInteractionResponse]?
    private let retryResponse: Components.Schemas.SocialGenerationTask?
    private let taskGate: MomentGate<Components.Schemas.SocialGenerationTask>?
    private(set) var taskReadCount = 0
    private(set) var interactionReadCount = 0
    private(set) var retriedTaskIds: [String] = []
    private(set) var commentKeys: [String] = []
    private var memoryResponses: [Result<Components.Schemas.MomentResponse, APIError>]
    private let memoryRetry: Result<Components.Schemas.MomentResponse, APIError>?
    private let memoryGate: MomentGate<Components.Schemas.MomentResponse>?
    private(set) var memoryReadCount = 0
    private(set) var memoryRetryIds: [String] = []
    private(set) var requestedCharacterIds: [String?] = []
    private(set) var characterListCalls = 0
    private(set) var deletedMomentIds: [String] = []
    private(set) var deletedInteractionIds: [String] = []

    init(feeds: [Components.Schemas.MomentFeedResponse], likeGate: MomentGate<Bool>? = nil,
         commentGate: MomentGate<Components.Schemas.MomentInteractionResponse>? = nil,
         interactionGate: MomentGate<[Components.Schemas.MomentInteractionResponse]>? = nil,
         pageGate: MomentGate<Components.Schemas.MomentFeedResponse>? = nil,
         pageGates: [MomentGate<Components.Schemas.MomentFeedResponse>] = [],
         comment: Components.Schemas.MomentInteractionResponse? = nil,
         taskResponses: [Components.Schemas.SocialGenerationTask] = [],
         finalInteractions: [Components.Schemas.MomentInteractionResponse]? = nil,
         retryResponse: Components.Schemas.SocialGenerationTask? = nil,
         taskGate: MomentGate<Components.Schemas.SocialGenerationTask>? = nil,
         memoryResponses: [Result<Components.Schemas.MomentResponse, APIError>] = [],
         memoryRetry: Result<Components.Schemas.MomentResponse, APIError>? = nil,
         memoryGate: MomentGate<Components.Schemas.MomentResponse>? = nil) {
        self.feeds = feeds; self.likeGate = likeGate; self.commentGate = commentGate
        self.interactionGate = interactionGate; self.pageGate = pageGate; self.pageGates = pageGates; self.comment = comment
        self.taskResponses = taskResponses; self.finalInteractions = finalInteractions
        self.retryResponse = retryResponse; self.taskGate = taskGate
        self.memoryResponses = memoryResponses; self.memoryRetry = memoryRetry; self.memoryGate = memoryGate
    }
    func momentsFeed(characterId: String?, cursor: String?, limit: Int64?) async throws -> Components.Schemas.MomentFeedResponse {
        requestedCharacterIds.append(characterId)
        if cursor != nil {
            if !pageGates.isEmpty {
                let gate = pageGates.removeFirst()
                return await gate.call()
            }
            if let pageGate { return await pageGate.call() }
        }
        return feeds.removeFirst()
    }
    func listCharacters() async throws -> [Components.Schemas.CharacterResponse] {
        characterListCalls += 1
        return []
    }
    func moment(id: String) async throws -> Components.Schemas.MomentResponse {
        memoryReadCount += 1
        if !memoryResponses.isEmpty { return try memoryResponses.removeFirst().get() }
        if let memoryGate { return await memoryGate.call() }
        throw URLError(.unsupportedURL)
    }
    func retryMomentMemorySync(momentId: String) async throws -> Components.Schemas.MomentResponse {
        memoryRetryIds.append(momentId)
        return try memoryRetry!.get()
    }
    func socialTask(id: String) async throws -> Components.Schemas.SocialGenerationTask {
        taskReadCount += 1
        if !taskResponses.isEmpty { return taskResponses.removeFirst() }
        if let taskGate { return await taskGate.call() }
        throw URLError(.unsupportedURL)
    }
    func retrySocialTask(id: String) async throws -> Components.Schemas.SocialGenerationTask {
        retriedTaskIds.append(id)
        return retryResponse!
    }
    func setMomentLike(momentId: String, liked: Bool) async throws -> Bool {
        likeCalls += 1
        likeTargets.append(liked)
        return await likeGate!.call()
    }
    func commentOnMoment(momentId: String, content: String, userProfileId: String, idempotencyKey: String) async throws -> Components.Schemas.MomentInteractionResponse {
        commentKeys.append(idempotencyKey)
        if let commentGate { return await commentGate.call() }
        return comment!
    }
    func listMomentInteractions(momentId: String) async throws -> [Components.Schemas.MomentInteractionResponse] {
        interactionReadCount += 1
        if let finalInteractions { return finalInteractions }
        return await interactionGate!.call()
    }
    func deleteMoment(momentId: String) async throws {
        deletedMomentIds.append(momentId)
    }
    func deleteMomentInteraction(momentId: String, interactionId: String) async throws {
        deletedInteractionIds.append("\(momentId):\(interactionId)")
    }
}
