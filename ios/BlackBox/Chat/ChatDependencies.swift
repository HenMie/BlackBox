import Foundation
import SwiftData
import Networking
import Persistence

/// 聊天页实际需要的网络面，避免状态机直接耦合完整 API client。
protocol ChatTransporting: Sendable {
    func listMessages(
        conversationId: String,
        cursor: String?,
        limit: Int32?,
        order: Components.Schemas.MessageHistoryOrder?
    ) async throws -> Components.Schemas.MessageHistoryResponse

    func uploadFile(data: Data, filename: String) async throws -> Components.Schemas.MediaAssetResponse
    func mediaURL(forMediaId id: String) -> URL

    func streamRun(
        conversationId: String,
        parts: [Components.Schemas.MessagePart],
        parentId: String?,
        userMessageId: String,
        assistantMessageId: String,
        idempotencyKey: String,
        onReconnect: (@Sendable (_ attempt: Int, _ maxAttempts: Int) -> Void)?
    ) -> AsyncThrowingStream<RunEvent, any Error>

    func updateBranchHead(conversationId: String, messageId: String?) async throws
    func editMessage(
        conversationId: String,
        messageId: String,
        parts: [Components.Schemas.MessagePart]
    ) async throws -> Components.Schemas.StoredMessageResponse
    func upsertMessage(
        conversationId: String,
        messageId: String,
        parentId: String?,
        parts: [Components.Schemas.MessagePart]
    ) async throws -> Components.Schemas.StoredMessageResponse
    func deleteMessage(conversationId: String, messageId: String) async throws
    @discardableResult
    func deleteMessagesFrom(conversationId: String, messageId: String) async throws -> Int
    @discardableResult
    func cancelRun(conversationId: String, assistantMessageId: String) async throws -> String
    func searchConversationMessages(
        conversationId: String,
        q: String,
        limit: Int32?
    ) async throws -> Components.Schemas.ConversationMessageSearchResponse
    @discardableResult
    func setMessageBookmark(
        conversationId: String,
        messageId: String,
        bookmarked: Bool
    ) async throws -> Components.Schemas.StoredMessageResponse
    func listBookmarkedMessages(
        conversationId: String,
        limit: Int32?
    ) async throws -> Components.Schemas.ConversationBookmarksResponse
}

/// 生产 transport：只把 ChatStore 所需调用转发给既有 BlackBoxClient。
struct BlackBoxChatTransport: ChatTransporting {
    let client: BlackBoxClient

    func listMessages(
        conversationId: String,
        cursor: String?,
        limit: Int32?,
        order: Components.Schemas.MessageHistoryOrder?
    ) async throws -> Components.Schemas.MessageHistoryResponse {
        try await client.listMessages(
            conversationId: conversationId,
            cursor: cursor,
            limit: limit,
            order: order
        )
    }

    func uploadFile(data: Data, filename: String) async throws -> Components.Schemas.MediaAssetResponse {
        try await client.uploadFile(data: data, filename: filename)
    }

    func mediaURL(forMediaId id: String) -> URL {
        client.mediaURL(forMediaId: id)
    }

    func streamRun(
        conversationId: String,
        parts: [Components.Schemas.MessagePart],
        parentId: String?,
        userMessageId: String,
        assistantMessageId: String,
        idempotencyKey: String,
        onReconnect: (@Sendable (_ attempt: Int, _ maxAttempts: Int) -> Void)?
    ) -> AsyncThrowingStream<RunEvent, any Error> {
        client.streamRun(
            conversationId: conversationId,
            parts: parts,
            parentId: parentId,
            userMessageId: userMessageId,
            assistantMessageId: assistantMessageId,
            idempotencyKey: idempotencyKey,
            onReconnect: onReconnect
        )
    }

    func updateBranchHead(conversationId: String, messageId: String?) async throws {
        try await client.updateBranchHead(conversationId: conversationId, messageId: messageId)
    }

    func editMessage(
        conversationId: String,
        messageId: String,
        parts: [Components.Schemas.MessagePart]
    ) async throws -> Components.Schemas.StoredMessageResponse {
        try await client.editMessage(conversationId: conversationId, messageId: messageId, parts: parts)
    }

    func upsertMessage(
        conversationId: String,
        messageId: String,
        parentId: String?,
        parts: [Components.Schemas.MessagePart]
    ) async throws -> Components.Schemas.StoredMessageResponse {
        try await client.upsertMessage(
            conversationId: conversationId,
            messageId: messageId,
            parentId: parentId,
            parts: parts
        )
    }

    func deleteMessage(conversationId: String, messageId: String) async throws {
        try await client.deleteMessage(conversationId: conversationId, messageId: messageId)
    }

    @discardableResult
    func deleteMessagesFrom(conversationId: String, messageId: String) async throws -> Int {
        try await client.deleteMessagesFrom(conversationId: conversationId, messageId: messageId)
    }

    @discardableResult
    func cancelRun(conversationId: String, assistantMessageId: String) async throws -> String {
        try await client.cancelRun(conversationId: conversationId, assistantMessageId: assistantMessageId)
    }

    func searchConversationMessages(
        conversationId: String,
        q: String,
        limit: Int32?
    ) async throws -> Components.Schemas.ConversationMessageSearchResponse {
        try await client.searchConversationMessages(conversationId: conversationId, q: q, limit: limit)
    }

    @discardableResult
    func setMessageBookmark(
        conversationId: String,
        messageId: String,
        bookmarked: Bool
    ) async throws -> Components.Schemas.StoredMessageResponse {
        try await client.setMessageBookmark(conversationId: conversationId, messageId: messageId, bookmarked: bookmarked)
    }

    func listBookmarkedMessages(
        conversationId: String,
        limit: Int32?
    ) async throws -> Components.Schemas.ConversationBookmarksResponse {
        try await client.listBookmarkedMessages(conversationId: conversationId, limit: limit)
    }
}

/// 本地历史缓存接口。缓存写入失败不影响服务端权威历史，静默降级。
@MainActor
protocol ChatMessageCaching {
    func loadMessages(conversationId: String) throws -> [CachedMessageLike]
    func replaceMessages(
        _ responses: [Components.Schemas.StoredMessageResponse],
        conversationId: String
    ) throws
}

@MainActor
final class SwiftDataChatMessageCache: ChatMessageCaching {
    private let container: ModelContainer

    init(container: ModelContainer) {
        self.container = container
    }

    func loadMessages(conversationId: String) throws -> [CachedMessageLike] {
        let context = ModelContext(container)
        let id = conversationId
        let descriptor = FetchDescriptor<CachedMessage>(
            predicate: #Predicate { $0.conversationId == id }
        )
        return try context.fetch(descriptor).map { cached in
            let response = try cached.responseJSON.map {
                try JSONDecoder().decode(Components.Schemas.StoredMessageResponse.self, from: Data($0.utf8))
            }
            return CachedMessageLike(
                id: cached.id, parentId: cached.parentId, role: cached.role,
                text: cached.textContent, createdAt: cached.createdAt,
                status: cached.status, response: response
            )
        }
    }

    func replaceMessages(
        _ responses: [Components.Schemas.StoredMessageResponse],
        conversationId: String
    ) throws {
        let context = ModelContext(container)
        let id = conversationId
        let descriptor = FetchDescriptor<CachedMessage>(
            predicate: #Predicate { $0.conversationId == id }
        )
        try context.fetch(descriptor).forEach(context.delete)
        for response in responses {
            let cached = CachedMessage(
                id: response.id,
                conversationId: response.conversationId,
                parentId: response.parentId,
                role: response.role,
                status: response.status,
                formatVersion: Int(response.formatVersion),
                textContent: response.textContent,
                metadataJSON: String(decoding: try JSONEncoder().encode(response.metadata), as: UTF8.self),
                createdAt: response.createdAt,
                updatedAt: response.updatedAt
            )
            cached.responseJSON = String(decoding: try JSONEncoder().encode(response), as: UTF8.self)
            context.insert(cached)
        }
        try context.save()
    }
}

enum PendingRunState: String, Equatable, Sendable {
    case pending
    case recovering
    case failed
    case needsManualRetry
    case needsLogin
    case modelError
}

/// 可跨进程恢复的 run 请求意图。`parts` 只包含服务器可重建的文本和媒体 ID。
struct PendingRunPayload: Equatable, Sendable {
    let ownerUserId: String
    let conversationId: String
    let userMessageId: String
    let assistantMessageId: String
    let idempotencyKey: String
    let parentId: String?
    let parts: [Components.Schemas.MessagePart]
    let state: PendingRunState
    let failureReason: String?
    let createdAt: Date
    let updatedAt: Date
    var progress = ChatRunProgress()

    /// SwiftData 唯一键按账号/会话/用户消息隔离；幂等键仍用于服务端重放。
    var id: String {
        [ownerUserId, conversationId, userMessageId].joined(separator: "|")
    }

    func updating(
        state: PendingRunState,
        failureReason: String? = nil,
        updatedAt: Date = .now
    ) -> PendingRunPayload {
        PendingRunPayload(
            ownerUserId: ownerUserId,
            conversationId: conversationId,
            userMessageId: userMessageId,
            assistantMessageId: assistantMessageId,
            idempotencyKey: idempotencyKey,
            parentId: parentId,
            parts: parts,
            state: state,
            failureReason: failureReason,
            createdAt: createdAt,
            updatedAt: updatedAt,
            progress: progress
        )
    }
}

enum PendingRunPersistenceError: LocalizedError {
    case unavailable
    case invalidStoredState(String)
    case invalidPartsData

    var errorDescription: String? {
        switch self {
        case .unavailable:
            "本机无法保存待恢复的聊天请求"
        case .invalidStoredState:
            "待恢复聊天请求状态无法识别"
        case .invalidPartsData:
            "待恢复聊天请求的媒体数据损坏"
        }
    }
}

@MainActor
protocol PendingRunPersisting {
    func save(_ payload: PendingRunPayload) throws
    func pendingRuns(ownerUserId: String, conversationId: String) throws -> [PendingRunPayload]
    func remove(ownerUserId: String, conversationId: String, userMessageId: String) throws
}

@MainActor
final class SwiftDataPendingRunStore: PendingRunPersisting {
    private let container: ModelContainer
    private let encoder = JSONEncoder()
    private let decoder = JSONDecoder()

    init(container: ModelContainer) {
        self.container = container
    }

    func save(_ payload: PendingRunPayload) throws {
        let context = ModelContext(container)
        let id = payload.id
        let descriptor = FetchDescriptor<PendingRun>(predicate: #Predicate { $0.id == id })
        let partsJSON = try encodedParts(payload.parts)
        let progressJSON = String(decoding: try encoder.encode(payload.progress), as: UTF8.self)
        if let existing = try context.fetch(descriptor).first {
            existing.ownerUserId = payload.ownerUserId
            existing.conversationId = payload.conversationId
            existing.userMessageId = payload.userMessageId
            existing.assistantMessageId = payload.assistantMessageId
            existing.idempotencyKey = payload.idempotencyKey
            existing.parentId = payload.parentId
            existing.partsJSON = partsJSON
            existing.state = payload.state.rawValue
            existing.failureReason = payload.failureReason
            existing.createdAt = payload.createdAt
            existing.updatedAt = payload.updatedAt
            existing.progressJSON = progressJSON
        } else {
            let pending = PendingRun(
                id: payload.id,
                ownerUserId: payload.ownerUserId,
                conversationId: payload.conversationId,
                userMessageId: payload.userMessageId,
                assistantMessageId: payload.assistantMessageId,
                idempotencyKey: payload.idempotencyKey,
                parentId: payload.parentId,
                partsJSON: partsJSON,
                state: payload.state.rawValue,
                failureReason: payload.failureReason,
                createdAt: payload.createdAt,
                updatedAt: payload.updatedAt
            )
            pending.progressJSON = progressJSON
            context.insert(pending)
        }
        try context.save()
    }

    func pendingRuns(ownerUserId: String, conversationId: String) throws -> [PendingRunPayload] {
        let context = ModelContext(container)
        let owner = ownerUserId
        let conversation = conversationId
        let descriptor = FetchDescriptor<PendingRun>(
            predicate: #Predicate {
                $0.ownerUserId == owner && $0.conversationId == conversation
            },
            sortBy: [SortDescriptor(\PendingRun.createdAt)]
        )
        return try context.fetch(descriptor).map(decode)
    }

    func remove(ownerUserId: String, conversationId: String, userMessageId: String) throws {
        let context = ModelContext(container)
        let owner = ownerUserId
        let conversation = conversationId
        let message = userMessageId
        let descriptor = FetchDescriptor<PendingRun>(predicate: #Predicate {
            $0.ownerUserId == owner &&
            $0.conversationId == conversation &&
            $0.userMessageId == message
        })
        for item in try context.fetch(descriptor) {
            context.delete(item)
        }
        try context.save()
    }

    private func encodedParts(_ parts: [Components.Schemas.MessagePart]) throws -> String {
        let data = try encoder.encode(parts)
        guard let value = String(data: data, encoding: .utf8) else {
            throw PendingRunPersistenceError.invalidPartsData
        }
        return value
    }

    private func decode(_ item: PendingRun) throws -> PendingRunPayload {
        guard let state = PendingRunState(rawValue: item.state) else {
            throw PendingRunPersistenceError.invalidStoredState(item.state)
        }
        guard let data = item.partsJSON.data(using: .utf8) else {
            throw PendingRunPersistenceError.invalidPartsData
        }
        return PendingRunPayload(
            ownerUserId: item.ownerUserId,
            conversationId: item.conversationId,
            userMessageId: item.userMessageId,
            assistantMessageId: item.assistantMessageId,
            idempotencyKey: item.idempotencyKey,
            parentId: item.parentId,
            parts: try decoder.decode([Components.Schemas.MessagePart].self, from: data),
            state: state,
            failureReason: item.failureReason,
            createdAt: item.createdAt,
            updatedAt: item.updatedAt,
            progress: try item.progressJSON.map {
                try decoder.decode(ChatRunProgress.self, from: Data($0.utf8))
            } ?? ChatRunProgress()
        )
    }
}

@MainActor
struct UnavailablePendingRunStore: PendingRunPersisting {
    func save(_: PendingRunPayload) throws {
        throw PendingRunPersistenceError.unavailable
    }

    func pendingRuns(ownerUserId _: String, conversationId _: String) throws -> [PendingRunPayload] {
        throw PendingRunPersistenceError.unavailable
    }

    func remove(ownerUserId _: String, conversationId _: String, userMessageId _: String) throws {
        throw PendingRunPersistenceError.unavailable
    }
}
