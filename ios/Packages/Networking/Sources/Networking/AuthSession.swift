import Foundation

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

    /// 成功返回新 token 对;401/503 抛 APIError.unauthenticated(调用方负责清空 token);
    /// 其余错误原样上抛。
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
            // 按契约客户端都应丢弃本地 token 对。
            throw APIError.unauthenticated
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

/// 认证会话:聚合 TokenStore / RefreshCoordinator / RefreshService,
/// 对 middleware 与 facade 暴露高层操作。
public final class AuthSession: Sendable {
    public let tokenStore: TokenStore
    private let coordinator = RefreshCoordinator()
    private let refreshService: RefreshService

    init(tokenStore: TokenStore, baseURL: URL, urlSession: URLSession) {
        self.tokenStore = tokenStore
        self.refreshService = RefreshService(baseURL: baseURL, urlSession: urlSession)
    }

    /// 收到 401 后的处理:
    /// - 若 access token 在失败请求之后已被别的并发请求刷新过,直接返回(调用方用新 token 重放即可);
    /// - 否则经 RefreshCoordinator 串行刷新并原子替换本地 token;
    /// - refresh 失败(401/503)清空本地 token,抛 unauthenticated。
    func refreshAfterUnauthorized(failedAccessToken: String?) async throws {
        if let current = await tokenStore.currentAccessToken,
           failedAccessToken == nil || current != failedAccessToken {
            return
        }
        guard let refreshToken = await tokenStore.currentRefreshToken() else {
            await tokenStore.clear()
            throw APIError.unauthenticated
        }
        do {
            let pair = try await coordinator.refresh { [refreshService, tokenStore] in
                let pair = try await refreshService.refresh(refreshToken: refreshToken)
                try await tokenStore.setTokens(pair)
                return pair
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
        let pair = try await coordinator.refresh { [refreshService, tokenStore] in
            let pair = try await refreshService.refresh(refreshToken: refreshToken)
            try await tokenStore.setTokens(pair)
            return pair
        }
        _ = pair
    }
}
