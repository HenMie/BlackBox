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
            let allowsInsecureLocalAPI = infoDictionary["ALLOW_INSECURE_LOCAL_API"] as? Bool == true
            guard allowsInsecureLocalAPI, Self.loopbackHosts.contains(host) else {
                throw ConfigurationError.insecureAPIBaseURLNotAllowed
            }
        } else if scheme != "https" {
            throw ConfigurationError.invalidAPIBaseURL(rawValue)
        }

        apiBaseURL = url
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
