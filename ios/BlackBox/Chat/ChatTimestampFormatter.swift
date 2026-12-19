import Foundation

/// 聊天消息时间显示格式，与服务端 `auth.rs` `DISPLAY_CHAT_TIMESTAMP_FORMATS` 严格对齐。
enum ChatTimestampFormat: String, CaseIterable, Identifiable, Sendable {
    case timeOnly = "time_only"
    case timeWithDate = "time_with_date"
    case relative = "relative"

    var id: String { rawValue }

    var title: String {
        switch self {
        case .timeOnly: "仅时间"
        case .timeWithDate: "日期与时间"
        case .relative: "相对时间"
        }
    }

    static func from(raw: String?) -> ChatTimestampFormat {
        guard let raw, let matched = ChatTimestampFormat(rawValue: raw) else {
            return .timeOnly
        }
        return matched
    }

    func previewExample(now: Date = .now, timeZone: TimeZone = .current) -> String {
        let sample = now.addingTimeInterval(-5 * 60)
        return ChatTimestampFormatter.string(for: sample, format: self, now: now, timeZone: timeZone)
    }
}

/// 纯函数：按用户所选 `chat_timestamp_format` 与时区格式化聊天时间标。
enum ChatTimestampFormatter {
    static func string(
        for date: Date,
        format: ChatTimestampFormat,
        now: Date = .now,
        timeZone: TimeZone = .current
    ) -> String {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        return string(for: date, format: format, now: now, calendar: calendar)
    }

    static func string(
        for date: Date,
        format: ChatTimestampFormat,
        now: Date = .now,
        calendar: Calendar
    ) -> String {
        let parts = calendar.dateComponents([.year, .month, .day, .hour, .minute], from: date)
        let year = parts.year ?? 0
        let month = parts.month ?? 0
        let day = parts.day ?? 0
        let hour = parts.hour ?? 0
        let minute = parts.minute ?? 0
        let timeText = String(format: "%02d:%02d", hour, minute)
        let sameYear = year == calendar.component(.year, from: now)
        let dateTimeText = sameYear
            ? "\(month)月\(day)日 \(timeText)"
            : String(format: "%04d年%d月%d日 %@", year, month, day, timeText)

        switch format {
        case .timeOnly:
            if calendar.isDate(date, inSameDayAs: now) {
                return timeText
            }
            if sameYear {
                return "\(month)月\(day)日"
            }
            return String(format: "%04d年%d月%d日", year, month, day)

        case .timeWithDate:
            return dateTimeText

        case .relative:
            let elapsed = now.timeIntervalSince(date)
            if elapsed < -60 {
                return calendar.isDate(date, inSameDayAs: now) ? timeText : dateTimeText
            }
            if elapsed < 60 {
                return "刚刚"
            }
            if elapsed < 3600 {
                let minutes = max(1, Int(elapsed / 60))
                return "\(minutes)分钟前"
            }
            if calendar.isDate(date, inSameDayAs: now) {
                let hours = max(1, Int(elapsed / 3600))
                return "\(hours)小时前"
            }
            if let yesterday = calendar.date(byAdding: .day, value: -1, to: now),
               calendar.isDate(date, inSameDayAs: yesterday)
            {
                return "昨天 \(timeText)"
            }
            return dateTimeText
        }
    }
}
