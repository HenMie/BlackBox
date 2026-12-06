import Foundation

/// 会话置顶(本地存储,F6 已定"本地先行"):UserDefaults 存 {会话 id: 置顶时间}，按服务器与账号隔离。
/// 置顶层排序按置顶时间倒序(P3)。
@Observable
@MainActor
final class ConversationPinStore {
    private static let legacyKey = "bb.pinnedConversations"

    /// conversationId → pinnedAt
    private(set) var pinnedAt: [String: Date]
    private let defaults: UserDefaults
    private let storageKey: String

    init(scope: String? = nil, defaults: UserDefaults = .standard) {
        self.defaults = defaults
        let key = scope.map { "\(Self.legacyKey).\($0)" } ?? Self.legacyKey
        self.storageKey = key
        let raw = defaults.dictionary(forKey: key) as? [String: TimeInterval]
            ?? (scope == nil ? nil : defaults.dictionary(forKey: Self.legacyKey) as? [String: TimeInterval])
            ?? [:]
        self.pinnedAt = raw.mapValues(Date.init(timeIntervalSince1970:))
    }

    func isPinned(_ conversationId: String) -> Bool {
        pinnedAt[conversationId] != nil
    }

    func toggle(_ conversationId: String) {
        if pinnedAt[conversationId] != nil {
            pinnedAt.removeValue(forKey: conversationId)
        } else {
            pinnedAt[conversationId] = .now
        }
        persist()
    }

    func remove(_ conversationId: String) {
        guard pinnedAt.removeValue(forKey: conversationId) != nil else { return }
        persist()
    }

    private func persist() {
        defaults.set(pinnedAt.mapValues(\.timeIntervalSince1970), forKey: storageKey)
    }
}

/// 已读标记(本地存储):{会话 id: 已读时的 messageCount}，按服务器与账号隔离。
/// 未读数 = messageCount - 已读基线;从未打开的会话不显示未读(没有基线,无法界定)。
@Observable
@MainActor
final class ConversationReadMarkStore {
    private static let legacyKey = "bb.conversationReadMarks"

    private(set) var marks: [String: Int]
    private let defaults: UserDefaults
    private let storageKey: String

    init(scope: String? = nil, defaults: UserDefaults = .standard) {
        self.defaults = defaults
        let key = scope.map { "\(Self.legacyKey).\($0)" } ?? Self.legacyKey
        self.storageKey = key
        self.marks = defaults.dictionary(forKey: key) as? [String: Int]
            ?? (scope == nil ? nil : defaults.dictionary(forKey: Self.legacyKey) as? [String: Int])
            ?? [:]
    }

    func unreadCount(conversationId: String, messageCount: Int) -> Int {
        guard let mark = marks[conversationId] else { return 0 }
        return max(0, messageCount - mark)
    }

    func markRead(conversationId: String, messageCount: Int) {
        marks[conversationId] = messageCount
        defaults.set(marks, forKey: storageKey)
    }

    func remove(_ conversationId: String) {
        guard marks.removeValue(forKey: conversationId) != nil else { return }
        defaults.set(marks, forKey: storageKey)
    }
}
