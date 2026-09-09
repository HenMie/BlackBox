import XCTest
import Networking
@testable import BlackBox

@MainActor
final class SocialNotificationTests: XCTestCase {
    func testPendingToSentAndUnknownCannotRetry() async {
        let client = NotificationTestClient()
        let store = makeStore(client)
        await store.refresh()
        XCTAssertTrue(store.isPending)
        client.delivery.status = "sent"
        await store.refresh()
        XCTAssertFalse(store.isPending)
        XCTAssertFalse(store.canRetry)
        client.delivery.status = "uncertain"
        await store.refresh()
        await store.retry()
        XCTAssertEqual(client.retryIds, [])
        XCTAssertEqual(store.delivery?.status, "uncertain")
    }

    func testFailedRetryKeepsOriginalTaskAndRejectsLateObservation() async {
        let client = NotificationTestClient()
        client.delivery.status = "failed"
        let store = makeStore(client)
        await store.refresh()
        XCTAssertTrue(store.canRetry)
        let old = client.delivery
        client.holdRead = true
        let reading = Task { await store.refresh() }
        while client.readContinuation == nil { await Task.yield() }
        await store.retry()
        XCTAssertEqual(client.retryIds, ["task"])
        XCTAssertEqual(store.delivery?.status, "pending")
        client.readContinuation?.resume(returning: old)
        await reading.value
        XCTAssertEqual(store.delivery?.status, "pending")
    }

    func testReadOutagePreservesKnownStateAndOnly404MeansNoRecord() async {
        let client = NotificationTestClient()
        client.delivery.status = "sent"
        let store = makeStore(client)
        await store.refresh()
        client.readError = URLError(.notConnectedToInternet)
        await store.refresh()
        XCTAssertEqual(store.delivery?.status, "sent")
        XCTAssertNotNil(store.errorMessage)
        client.readError = APIError.http(statusCode: 404, code: nil, message: "not found", retryable: false)
        await store.refresh()
        XCTAssertTrue(store.isLoaded)
        XCTAssertNil(store.delivery)
        XCTAssertNil(store.errorMessage)
    }

    func testRetryResponseLossKeepsFailureAndRefreshRecoversAcceptedRequest() async {
        let client = NotificationTestClient()
        client.delivery.status = "failed"
        let store = makeStore(client)
        await store.refresh()
        client.failRetry = true
        await store.retry()
        XCTAssertEqual(store.delivery?.status, "failed")
        XCTAssertNotNil(store.errorMessage)
        XCTAssertFalse(store.isRetrying)
        await store.refresh()
        XCTAssertEqual(store.delivery?.status, "pending")
        XCTAssertNil(store.errorMessage)
        XCTAssertEqual(client.retryIds, ["task"])
    }

    func testInvalidationDiscardsOldResponseAndMismatchedTaskIsExplicitError() async {
        let client = NotificationTestClient()
        let store = makeStore(client)
        client.holdRead = true
        let reading = Task { await store.refresh() }
        while client.readContinuation == nil { await Task.yield() }
        store.invalidate()
        client.readContinuation?.resume(returning: client.delivery)
        await reading.value
        XCTAssertFalse(store.isLoaded)
        client.holdRead = false
        client.delivery.taskId = "another-task"
        await store.refresh()
        XCTAssertNotNil(store.errorMessage)
        XCTAssertNil(store.delivery)
    }

    private func makeStore(_ client: NotificationTestClient) -> SocialNotificationStore {
        SocialNotificationStore(taskId: "task", client: client, onSessionExpired: {})
    }
}

@MainActor
private final class NotificationTestClient: SocialNotificationClient {
    var delivery = Components.Schemas.NotificationDelivery(attempts: 0, characterId: "character", createdAt: .now,
        id: "delivery", kind: "diary", resultId: "entry", status: "pending", taskId: "task", updatedAt: .now)
    var retryIds: [String] = []
    var readError: Error?
    var failRetry = false
    var holdRead = false
    var readContinuation: CheckedContinuation<Components.Schemas.NotificationDelivery, any Error>?

    func socialNotification(taskId: String) async throws -> Components.Schemas.NotificationDelivery {
        if let readError { throw readError }
        if holdRead { return try await withCheckedThrowingContinuation { readContinuation = $0 } }
        return delivery
    }
    func retrySocialNotification(taskId: String) async throws -> Components.Schemas.NotificationDelivery {
        retryIds.append(taskId)
        delivery.status = "pending"
        if failRetry { throw URLError(.networkConnectionLost) }
        return delivery
    }
}
