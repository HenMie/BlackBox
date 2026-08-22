import Foundation
import HTTPTypes
import OpenAPIRuntime

/// 认证中间件。
///
/// 参考官方 Examples 的 auth-client-middleware + retrying-middleware 组合:
/// - 出站注入 `Authorization: Bearer <access>`(公开认证端点除外);
/// - 收到 401 -> 经 RefreshCoordinator 串行刷新 -> 用新 token 重放一次;
/// - refresh 失败(401/503)清空 token 并抛 unauthenticated。
///
/// 注意:只有可重复迭代的请求体(JSON 等)会被重放;SSE 上传之类的
/// 单次流式请求体不在重放范围(本项目没有这种请求)。
struct AuthMiddleware: ClientMiddleware {
    let session: AuthSession

    /// 不需要 Bearer、也不应触发 401 刷新链路的 operation。
    private static let publicAuthOperations: Set<String> = [
        "register", "login", "refresh", "logout", "register_status",
    ]

    func intercept(
        _ request: HTTPRequest,
        body: HTTPBody?,
        baseURL: URL,
        operationID: String,
        next: @Sendable (HTTPRequest, HTTPBody?, URL) async throws -> (HTTPResponse, HTTPBody?)
    ) async throws -> (HTTPResponse, HTTPBody?) {
        guard !Self.publicAuthOperations.contains(operationID) else {
            return try await next(request, body, baseURL)
        }

        let accessToken = await session.tokenStore.currentAccessToken
        var authorized = request
        if let accessToken {
            authorized.headerFields[.authorization] = "Bearer \(accessToken)"
        }

        let (response, responseBody) = try await next(authorized, body, baseURL)
        guard response.status.code == 401 else {
            return (response, responseBody)
        }

        // 丢弃 401 响应体,释放连接。
        if let responseBody {
            for try await _ in responseBody {}
        }

        try await session.refreshAfterUnauthorized(failedAccessToken: accessToken)

        var retry = request
        if let newToken = await session.tokenStore.currentAccessToken {
            retry.headerFields[.authorization] = "Bearer \(newToken)"
        }
        return try await next(retry, body, baseURL)
    }
}
