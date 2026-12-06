import Foundation

/// 服务器地址的用户选择(Prod 首次启动必须确认;Dev 直接沿用构建地址)。
///
/// 存储按构建车道分键:IOS-05 要求 Dev 联调写下的地址与凭据不能被 Prod 构建继承
/// (Dev / Prod 共用 bundle id 与 UserDefaults 容器),因此 Dev 沿用历史键
/// `bb.customApiBaseURL`,`bb.serverEndpointURL` / `bb.serverSetupCompleted` 只属于
/// Prod。地址一变,RootView 会重建 AppState(client 指向新地址),refresh token
/// (Keychain)与 SwiftData 缓存按 `ServerIdentity` 隔离到对应服务器。
enum ServerEndpointStore {
    /// 构建车道:Dev 配置带 DEBUG,Prod 配置为 release。
    enum Lane: Equatable, Sendable {
        case debug
        case production

        /// 显式保存的服务器地址(空 / 不存在 = 沿用构建配置默认地址)。
        var savedURLKey: String {
            switch self {
            case .debug: "bb.customApiBaseURL"
            case .production: "bb.serverEndpointURL"
            }
        }

        /// 是否已在独立设置页确认过服务器地址(Prod 首次启动必须确认)。
        var setupCompletionKey: String {
            switch self {
            case .debug: "bb.customServerSetupCompleted"
            case .production: "bb.serverSetupCompleted"
            }
        }
    }

    static var lane: Lane {
        #if DEBUG
        .debug
        #else
        .production
        #endif
    }

    /// 已保存地址的分类:非法值必须显式暴露,不能静默回退到其他地址(IOS-07)。
    enum SavedEndpoint: Equatable, Sendable {
        /// 没有显式保存(沿用构建配置默认地址)。
        case none
        /// 已保存且通过校验。
        case valid(URL)
        /// 已保存但非法:保留原文与原因,由启动分流转错误页 / 重新设置页。
        case invalid(raw: String, error: AppConfiguration.ConfigurationError)
    }

    /// 分类持久化里的原始值(纯函数,RootView 直接把 @AppStorage 的值交进来)。
    static func classify(rawValue: String?, policy: ServerAddressPolicy) -> SavedEndpoint {
        guard let rawValue else { return .none }
        let trimmed = rawValue.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return .none }
        do {
            return .valid(try validate(trimmed, policy: policy))
        } catch let error as AppConfiguration.ConfigurationError {
            return .invalid(raw: trimmed, error: error)
        } catch {
            return .invalid(raw: trimmed, error: .invalidAPIBaseURL(trimmed))
        }
    }

    static func savedEndpoint(
        policy: ServerAddressPolicy,
        lane: Lane = ServerEndpointStore.lane,
        defaults: UserDefaults = .standard
    ) -> SavedEndpoint {
        classify(rawValue: defaults.string(forKey: lane.savedURLKey), policy: policy)
    }

    /// 将用户手工输入的裸域名（如 `bb.example.com`）自动补齐 `https://`；
    /// 已带协议、空白、纯非域名字符串或含凭据时保持原样交由校验器给出准确提示。
    static func normalizeUserInput(_ raw: String) -> String {
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty,
              !trimmed.contains("://"),
              !trimmed.contains("@"),
              !trimmed.contains(where: \.isWhitespace) else {
            return trimmed
        }
        let hostPart = trimmed.split(separator: "/", maxSplits: 1).first.map(String.init) ?? trimmed
        let hostOnly = hostPart.split(separator: ":", maxSplits: 1).first.map(String.init) ?? hostPart
        guard hostOnly.contains(".") else { return trimmed }
        return "https://\(trimmed)"
    }

    /// 校验用户输入。放行范围交给共享校验器(`AppConfiguration.validatedBaseURL`),
    /// 这里只决定车道范围:https 任意地址;http 仅回环且需显式允许;私网 HTTP 仅 Dev。
    static func validate(_ raw: String, policy: ServerAddressPolicy) throws -> URL {
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else {
            throw AppConfiguration.ConfigurationError.invalidAPIBaseURL(raw)
        }
        return try AppConfiguration.validatedBaseURL(
            trimmed,
            allowsInsecureLocalAPI: policy.allowsInsecureLocalAPI,
            allowsPrivateNetworkHTTP: policy.allowsPrivateNetworkHTTP
        )
    }

    static func save(_ url: URL, lane: Lane = ServerEndpointStore.lane, defaults: UserDefaults = .standard) {
        defaults.set(url.absoluteString, forKey: lane.savedURLKey)
    }

    /// 恢复默认地址(或放弃非法值):只清显式地址,保留「已确认服务器」标记。
    static func clearSavedURL(lane: Lane = ServerEndpointStore.lane, defaults: UserDefaults = .standard) {
        defaults.removeObject(forKey: lane.savedURLKey)
    }

    static func hasCompletedSetup(lane: Lane = ServerEndpointStore.lane, defaults: UserDefaults = .standard) -> Bool {
        defaults.bool(forKey: lane.setupCompletionKey)
    }

    /// 用户确认过服务器地址(Prod 首次启动确认后才创建 AppState 显示登录页)。
    static func markSetupCompleted(lane: Lane = ServerEndpointStore.lane, defaults: UserDefaults = .standard) {
        defaults.set(true, forKey: lane.setupCompletionKey)
    }

    /// 重新设置服务器:清掉显式地址与确认标记,下次分流回到独立设置页。
    static func resetSetup(lane: Lane = ServerEndpointStore.lane, defaults: UserDefaults = .standard) {
        defaults.removeObject(forKey: lane.savedURLKey)
        defaults.removeObject(forKey: lane.setupCompletionKey)
    }
}

/// 用户可输入的服务器地址范围。
///
/// - Dev:https 任意;http 回环 / 私网(局域网 IP、Tailscale CGNAT、`.local`),
///   用于真机联调。
/// - Prod:https 任意;http 仅在构建显式打开 `ALLOW_INSECURE_LOCAL_API` 时允许
///   回环地址(Info-Prod.plist 为 false,且没有 ATS 豁免,所以 Prod 实际只接受
///   https)。用户输入不继承 Dev 的私网放行,避免把 Prod 凭据发到明文内网地址。
struct ServerAddressPolicy: Equatable, Sendable {
    var lane: ServerEndpointStore.Lane
    /// Info.plist 的 `ALLOW_INSECURE_LOCAL_API`。
    var plistAllowsInsecureLocalAPI: Bool

    static var current: Self {
        Self(
            lane: ServerEndpointStore.lane,
            plistAllowsInsecureLocalAPI: AppConfiguration.allowsInsecureLocalAPI()
        )
    }

    var allowsInsecureLocalAPI: Bool {
        lane == .debug || plistAllowsInsecureLocalAPI
    }

    var allowsPrivateNetworkHTTP: Bool {
        lane == .debug
    }

    /// 输入框下方的范围说明(与校验规则同源,避免文案与行为不一致)。
    var addressHint: String {
        if allowsPrivateNetworkHTTP {
            return "支持 https:// 地址；开发联调时也支持局域网或本机 http:// 地址。"
        }
        return "支持 https:// 加密地址，直接填写域名也会自动补全。"
    }
}

/// 服务器地址的面向用户文案(设置页、弹层与错误页共用;说明问题与恢复方式)。
enum ServerAddressCopy {
    static func validationMessage(
        for error: AppConfiguration.ConfigurationError,
        policy: ServerAddressPolicy
    ) -> String {
        switch error {
        case .invalidAPIBaseURL:
            return "地址格式不对，请填写完整的服务器域名或网址（例如 https://example.com）"
        case .unresolvedAPIBaseURL:
            return "默认服务器地址无效，请手动填写你的服务器地址"
        case .missingAPIBaseURL:
            return "请先填写服务器地址"
        case .embeddedCredentialsNotAllowed:
            return "服务器地址不能包含账号或密码"
        case .insecureAPIBaseURLNotAllowed:
            return policy.allowsPrivateNetworkHTTP
                ? "普通网址请使用 https://，http:// 仅支持本机或局域网调试地址"
                : "为保护账号与聊天隐私，仅支持 https:// 开头的加密地址"
        }
    }

    /// 尚未配置默认地址时的说明(独立设置页顶部)。
    static func missingDefaultNotice(for error: AppConfiguration.ConfigurationError) -> String {
        switch error {
        case .missingAPIBaseURL:
            return "请填写你的黑匣子服务器地址以开始使用。"
        default:
            return "默认服务器地址不可用，请手动填写你要连接的地址。"
        }
    }

    /// 上次保存的地址非法时的说明(独立设置页顶部);原因单独一行展示。
    static func invalidSavedNotice(raw: String) -> String {
        "上次保存的服务器地址无法使用：\(raw)"
    }
}
