import Foundation
import Networking

/// A1 日记条目(只读;DiaryEntryResponse 自带全文,详情页直接用,无单独详情端点)。
struct DiaryEntrySummary: Identifiable, Equatable, Hashable {
    let id: String
    /// entry_date 原文(YYYY-MM-DD)。
    let date: String
    let content: String
    let createdAt: Date

    init(_ response: Components.Schemas.DiaryEntryResponse) {
        id = response.id
        date = response.entryDate
        content = response.content
        createdAt = response.createdAt
    }

    /// Preview / 测试用。
    init(id: String, date: String, content: String, createdAt: Date = .now) {
        self.id = id
        self.date = date
        self.content = content
        self.createdAt = createdAt
    }

    /// 卡片摘要:剥掉 Markdown 标记噪音(标题/引用/列表前缀),压成纯文本截断。
    var excerpt: String {
        let plain = content
            .split(separator: "\n")
            .map { line -> String in
                var text = line.trimmingCharacters(in: .whitespaces)
                while text.hasPrefix("#") || text.hasPrefix(">") {
                    text = text.dropFirst().trimmingCharacters(in: .whitespaces)
                }
                if text.hasPrefix("- ") || text.hasPrefix("* ") {
                    text = String(text.dropFirst(2))
                }
                return text
            }
            .filter { !$0.isEmpty }
            .joined(separator: " ")
        return String(plain.prefix(140))
    }

    /// 展示用日期("2026年8月20日");解析失败回退原文。
    var displayDate: String {
        guard let parsed = Self.entryDateFormatter.date(from: date) else { return date }
        return parsed.formatted(.dateTime.year().month().day())
    }

    private static let entryDateFormatter: DateFormatter = {
        let formatter = DateFormatter()
        formatter.calendar = Calendar(identifier: .gregorian)
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.dateFormat = "yyyy-MM-dd"
        return formatter
    }()
}

/// A1 日记数据层(只读,openapi-mvp.md §9):日期区间列表,entry_date 降序,
/// 不分页(个人产品单伙伴日记量级小,一次取回;from 用一个足够早的日期)。
/// diary_enabled = false 时不发请求,直接进 loaded 由页面显示"日记已关闭"。
@Observable
@MainActor
final class DiaryStore {
    enum Phase: Equatable {
        case loading
        case loaded
        case failed
    }

    private let client: BlackBoxClient
    private let characterId: String
    private let onSessionExpired: () -> Void

    let diaryEnabled: Bool
    private(set) var phase: Phase = .loading
    private(set) var entries: [DiaryEntrySummary] = []

    init(
        client: BlackBoxClient,
        characterId: String,
        diaryEnabled: Bool,
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.characterId = characterId
        self.diaryEnabled = diaryEnabled
        self.onSessionExpired = onSessionExpired
    }

    func load() async {
        guard diaryEnabled else {
            phase = .loaded
            return
        }
        do {
            let list = try await client.listDiaryEntries(
                characterId: characterId,
                from: "2000-01-01",
                to: Self.todayString()
            )
            entries = list.entries.map(DiaryEntrySummary.init)
            phase = .loaded
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            phase = entries.isEmpty ? .failed : .loaded
        }
    }

    private static func todayString() -> String {
        Date.now.formatted(.iso8601.year().month().day())
    }
}
