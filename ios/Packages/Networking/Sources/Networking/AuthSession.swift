import Foundation

/// refresh 失败的内部载体:HTTP 状态 + 契约稳定错误码
/// (auth_refresh_revoked / auth_refresh_replayed / auth_session_revoked /
/// auth_account_disabled)。只用于日志分类与本地文案映射,不含 token 与响应正文;
/// 对外仍收敛为 APIError.unauthenticated(见 AuthSession)。
struct RefreshFailure: Error, Sendable, Equatable {
    let statusCode: Int
    let code: String?
}

/// 直接走 URLSession 调 /auth/refresh,绕开生成的 client,
/// 避免 AuthMiddleware -> refresh -> AuthMiddleware 的递归。
struct RefreshService: Sendable {
    let baseURL: URL
    let urlSession: URLSession

    struct TokenResponsePayload: Decodable {
        let access_token: String
        let refresh_token: String
    }

    struct ErrorBodyPayload: Decodable {
        let code: String?
        let message: String?
        let retryable: Bool?
    }

    /// 成功返回新 token 对;401 抛 RefreshFailure(AuthSession 记录错误码、
    /// 清空 token 后对外抛 APIError.unauthenticated);其余错误原样上抛。
    /// refresh token 只进请求体,不出现在任何错误描述里。
    func refresh(refreshToken: String) async throws -> TokenPair {
        var request = URLRequest(url: baseURL.appendingPathComponent("api/v1/auth/refresh"))
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try JSONEncoder().encode(["refresh_token": refreshToken])

        let data: Data
        let response: URLResponse
        do {
            (data, response) = try await urlSession.data(for: request)
        } catch {
            throw APIError.transport(error.localizedDescription)
        }
        guard let http = response as? HTTPURLResponse else {
            throw APIError.transport("非 HTTP 响应")
        }
        switch http.statusCode {
        case 200:
            do {
                let payload = try JSONDecoder().decode(TokenResponsePayload.self, from: data)
                return TokenPair(accessToken: payload.access_token, refreshToken: payload.refresh_token)
            } catch {
                throw APIError.decoding("refresh 响应解析失败: \(error.localizedDescription)")
            }
        case 401:
            // 只有认证失败能使会话失效，服务暂时不可用不能等同于吊销。
            let body = try? JSONDecoder().decode(ErrorBodyPayload.self, from: data)
            throw RefreshFailure(statusCode: http.statusCode, code: body?.code)
        default:
            let body = try? JSONDecoder().decode(ErrorBodyPayload.self, from: data)
            throw APIError.http(
                statusCode: http.statusCode,
                code: body?.code,
                message: body?.message ?? "refresh 失败",
                retryable: body?.retryable ?? false
            )
        }
    }
}

/// 认证会话:聚合 TokenStore / RefreshCoordinator / refresh 执行体,
/// 对 middleware 与 facade 暴露高层操作。
public final class AuthSession: Sendable {
    public let tokenStore: TokenStore
    private let coordinator = RefreshCoordinator()
    private let refreshHandler: @Sendable (String) async throws -> TokenPair

    /// 最近一次 refresh 失败的稳定错误码(契约 §3),仅用于日志分类与本地文案映射。
    public var lastRefreshFailureCode: String? {
        get async { await tokenStore.lastRefreshFailureCode }
    }

    convenience init(tokenStore: TokenStore, baseURL: URL, urlSession: URLSession) {
        let service = RefreshService(baseURL: baseURL, urlSession: urlSession)
        self.init(tokenStore: tokenStore, refreshHandler: { try await service.refresh(refreshToken: $0) })
    }

    /// 单测用:注入确定性 refresh 执行体(不走网络)。
    init(tokenStore: TokenStore, refreshHandler: @escaping @Sendable (String) async throws -> TokenPair) {
        self.tokenStore = tokenStore
        self.refreshHandler = refreshHandler
    }

    /// 收到 401 后的处理:
    /// - 若 access token 在失败请求之后已被别的并发请求刷新过,直接返回(调用方用新 token 重放即可);
    /// - 否则经 RefreshCoordinator 串行刷新并原子替换本地 token;
    /// - refresh 401 只清理原会话；换账号后的旧请求以取消结束，不重放到新账号。
    func refreshAfterUnauthorized(failedAccessToken: String?, sessionGeneration: UInt64? = nil) async throws {
        let snapshot = try await tokenStore.snapshot()
        if let sessionGeneration, snapshot.sessionGeneration != sessionGeneration {
            throw CancellationError()
        }
        if let current = snapshot.accessToken,
           failedAccessToken == nil || current != failedAccessToken {
            return
        }
        try await refresh(snapshot: snapshot)
    }

    /// 主动刷新(集成测试 / 调试界面用)。
    public func refreshNow() async throws {
        try await refresh(snapshot: tokenStore.snapshot())
    }

    private func refresh(snapshot: TokenStore.Snapshot) async throws {
        guard snapshot.refreshToken != nil else {
            try await tokenStore.clear(ifSessionUnchangedSince: snapshot.sessionGeneration)
            throw APIError.unauthenticated
        }
        _ = try await coordinator.refresh(sessionGeneration: snapshot.sessionGeneration) { [refreshHandler, tokenStore] in
            let latest = try await tokenStore.snapshot()
            guard latest.sessionGeneration == snapshot.sessionGeneration else {
                throw CancellationError()
            }
            // 进入串行区之前可能已完成一次轮换，不能再次消费捕获的旧 refresh token。
            if latest.generation != snapshot.generation,
               let access = latest.accessToken, let refresh = latest.refreshToken {
                return TokenPair(accessToken: access, refreshToken: refresh)
            }
            guard let refreshToken = latest.refreshToken else { throw APIError.unauthenticated }
            do {
                let pair = try await refreshHandler(refreshToken)
                guard try await tokenStore.setTokens(pair, ifUnchangedSince: latest.generation) else {
                    throw CancellationError()
                }
                return pair
            } catch let failure as RefreshFailure {
                guard try await tokenStore.clear(
                    ifSessionUnchangedSince: latest.sessionGeneration,
                    failureCode: failure.code
                ) else { throw CancellationError() }
                throw APIError.unauthenticated
            }
        }
        guard await tokenStore.sessionGeneration == snapshot.sessionGeneration else {
            throw CancellationError()
        }
    }
}
