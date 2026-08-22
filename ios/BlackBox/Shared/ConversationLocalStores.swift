import Foundation

/// 会话置顶(本地存储,F6 已定"本地先行"):UserDefaults 存 {会话 id: 置顶时间}。
/// 置顶层排序按置顶时间倒序(P3)。
@Observable
@MainActor
final class ConversationPinStore {
    private static let key = "bb.pinnedConversations"

    /// conversationId → pinnedAt
    private(set) var pinnedAt: [String: Date]

    init(defaults: UserDefaults = .standard) {
        self.defaults = defaults
        let raw = defaults.dictionary(forKey: Self.key) as? [String: TimeInterval] ?? [:]
        self.pinnedAt = raw.mapValues(Date.init(timeIntervalSince1970:))
    }

    private let defaults: UserDefaults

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
        defaults.set(pinnedAt.mapValues(\.timeIntervalSince1970), forKey: Self.key)
    }
}

/// 已读标记(本地存储):{会话 id: 已读时的 messageCount}。
/// 未读数 = messageCount - 已读基线;从未打开的会话不显示未读(没有基线,无法界定)。
/// 后端无已读接口,这是 P3"未读=圆点+数字"的一期本地近似。
@Observable
@MainActor
final class ConversationReadMarkStore {
    private static let key = "bb.conversationReadMarks"

    private(set) var marks: [String: Int]

    init(defaults: UserDefaults = .standard) {
        self.defaults = defaults
        self.marks = defaults.dictionary(forKey: Self.key) as? [String: Int] ?? [:]
    }

    private let defaults: UserDefaults

    func unreadCount(conversationId: String, messageCount: Int) -> Int {
        guard let mark = marks[conversationId] else { return 0 }
        return max(0, messageCount - mark)
    }

    func markRead(conversationId: String, messageCount: Int) {
        marks[conversationId] = messageCount
        defaults.set(marks, forKey: Self.key)
    }

    func remove(_ conversationId: String) {
        guard marks.removeValue(forKey: conversationId) != nil else { return }
        defaults.set(marks, forKey: Self.key)
    }
}
