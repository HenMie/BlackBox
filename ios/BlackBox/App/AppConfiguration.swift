import Foundation

struct AppConfiguration: Equatable, Sendable {
    enum ConfigurationError: Error, Equatable, LocalizedError {
        case missingAPIBaseURL
        case unresolvedAPIBaseURL(String)
        case invalidAPIBaseURL(String)
        case embeddedCredentialsNotAllowed
        case insecureAPIBaseURLNotAllowed

        var errorDescription: String? {
            switch self {
            case .missingAPIBaseURL:
                "API_BASE_URL is missing"
            case let .unresolvedAPIBaseURL(value):
                "API_BASE_URL contains an unresolved build setting: \(value)"
            case let .invalidAPIBaseURL(value):
                "API_BASE_URL is not an absolute HTTP(S) URL: \(value)"
            case .embeddedCredentialsNotAllowed:
                "API_BASE_URL must not contain embedded credentials"
            case .insecureAPIBaseURLNotAllowed:
                "HTTP API_BASE_URL is allowed only for an explicitly enabled loopback host"
            }
        }
    }

    let apiBaseURL: URL

    init(infoDictionary: [String: Any]) throws {
        guard let value = infoDictionary["API_BASE_URL"] as? String else {
            throw ConfigurationError.missingAPIBaseURL
        }
        let rawValue = value.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !rawValue.isEmpty else {
            throw ConfigurationError.missingAPIBaseURL
        }
        guard !rawValue.contains("$(") else {
            throw ConfigurationError.unresolvedAPIBaseURL(rawValue)
        }
        let allowsInsecureLocalAPI = infoDictionary["ALLOW_INSECURE_LOCAL_API"] as? Bool == true
        // Info.plist 注入的地址不允许私网 HTTP(只有回环);
        // 私网 HTTP 只放行 DEBUG 自定义服务器入口(ServerAddressPolicy)。
        apiBaseURL = try Self.validatedBaseURL(
            rawValue,
            allowsInsecureLocalAPI: allowsInsecureLocalAPI,
            allowsPrivateNetworkHTTP: false
        )
    }

    /// 构建配置里的默认服务器地址。
    ///
    /// 缺失 / 未展开的构建变量 / 非法地址都不抛错,只记下原因:启动分流据此转独立
    /// 设置页(Prod 没有可用默认地址时必须让用户填),绝不静默回退到 localhost。
    struct DefaultEndpoint: Equatable, Sendable {
        /// 可沿用的默认地址;nil = 构建没给出可用地址。
        let url: URL?
        /// Info.plist 的 `ALLOW_INSECURE_LOCAL_API`(用户输入地址的放行范围用)。
        let allowsInsecureLocalAPI: Bool
        /// 无法沿用时的原因。
        let issue: ConfigurationError?
    }

    static func defaultEndpoint(infoDictionary: [String: Any]) -> DefaultEndpoint {
        let allowsInsecureLocalAPI = infoDictionary["ALLOW_INSECURE_LOCAL_API"] as? Bool == true
        do {
            let configuration = try Self(infoDictionary: infoDictionary)
            return DefaultEndpoint(
                url: configuration.apiBaseURL,
                allowsInsecureLocalAPI: allowsInsecureLocalAPI,
                issue: nil
            )
        } catch let error as ConfigurationError {
            return DefaultEndpoint(url: nil, allowsInsecureLocalAPI: allowsInsecureLocalAPI, issue: error)
        } catch {
            return DefaultEndpoint(url: nil, allowsInsecureLocalAPI: allowsInsecureLocalAPI, issue: .missingAPIBaseURL)
        }
    }

    static func defaultEndpoint(bundle: Bundle = .main) -> DefaultEndpoint {
        defaultEndpoint(infoDictionary: bundle.infoDictionary ?? [:])
    }

    /// Info.plist 是否显式允许本地(回环)HTTP 地址。
    static func allowsInsecureLocalAPI(bundle: Bundle = .main) -> Bool {
        bundle.infoDictionary?["ALLOW_INSECURE_LOCAL_API"] as? Bool == true
    }

    /// 校验一个 API 地址:绝对 http(s)、无嵌入凭据/query/fragment;
    /// http 仅当显式允许时可用于回环地址,`allowsPrivateNetworkHTTP` 另放行私网地址
    /// (仅 DEBUG 自定义服务器入口使用,Info.plist 注入不允许)。
    static func validatedBaseURL(
        _ rawValue: String,
        allowsInsecureLocalAPI: Bool,
        allowsPrivateNetworkHTTP: Bool
    ) throws -> URL {
        guard
            let components = URLComponents(string: rawValue),
            let scheme = components.scheme?.lowercased(),
            let host = components.host?.lowercased(),
            !host.isEmpty,
            components.query == nil,
            components.fragment == nil,
            let url = components.url,
            url.host != nil
        else {
            throw ConfigurationError.invalidAPIBaseURL(rawValue)
        }
        guard components.user == nil, components.password == nil else {
            throw ConfigurationError.embeddedCredentialsNotAllowed
        }

        if scheme == "http" {
            let isAllowedHost = Self.loopbackHosts.contains(host)
                || (allowsPrivateNetworkHTTP && Self.isPrivateNetworkHost(host))
            guard allowsInsecureLocalAPI, isAllowedHost else {
                throw ConfigurationError.insecureAPIBaseURLNotAllowed
            }
        } else if scheme != "https" {
            throw ConfigurationError.invalidAPIBaseURL(rawValue)
        }
        return url
    }

    /// 私网地址判定(DEBUG 自定义服务器入口用):
    /// RFC1918 + Tailscale CGNAT(100.64.0.0/10)+ .local 域名。
    static func isPrivateNetworkHost(_ host: String) -> Bool {
        if host.hasSuffix(".local") { return true }
        let labels = host.split(separator: ".", omittingEmptySubsequences: false)
        guard labels.count == 4,
              labels.allSatisfy({ !$0.isEmpty && $0.allSatisfy(\.isASCII) && $0.allSatisfy(\.isNumber) }) else {
            return false
        }
        let parts = labels.compactMap { Int($0) }
        guard parts.count == 4, parts.allSatisfy({ (0 ... 255).contains($0) }) else { return false }
        if parts[0] == 10 { return true }
        if parts[0] == 192, parts[1] == 168 { return true }
        if parts[0] == 172, (16 ... 31).contains(parts[1]) { return true }
        // Tailscale CGNAT 段(100.64.0.0/10)。
        if parts[0] == 100, (64 ... 127).contains(parts[1]) { return true }
        return false
    }

    static func load(bundle: Bundle = .main) throws -> Self {
        try Self(infoDictionary: bundle.infoDictionary ?? [:])
    }

    static func required(bundle: Bundle = .main) -> Self {
        do {
            return try load(bundle: bundle)
        } catch {
            preconditionFailure("Invalid BlackBox app configuration: \(error.localizedDescription)")
        }
    }

    private static let loopbackHosts: Set<String> = ["localhost", "127.0.0.1", "::1"]
}
