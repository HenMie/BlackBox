import Foundation
import Networking

protocol SocialNotificationClient: Sendable {
    func socialNotification(taskId: String) async throws -> Components.Schemas.NotificationDelivery
    func retrySocialNotification(taskId: String) async throws -> Components.Schemas.NotificationDelivery
}

extension BlackBoxClient: SocialNotificationClient {}

@Observable
@MainActor
final class SocialNotificationStore {
    let taskId: String
    private let client: any SocialNotificationClient
    private let onSessionExpired: () -> Void
    private var generation = 0
    private(set) var delivery: Components.Schemas.NotificationDelivery?
    private(set) var isLoaded = false
    private(set) var isRetrying = false
    private(set) var errorMessage: String?
    private(set) var revision = 0

    var isPending: Bool { delivery.map { ["pending", "processing"].contains($0.status) } ?? false }
    var canRetry: Bool { delivery?.status == "failed" && !isRetrying }

    init(taskId: String, client: any SocialNotificationClient, onSessionExpired: @escaping () -> Void) {
        self.taskId = taskId
        self.client = client
        self.onSessionExpired = onSessionExpired
    }

    func refresh() async {
        guard !isRetrying else { return }
        generation += 1
        let expected = generation
        do {
            let current = try await client.socialNotification(taskId: taskId)
            guard expected == generation, !Task.isCancelled else { return }
            try accept(current)
            errorMessage = nil
        } catch APIError.http(let status, _, _, _) where status == 404 {
            guard expected == generation, !Task.isCancelled else { return }
            delivery = nil
            isLoaded = true
            errorMessage = nil
        } catch APIError.unauthenticated {
            if expected == generation, !Task.isCancelled { onSessionExpired() }
        } catch {
            if expected == generation, !Task.isCancelled { errorMessage = "通知状态没刷出来，请重试" }
        }
    }

    func retry() async {
        guard canRetry else { return }
        generation += 1
        let expected = generation
        isRetrying = true
        errorMessage = nil
        defer { isRetrying = false; revision += 1 }
        do {
            let current = try await client.retrySocialNotification(taskId: taskId)
            guard expected == generation else { return }
            try accept(current)
        } catch APIError.unauthenticated {
            if expected == generation { onSessionExpired() }
        } catch {
            if expected == generation { errorMessage = "通知重试状态未确认，稍后刷新看看" }
        }
    }

    func invalidate() { generation += 1 }
    func requestRefresh() { revision += 1 }

    private func accept(_ current: Components.Schemas.NotificationDelivery) throws {
        guard current.taskId == taskId,
              ["disabled", "pending", "processing", "sent", "failed", "uncertain"].contains(current.status) else {
            throw CocoaError(.coderReadCorrupt)
        }
        delivery = current
        isLoaded = true
    }
}
