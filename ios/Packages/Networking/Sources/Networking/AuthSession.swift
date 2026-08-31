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

    /// 成功返回新 token 对;401/503 抛 RefreshFailure(AuthSession 记录错误码、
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
        case 401, 503:
            // 一次性 refresh token 被重放/吊销,或 Redis 不可用:
            // 按契约客户端都应丢弃本地 token 对。稳定错误码随 RefreshFailure 上抛,
            // 供 AuthSession 分类记录。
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

/// 最近一次 refresh 失败的稳定错误码,按次记录(不含敏感信息)。
private actor RefreshFailureLog {
    private(set) var code: String?

    func record(_ code: String?) {
        self.code = code
    }
}

/// 认证会话:聚合 TokenStore / RefreshCoordinator / refresh 执行体,
/// 对 middleware 与 facade 暴露高层操作。
public final class AuthSession: Sendable {
    public let tokenStore: TokenStore
    private let coordinator = RefreshCoordinator()
    private let refreshHandler: @Sendable (String) async throws -> TokenPair
    private let failureLog = RefreshFailureLog()

    /// 最近一次 refresh 失败的稳定错误码(契约 §3),仅用于日志分类与本地文案映射。
    public var lastRefreshFailureCode: String? {
        get async { await failureLog.code }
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
    /// - refresh 失败(401/503)记录稳定错误码、清空本地 token,抛 unauthenticated;
    /// - 刷新完成前会话已被清理/换账号时,迟到的 token 对不写回新会话。
    func refreshAfterUnauthorized(failedAccessToken: String?) async throws {
        if let current = await tokenStore.currentAccessToken,
           failedAccessToken == nil || current != failedAccessToken {
            return
        }
        guard let refreshToken = await tokenStore.currentRefreshToken() else {
            await tokenStore.clear()
            throw APIError.unauthenticated
        }
        let generation = await tokenStore.generation
        do {
            let pair = try await coordinator.refresh { [refreshHandler, tokenStore, failureLog] in
                do {
                    let pair = try await refreshHandler(refreshToken)
                    // 代际未变才写回;已变说明期间发生了清理/重新登录,
                    // 旧会话的结果丢弃(服务端已轮换,本地新会话不受影响)。
                    _ = try await tokenStore.setTokens(pair, ifUnchangedSince: generation)
                    return pair
                } catch let failure as RefreshFailure {
                    await failureLog.record(failure.code)
                    throw APIError.unauthenticated
                }
            }
            _ = pair
        } catch let error as APIError {
            if case .unauthenticated = error {
                await tokenStore.clear()
            }
            throw error
        }
    }

    /// 主动刷新(集成测试 / 调试界面用)。
    public func refreshNow() async throws {
        guard let refreshToken = await tokenStore.currentRefreshToken() else {
            throw APIError.unauthenticated
        }
        let generation = await tokenStore.generation
        do {
            let pair = try await coordinator.refresh { [refreshHandler, tokenStore, failureLog] in
                do {
                    let pair = try await refreshHandler(refreshToken)
                    _ = try await tokenStore.setTokens(pair, ifUnchangedSince: generation)
                    return pair
                } catch let failure as RefreshFailure {
                    await failureLog.record(failure.code)
                    throw APIError.unauthenticated
                }
            }
            _ = pair
        } catch let error as APIError {
            if case .unauthenticated = error {
                await tokenStore.clear()
            }
            throw error
        }
    }
}
