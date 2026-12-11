import Foundation
@preconcurrency import KeychainAccess

/// 一对 token。access token 只在内存,refresh token 落 Keychain。
public struct TokenPair: Sendable, Equatable {
    public let accessToken: String
    public let refreshToken: String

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

/// 同一个安装中的不同服务器分别保存认证凭据。
public struct KeychainRefreshTokenStorage: RefreshTokenStorage {
    private let keychain: Keychain
    private let key: String

    public init(serverURL: URL, service: String = "com.henmie.blackbox") {
        self.keychain = Keychain(service: service)
        self.key = "refresh_token.\(ServerIdentity.storageKey(for: serverURL))"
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
    private let lock = NSLock()
    private var token: String?
    public init() {}
    public func load() throws -> String? {
        lock.lock()
        defer { lock.unlock() }
        return token
    }
    public func save(_ token: String?) throws {
        lock.lock()
        defer { lock.unlock() }
        self.token = token
    }
}

/// token 存取入口。access token 只存内存;refresh token 经 storage 持久化。
public actor TokenStore {
    struct Snapshot: Sendable {
        let accessToken: String?
        let refreshToken: String?
        let generation: UInt64
        let sessionGeneration: UInt64
    }

    private var accessToken: String?
    private let storage: any RefreshTokenStorage
    /// 会话代际:setTokens / clear 都递增。refresh 在飞期间会话被清理或换账号时,
    /// 旧会话的迟到完成不得写回新会话(见 `setTokens(_:ifUnchangedSince:)`)。
    public private(set) var generation: UInt64 = 0
    /// 账号会话的代际；refresh 轮换不改变它，登录和清理才改变。
    public private(set) var sessionGeneration: UInt64 = 0
    private(set) var lastRefreshFailureCode: String?

    public init(storage: any RefreshTokenStorage) {
        self.storage = storage
    }

    public var currentAccessToken: String? { accessToken }

    public func currentRefreshToken() throws -> String? {
        try storage.load()
    }

    public var hasTokens: Bool {
        get throws {
            guard accessToken != nil else { return false }
            return try currentRefreshToken() != nil
        }
    }

    func snapshot() throws -> Snapshot {
        Snapshot(
            accessToken: accessToken,
            refreshToken: try storage.load(),
            generation: generation,
            sessionGeneration: sessionGeneration
        )
    }

    public func setTokens(_ pair: TokenPair) throws {
        try storage.save(pair.refreshToken)
        accessToken = pair.accessToken
        generation &+= 1
        sessionGeneration &+= 1
        lastRefreshFailureCode = nil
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

    /// 同一登录会话内换发新 token（如修改密码后后端签发新会话），不递增 sessionGeneration。
    @discardableResult
    public func rotateTokens(_ pair: TokenPair, ifSessionUnchangedSince sessionGeneration: UInt64) throws -> Bool {
        guard self.sessionGeneration == sessionGeneration else { return false }
        try storage.save(pair.refreshToken)
        accessToken = pair.accessToken
        generation &+= 1
        lastRefreshFailureCode = nil
        return true
    }

    public func clear() throws {
        accessToken = nil
        generation &+= 1
        sessionGeneration &+= 1
        try storage.save(nil)
    }

    /// 旧请求完成后，只允许清理它所属的账号会话。
    @discardableResult
    func clear(ifSessionUnchangedSince sessionGeneration: UInt64, failureCode: String? = nil) throws -> Bool {
        guard self.sessionGeneration == sessionGeneration else { return false }
        try clear()
        lastRefreshFailureCode = failureCode
        return true
    }

    /// 调试/测试用:把 access token 换成一个必定过期的值,
    /// 下一次请求应触发 401 -> 自动 refresh 链路。
    public func invalidateAccessTokenForTesting() {
        accessToken = "invalidated.\(UUID().uuidString)"
    }
}
