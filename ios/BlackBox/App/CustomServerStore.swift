import Foundation

/// DEBUG 自定义服务器地址(真机联调):登录页可改,存 UserDefaults;
/// 改动经 RootView 监听 storageKey 重建 AppState 即时生效。Prod 构建无此入口。
enum CustomServerStore {
    static let storageKey = "bb.customApiBaseURL"

    /// 非法配置必须暴露，避免用户以为连接自定义服务器而实际访问其他服务器。
    static var saved: URL? {
        get throws { try read(defaults: .standard) }
    }

    static func read(defaults: UserDefaults) throws -> URL? {
        guard let raw = defaults.string(forKey: storageKey) else { return nil }
        return try validate(raw)
    }

    /// 生效地址:自定义优先,缺省回退 Info.plist。
    static func effectiveBaseURL(fallback: URL, defaults: UserDefaults = .standard) throws -> URL {
        #if DEBUG
        return try read(defaults: defaults) ?? fallback
        #else
        // Prod 从构建配置读取地址，不消费 Dev 遗留的 UserDefaults。
        return fallback
        #endif
    }

    /// 校验用户输入:https 任意地址;http 仅回环 / 私网(局域网 IP、Tailscale CGNAT、.local)。
    static func validate(_ raw: String) throws -> URL {
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else {
            throw AppConfiguration.ConfigurationError.invalidAPIBaseURL(raw)
        }
        return try AppConfiguration.validatedBaseURL(
            trimmed,
            allowsInsecureLocalAPI: true,
            allowsPrivateNetworkHTTP: true
        )
    }

    static func save(_ url: URL, defaults: UserDefaults = .standard) {
        defaults.set(url.absoluteString, forKey: storageKey)
    }

    static func clear(defaults: UserDefaults = .standard) {
        defaults.removeObject(forKey: storageKey)
    }
}
