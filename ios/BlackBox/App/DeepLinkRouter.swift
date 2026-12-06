import Foundation

/// 外部链接（如 Bark 推送通知）唤起黑匣子的目标路由。
/// 支持协议：`blackbox://`
/// - `blackbox://chat/<conversation_uuid>`
/// - `blackbox://diary/<character_uuid>[/<YYYY-MM-DD>]`
/// - `blackbox://moments[?character_id=<uuid>&moment_id=<uuid>]`
/// - `blackbox://settings`
enum BlackBoxDeepLink: Equatable, Hashable, Sendable {
    case chat(conversationId: String)
    case diary(characterId: String, date: String?)
    case moments(characterId: String?, momentId: String?)
    case settings

    /// 对应的主 Tab 落点。
    var targetTab: AppState.MainTab {
        switch self {
        case .chat:
            return .conversations
        case .diary, .moments:
            return .discover
        case .settings:
            return .profile
        }
    }

    /// 严格解析 URL；非法 scheme、缺失必要 UUID 或日期格式错误一律返回 nil，避免异常跳转。
    static func parse(_ url: URL) -> BlackBoxDeepLink? {
        guard let components = URLComponents(url: url, resolvingAgainstBaseURL: false),
              let scheme = components.scheme?.lowercased(),
              scheme == "blackbox",
              let host = components.host?.lowercased() else {
            return nil
        }

        let pathSegments = components.path
            .split(separator: "/")
            .map(String.init)

        switch host {
        case "chat":
            guard pathSegments.count == 1,
                  let conversationId = normalizedUUID(pathSegments[0]) else {
                return nil
            }
            return .chat(conversationId: conversationId)

        case "diary":
            guard (1...2).contains(pathSegments.count),
                  let characterId = normalizedUUID(pathSegments[0]) else {
                return nil
            }
            let date: String?
            if pathSegments.count == 2 {
                guard isValidISODate(pathSegments[1]) else { return nil }
                date = pathSegments[1]
            } else {
                date = nil
            }
            return .diary(characterId: characterId, date: date)

        case "moments":
            guard pathSegments.isEmpty else { return nil }
            let queryItems = components.queryItems ?? []
            var characterId: String?
            var momentId: String?
            for item in queryItems {
                guard let value = item.value, !value.isEmpty else { continue }
                switch item.name {
                case "character_id":
                    guard let normalized = normalizedUUID(value) else { return nil }
                    characterId = normalized
                case "moment_id":
                    guard let normalized = normalizedUUID(value) else { return nil }
                    momentId = normalized
                default:
                    continue
                }
            }
            return .moments(characterId: characterId, momentId: momentId)

        case "settings":
            guard pathSegments.isEmpty else { return nil }
            return .settings

        default:
            return nil
        }
    }

    private static func normalizedUUID(_ raw: String) -> String? {
        guard let uuid = UUID(uuidString: raw.trimmingCharacters(in: .whitespacesAndNewlines)) else {
            return nil
        }
        return uuid.uuidString.lowercased()
    }

    /// 严格校验 `YYYY-MM-DD` 合法公历日期（防止 2026-02-30 等无效日期进入导航状态）。
    static func isValidISODate(_ raw: String) -> Bool {
        let parts = raw.split(separator: "-", omittingEmptySubsequences: false)
        guard parts.count == 3,
              parts[0].count == 4,
              parts[1].count == 2,
              parts[2].count == 2,
              let year = Int(parts[0]),
              let month = Int(parts[1]),
              let day = Int(parts[2]),
              (1900...2100).contains(year),
              (1...12).contains(month),
              (1...31).contains(day) else {
            return false
        }
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = TimeZone(secondsFromGMT: 0) ?? .current
        let components = DateComponents(year: year, month: month, day: day)
        guard let date = calendar.date(from: components) else { return false }
        return calendar.component(.year, from: date) == year
            && calendar.component(.month, from: date) == month
            && calendar.component(.day, from: date) == day
    }

    /// 将合法 `YYYY-MM-DD` 拆解为 `(year, month)`，供日记列表直达月份使用。
    static func yearMonth(from isoDate: String) -> (year: Int, month: Int)? {
        guard isValidISODate(isoDate) else { return nil }
        let parts = isoDate.split(separator: "-")
        guard parts.count == 3,
              let year = Int(parts[0]),
              let month = Int(parts[1]) else {
            return nil
        }
        return (year, month)
    }
}
