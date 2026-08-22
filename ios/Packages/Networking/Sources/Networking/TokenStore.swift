import Foundation
@preconcurrency import KeychainAccess

/// 一对 token。access token 只在内存,refresh token 落 Keychain。
public struct TokenPair: Sendable, Equatable {
    public var accessToken: String
    public var refreshToken: String

    public init(accessToken: String, refreshToken: String) {
        self.accessToken = accessToken
        self.refreshToken = refreshToken
    }
}

/// refresh token 的持久化抽象,便于测试替换。
public protocol RefreshTokenStorage: Sendable {
    func load() throws -> String?
    func save(_ token: String?) throws
}

/// 生产实现:Keychain(service 与 bundle id 对齐)。
public struct KeychainRefreshTokenStorage: RefreshTokenStorage {
    private let keychain: Keychain
    private let key = "refresh_token"

    public init(service: String = "com.blackbox.app") {
        self.keychain = Keychain(service: service)
    }

    public func load() throws -> String? {
        try keychain.get(key)
    }

    public func save(_ token: String?) throws {
        if let token {
            try keychain.set(token, key: key)
        } else {
            try keychain.remove(key)
        }
    }
}

/// 纯内存实现,供测试与 CLI 场景使用(macOS 上无 entitlements 的
/// xctest runner 访问 Keychain 不稳定,集成测试默认用它)。
public final class InMemoryRefreshTokenStorage: RefreshTokenStorage, @unchecked Sendable {
    private var token: String?
    public init() {}
    public func load() throws -> String? { token }
    public func save(_ token: String?) throws { self.token = token }
}

/// token 存取入口。access token 只存内存;refresh token 经 storage 持久化。
public actor TokenStore {
    private var accessToken: String?
    private let storage: any RefreshTokenStorage

    public init(storage: any RefreshTokenStorage = KeychainRefreshTokenStorage()) {
        self.storage = storage
    }

    public var currentAccessToken: String? { accessToken }

    public func currentRefreshToken() -> String? {
        try? storage.load()
    }

    public var hasTokens: Bool {
        accessToken != nil && currentRefreshToken() != nil
    }

    public func setTokens(_ pair: TokenPair) throws {
        try storage.save(pair.refreshToken)
        accessToken = pair.accessToken
    }

    public func clear() {
        try? storage.save(nil)
        accessToken = nil
    }

    /// 调试/测试用:把 access token 换成一个必定过期的值,
    /// 下一次请求应触发 401 -> 自动 refresh 链路。
    public func invalidateAccessTokenForTesting() {
        accessToken = "invalidated.\(UUID().uuidString)"
    }
}
