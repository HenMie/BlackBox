import Foundation
import SwiftData

/// 按服务器、账号与会话隔离的聊天输入草稿持久化存储。
/// 纯空白草稿会被视为已清空并从 SwiftData 中移除，避免列表误显空 `[草稿]`。
@MainActor
public final class ChatDraftStore {
    private let container: ModelContainer
    public let serverKey: String
    public let ownerUserId: String

    public init(container: ModelContainer, serverKey: String, ownerUserId: String) {
        self.container = container
        self.serverKey = serverKey
        self.ownerUserId = ownerUserId
    }

    public static func draftKey(serverKey: String, ownerUserId: String, conversationId: String) -> String {
        [serverKey, ownerUserId, conversationId]
            .map { Data($0.utf8).base64EncodedString() }
            .joined(separator: ".")
    }

    /// 校验草稿是否有效；纯空白返回 nil（触发删除）。
    public static func normalizedDraft(_ text: String) -> String? {
        text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ? nil : text
    }

    /// 供会话列表 `[草稿]` 摘要使用的单行化裁剪文本。
    public static func previewSnippet(for text: String) -> String? {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return nil }
        return trimmed
            .components(separatedBy: .whitespacesAndNewlines)
            .filter { !$0.isEmpty }
            .joined(separator: " ")
    }

    public func load(conversationId: String) -> String {
        let context = ModelContext(container)
        let key = Self.draftKey(serverKey: serverKey, ownerUserId: ownerUserId, conversationId: conversationId)
        let descriptor = FetchDescriptor<CachedChatDraft>(
            predicate: #Predicate { $0.id == key }
        )
        guard let row = try? context.fetch(descriptor).first,
              row.serverKey == serverKey,
              row.ownerUserId == ownerUserId,
              row.conversationId == conversationId,
              let validText = Self.normalizedDraft(row.text) else {
            return ""
        }
        return validText
    }

    public func loadAll() -> [String: String] {
        let context = ModelContext(container)
        let expectedServer = serverKey
        let expectedOwner = ownerUserId
        let descriptor = FetchDescriptor<CachedChatDraft>(
            predicate: #Predicate { $0.serverKey == expectedServer && $0.ownerUserId == expectedOwner }
        )
        let rows = (try? context.fetch(descriptor)) ?? []
        var result: [String: String] = [:]
        for row in rows {
            if let validText = Self.normalizedDraft(row.text) {
                result[row.conversationId] = validText
            }
        }
        return result
    }

    public func save(text: String, conversationId: String, updatedAt: Date = .now) {
        guard let validText = Self.normalizedDraft(text) else {
            remove(conversationId: conversationId)
            return
        }
        let context = ModelContext(container)
        let key = Self.draftKey(serverKey: serverKey, ownerUserId: ownerUserId, conversationId: conversationId)
        let descriptor = FetchDescriptor<CachedChatDraft>(
            predicate: #Predicate { $0.id == key }
        )
        if let existing = try? context.fetch(descriptor).first {
            existing.text = validText
            existing.updatedAt = updatedAt
        } else {
            context.insert(CachedChatDraft(
                id: key,
                serverKey: serverKey,
                ownerUserId: ownerUserId,
                conversationId: conversationId,
                text: validText,
                updatedAt: updatedAt
            ))
        }
        try? context.save()
    }

    public func remove(conversationId: String) {
        let context = ModelContext(container)
        let key = Self.draftKey(serverKey: serverKey, ownerUserId: ownerUserId, conversationId: conversationId)
        let descriptor = FetchDescriptor<CachedChatDraft>(
            predicate: #Predicate { $0.id == key }
        )
        guard let rows = try? context.fetch(descriptor), !rows.isEmpty else { return }
        rows.forEach(context.delete)
        try? context.save()
    }

    public func removeAllForOwner() {
        let context = ModelContext(container)
        let expectedServer = serverKey
        let expectedOwner = ownerUserId
        let descriptor = FetchDescriptor<CachedChatDraft>(
            predicate: #Predicate { $0.serverKey == expectedServer && $0.ownerUserId == expectedOwner }
        )
        guard let rows = try? context.fetch(descriptor), !rows.isEmpty else { return }
        rows.forEach(context.delete)
        try? context.save()
    }
}
