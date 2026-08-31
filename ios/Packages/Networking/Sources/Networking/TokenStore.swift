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
    /// 会话代际:setTokens / clear 都递增。refresh 在飞期间会话被清理或换账号时,
    /// 旧会话的迟到完成不得写回新会话(见 `setTokens(_:ifUnchangedSince:)`)。
    public private(set) var generation: UInt64 = 0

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
        generation &+= 1
    }

    /// 仅当代际未变时写回(refresh 开始时的快照)。代际已变 = 期间发生了
    /// 清理 / 重新登录,迟到的新 token 对直接丢弃,返回 false。
    @discardableResult
    public func setTokens(_ pair: TokenPair, ifUnchangedSince generation: UInt64) throws -> Bool {
        guard self.generation == generation else { return false }
        try storage.save(pair.refreshToken)
        accessToken = pair.accessToken
        self.generation &+= 1
        return true
    }

    public func clear() {
        try? storage.save(nil)
        accessToken = nil
        generation &+= 1
    }

    /// 调试/测试用:把 access token 换成一个必定过期的值,
    /// 下一次请求应触发 401 -> 自动 refresh 链路。
    public func invalidateAccessTokenForTesting() {
        accessToken = "invalidated.\(UUID().uuidString)"
    }
}
