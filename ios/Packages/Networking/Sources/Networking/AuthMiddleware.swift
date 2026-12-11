import Foundation
import HTTPTypes
import OpenAPIRuntime

/// Pins a multi-step operation to its initiating account without placing local
/// session identifiers in an HTTP header.
enum AuthRequestContext {
    @TaskLocal static var sessionGeneration: UInt64?
}

/// 认证中间件。
///
/// 参考官方 Examples 的 auth-client-middleware + retrying-middleware 组合:
/// - 出站注入 `Authorization: Bearer <access>`(公开认证端点除外);
/// - 收到 401 -> 经 RefreshCoordinator 串行刷新 -> 用新 token 重放一次;
/// - refresh 被吊销(401)清空原会话 token,返回合成 401(哨兵 code
///   `auth_session_expired`),由生成的 client 映射为 APIError.unauthenticated
///   (直接抛错会被 OpenAPIRuntime 包成 ClientError,catch 匹配不到)。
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

        let snapshot = try await session.tokenStore.snapshot()
        if let expected = AuthRequestContext.sessionGeneration, expected != snapshot.sessionGeneration {
            throw CancellationError()
        }
        let accessToken = snapshot.accessToken
        var authorized = request
        if let accessToken {
            authorized.headerFields[.authorization] = "Bearer \(accessToken)"
        }

        let (response, responseBody) = try await next(authorized, body, baseURL)
        guard await session.tokenStore.sessionGeneration == snapshot.sessionGeneration else {
            throw CancellationError()
        }
        guard response.status.code == 401 else {
            return scopedResponse(response, body: responseBody, sessionGeneration: snapshot.sessionGeneration)
        }

        // change_password 在当前密码错误时也返回 401(code: invalid_current_password),
        // 并非登录态失效，不应触发 refresh 轮换与重放。
        if operationID == "change_password", let responseBody {
            var buffered = Data()
            for try await chunk in responseBody {
                buffered.append(contentsOf: chunk)
            }
            if Self.isInvalidCurrentPasswordBody(buffered) {
                return scopedResponse(
                    response,
                    body: HTTPBody(buffered),
                    sessionGeneration: snapshot.sessionGeneration
                )
            }
        } else if let responseBody {
            // 丢弃 401 响应体,释放连接。
            for try await _ in responseBody {}
        }

        do {
            try await session.refreshAfterUnauthorized(
                failedAccessToken: accessToken,
                sessionGeneration: snapshot.sessionGeneration
            )
        } catch let error as APIError {
            if case .unauthenticated = error {
                // refresh 失败 = 会话已失效。OpenAPIRuntime 会把中间件抛出的错误包成
                // ClientError,各数据层的 catch APIError.unauthenticated 无法匹配;
                // 改为返回合成的 401 响应,由生成的 client 走 .unauthorized ->
                // mapError 映射出 APIError.unauthenticated(哨兵 code 见下)。
                let expired = try await session.tokenStore.snapshot()
                guard expired.accessToken == nil else { throw CancellationError() }
                let (response, body) = Self.sessionExpiredUnauthorized()
                return scopedResponse(response, body: body, sessionGeneration: expired.sessionGeneration)
            }
            throw error
        }

        let refreshed = try await session.tokenStore.snapshot()
        guard refreshed.sessionGeneration == snapshot.sessionGeneration else { throw CancellationError() }
        var retry = request
        if let newToken = refreshed.accessToken {
            retry.headerFields[.authorization] = "Bearer \(newToken)"
        }
        let result = try await next(retry, body, baseURL)
        guard await session.tokenStore.sessionGeneration == snapshot.sessionGeneration else {
            throw CancellationError()
        }
        return scopedResponse(result.0, body: result.1, sessionGeneration: snapshot.sessionGeneration)
    }

    private func scopedResponse(_ response: HTTPResponse, body: HTTPBody?, sessionGeneration: UInt64) -> (HTTPResponse, HTTPBody?) {
        let scopedBody = body.map {
            HTTPBody(
                SessionResponseBody(body: $0, tokenStore: session.tokenStore, generation: sessionGeneration),
                length: $0.length, iterationBehavior: $0.iterationBehavior
            )
        }
        return (response, scopedBody)
    }

    /// 检测 401 响应体是否为修改密码接口的「当前密码错误」业务错误码。
    private static func isInvalidCurrentPasswordBody(_ data: Data) -> Bool {
        struct CodeEnvelope: Decodable { let code: String? }
        guard let envelope = try? JSONDecoder().decode(CodeEnvelope.self, from: data) else {
            return false
        }
        return envelope.code == "invalid_current_password"
    }

    /// 会话失效的合成 401:`auth_session_expired` 是客户端内部哨兵 code
    /// (服务端不会下发),BlackBoxClient.mapError 据此映射为 .unauthenticated。
    private static func sessionExpiredUnauthorized() -> (HTTPResponse, HTTPBody?) {
        let body = Data(
            #"{"code":"auth_session_expired","message":"会话已失效,请重新登录","request_id":"client-local","retryable":false,"detail":"会话已失效,请重新登录"}"#
                .utf8
        )
        var headerFields = HTTPFields()
        headerFields.append(HTTPField(name: .contentType, value: "application/json"))
        return (
            HTTPResponse(status: .unauthorized, headerFields: headerFields),
            HTTPBody(body)
        )
    }
}

/// A response body may outlive its headers. Keep every byte bound to the
/// account session which authorized the request, including SSE and media.
private struct SessionResponseBody: AsyncSequence, Sendable {
    typealias Element = HTTPBody.ByteChunk
    let body: HTTPBody
    let tokenStore: TokenStore
    let generation: UInt64

    func makeAsyncIterator() -> Iterator {
        Iterator(base: body.makeAsyncIterator(), tokenStore: tokenStore, generation: generation)
    }

    struct Iterator: AsyncIteratorProtocol {
        var base: HTTPBody.AsyncIterator
        let tokenStore: TokenStore
        let generation: UInt64

        mutating func next() async throws -> Element? {
            try Task.checkCancellation()
            guard await tokenStore.sessionGeneration == generation else { throw CancellationError() }
            let chunk = try await base.next()
            guard await tokenStore.sessionGeneration == generation else { throw CancellationError() }
            return chunk
        }
    }
}
