import Foundation
import OpenAPIRuntime
import OpenAPIURLSession

/// 幂等键工具:POST runs / 创建会话 / 上传强制要求 Idempotency-Key。
/// 客户端生成 UUID v4 即可;重试时复用同一个 key(见 openapi-mvp.md 第 5 节)。
public enum IdempotencyKey {
    public static func make() -> String { UUID().uuidString }
}

/// 后端 date-time 序列化自 chrono,可能带也可能不带小数秒,
/// 默认 `.iso8601` transcoder 只认不带小数秒的格式,这里做宽容解析。
struct LenientISO8601DateTranscoder: DateTranscoder, @unchecked Sendable {
    private let withFractionalSeconds: ISO8601DateFormatter = {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return formatter
    }()
    private let plain: ISO8601DateFormatter = {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime]
        return formatter
    }()

    func encode(_ date: Date) throws -> String {
        withFractionalSeconds.string(from: date)
    }

    func decode(_ dateString: String) throws -> Date {
        if let date = withFractionalSeconds.date(from: dateString) {
            return date
        }
        if let date = plain.date(from: dateString) {
            return date
        }
        throw DecodingError.dataCorrupted(
            .init(codingPath: [], debugDescription: "Expected date string to be ISO8601-formatted.")
        )
    }
}

/// Networking 包对外门面:包一层生成的 client,收敛错误为 APIError,
/// 并内置幂等键生成、token 生命周期与 SSE 重连。
public struct BlackBoxClient: Sendable {
    public let baseURL: URL
    public let session: AuthSession
    private let client: any APIProtocol
    private let runStreamConfiguration: RunStreamConfiguration

    public init(
        baseURL: URL,
        refreshTokenStorage: any RefreshTokenStorage = KeychainRefreshTokenStorage(),
        urlSession: URLSession = .shared,
        runStreamConfiguration: RunStreamConfiguration = .init()
    ) {
        self.baseURL = baseURL
        let tokenStore = TokenStore(storage: refreshTokenStorage)
        let session = AuthSession(tokenStore: tokenStore, baseURL: baseURL, urlSession: urlSession)
        self.session = session
        self.runStreamConfiguration = runStreamConfiguration
        self.client = Client(
            serverURL: baseURL,
            configuration: .init(dateTranscoder: LenientISO8601DateTranscoder()),
            transport: URLSessionTransport(configuration: .init(session: urlSession)),
            middlewares: [AuthMiddleware(session: session)]
        )
    }

    /// 测试/调试用:注入自定义 transport。
    init(
        baseURL: URL,
        session: AuthSession,
        client: any APIProtocol,
        runStreamConfiguration: RunStreamConfiguration = .init()
    ) {
        self.baseURL = baseURL
        self.session = session
        self.client = client
        self.runStreamConfiguration = runStreamConfiguration
    }

    public var isLoggedIn: Bool {
        get async { await session.tokenStore.hasTokens }
    }

    // MARK: - Auth

    @discardableResult
    public func register(email: String, password: String, username: String) async throws -> Components.Schemas.UserResponse {
        // register 只返回 token,不返回 user;这里只落 token。
        let output = try await client.register(.init(body: .json(.init(email: email, password: password, username: username))))
        switch output {
        case let .created(ok):
            let tokens = try ok.body.json
            try await session.tokenStore.setTokens(TokenPair(accessToken: tokens.accessToken, refreshToken: tokens.refreshToken))
            return try await me()
        case let .forbidden(response): throw Self.mapError(try response.body.json, statusCode: 403)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    public func login(email: String, password: String) async throws {
        let output = try await client.login(.init(body: .json(.init(email: email, password: password))))
        switch output {
        case let .ok(ok):
            let tokens = try ok.body.json
            try await session.tokenStore.setTokens(TokenPair(accessToken: tokens.accessToken, refreshToken: tokens.refreshToken))
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .forbidden(response): throw Self.mapError(try response.body.json, statusCode: 403)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    public func me() async throws -> Components.Schemas.UserResponse {
        let output = try await client.getMe(.init())
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 登出并吊销 refresh token;拿到 204 或 401 后都丢弃本地 token 对。
    public func logout() async throws {
        guard let refreshToken = await session.tokenStore.currentRefreshToken() else {
            await session.tokenStore.clear()
            return
        }
        let output = try await client.logout(.init(body: .json(.init(refreshToken: refreshToken))))
        switch output {
        case .noContent(_), .unauthorized(_):
            await session.tokenStore.clear()
            return
        case let .serviceUnavailable(response): throw Self.mapError(try response.body.json, statusCode: 503)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 注册开关状态,也用作集成测试的可达性探针。
    public func registerStatus() async throws -> Components.Schemas.RegistrationStatusResponse {
        let output = try await client.registerStatus(.init())
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 测试专用:绕过协调器,直接用指定 refresh token 调 /auth/refresh,
    /// 用于验证"一次性 refresh token 重放返回 401"。
    public func refreshWithTokenForTesting(_ refreshToken: String, urlSession: URLSession = .shared) async throws {
        _ = try await RefreshService(baseURL: baseURL, urlSession: urlSession).refresh(refreshToken: refreshToken)
    }

    // MARK: - Characters

    public func listCharacters() async throws -> [Components.Schemas.CharacterResponse] {
        let output = try await client.listCharacters(.init())
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    @discardableResult
    public func createCharacter(name: String, avatarUrl: String? = nil) async throws -> Components.Schemas.CharacterResponse {
        let output = try await client.createCharacter(.init(body: .json(.init(avatarUrl: avatarUrl, name: name))))
        switch output {
        case let .created(created): return try created.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 单个角色详情(聊天页 ⓘ 进伙伴主页前取真实资料)。
    public func getCharacter(id: String) async throws -> Components.Schemas.CharacterResponse {
        let output = try await client.getCharacter(.init(path: .init(characterId: id)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 部分更新角色(P5 编辑页:名字 / 头像 / 记忆开关)。
    /// 未传的字段保持原值;`avatarUrl` 暂不支持显式置空(生成代码对可空字段
    /// 用 encodeIfPresent,nil = 缺失而非 null,一期编辑页没有"移除头像"操作)。
    @discardableResult
    public func updateCharacter(
        id: String,
        name: String? = nil,
        avatarUrl: String? = nil,
        memoryEnabled: Bool? = nil
    ) async throws -> Components.Schemas.CharacterResponse {
        let output = try await client.updateCharacter(.init(
            path: .init(characterId: id),
            body: .json(.init(avatarUrl: avatarUrl, memoryEnabled: memoryEnabled, name: name))
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 删除角色:连带删除 TA 的全部记忆库与所有会话(P5 二次确认文案依据)。
    public func deleteCharacter(id: String) async throws {
        let output = try await client.deleteCharacter(.init(path: .init(characterId: id)))
        switch output {
        case .noContent(_): return
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    // MARK: - Conversations

    public func listConversations(
        characterId: String? = nil,
        cursor: String? = nil,
        limit: Int32? = nil
    ) async throws -> Components.Schemas.ConversationPageResponse {
        let output = try await client.listConversations(.init(query: .init(characterId: characterId, cursor: cursor, limit: limit)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    @discardableResult
    public func createConversation(
        characterId: String,
        title: String? = nil,
        idempotencyKey: String = IdempotencyKey.make()
    ) async throws -> Components.Schemas.ConversationResponse {
        let output = try await client.createConversation(.init(
            headers: .init(idempotencyKey: idempotencyKey),
            body: .json(.init(characterId: characterId, title: title))
        ))
        switch output {
        case let .created(created): return try created.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 删除会话:连带删除消息与该会话产出的记忆文档(P3 二次确认文案依据)。
    public func deleteConversation(id: String) async throws {
        let output = try await client.deleteConversation(.init(path: .init(conversationId: id)))
        switch output {
        case .noContent(_): return
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    public func listMessages(
        conversationId: String,
        cursor: String? = nil,
        limit: Int32? = nil
    ) async throws -> Components.Schemas.MessageHistoryResponse {
        let output = try await client.listMessages(.init(
            path: .init(conversationId: conversationId),
            query: .init(cursor: cursor, limit: limit)
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    // MARK: - Run (SSE)

    /// 发起一次纯文本 run 并消费 SSE 事件流(便捷入口)。
    /// 断线时以同一 `idempotencyKey` 整体重放(默认最多 2 次,带退避)。
    public func streamRun(
        conversationId: String,
        text: String,
        parentId: String? = nil,
        modelPresetId: String? = nil,
        promptTemplateId: String? = nil,
        idempotencyKey: String = IdempotencyKey.make(),
        onReconnect: (@Sendable (_ attempt: Int, _ maxAttempts: Int) -> Void)? = nil
    ) -> AsyncThrowingStream<RunEvent, any Error> {
        streamRun(
            conversationId: conversationId,
            parts: [.text(text)],
            parentId: parentId,
            modelPresetId: modelPresetId,
            promptTemplateId: promptTemplateId,
            idempotencyKey: idempotencyKey,
            onReconnect: onReconnect
        )
    }

    /// 发起一次 run(任意 parts:文本 / 图片)并消费 SSE 事件流。
    /// `userMessageId` / `assistantMessageId` / `idempotencyKey` 默认自动生成;
    /// 手动重试同一条消息时必须复用同一组 id 与 key(否则会产生重复消息)。
    /// `onReconnect`:本次 run 的重连回调(覆盖配置里的全局回调),供 UI 显示"连接中…"。
    public func streamRun(
        conversationId: String,
        parts: [Components.Schemas.MessagePart],
        parentId: String? = nil,
        userMessageId: String = UUID().uuidString.lowercased(),
        assistantMessageId: String = UUID().uuidString.lowercased(),
        modelPresetId: String? = nil,
        promptTemplateId: String? = nil,
        idempotencyKey: String = IdempotencyKey.make(),
        onReconnect: (@Sendable (_ attempt: Int, _ maxAttempts: Int) -> Void)? = nil
    ) -> AsyncThrowingStream<RunEvent, any Error> {
        let request = Components.Schemas.RunCreateRequest(
            assistantMessageId: assistantMessageId,
            modelPresetId: modelPresetId,
            parentId: parentId,
            parts: parts,
            promptTemplateId: promptTemplateId,
            userMessageId: userMessageId
        )
        let client = self.client
        let streamer = RunStreamer(configuration: runStreamConfiguration)
        return streamer.events {
            let output = try await client.createRun(.init(
                path: .init(conversationId: conversationId),
                headers: .init(idempotencyKey: idempotencyKey),
                body: .json(request)
            ))
            switch output {
            case let .ok(ok):
                return try ok.body.textEventStream
            case let .badRequest(response): throw BlackBoxClient.mapError(try response.body.json, statusCode: 400)
            case let .unauthorized(response): throw BlackBoxClient.mapError(try response.body.json, statusCode: 401)
            case let .notFound(response): throw BlackBoxClient.mapError(try response.body.json, statusCode: 404)
            case let .conflict(response): throw BlackBoxClient.mapError(try response.body.json, statusCode: 409)
            case let .unprocessableContent(response): throw BlackBoxClient.mapError(try response.body.json, statusCode: 422)
            case let .undocumented(statusCode, payload):
                throw try await BlackBoxClient.mapUndocumented(statusCode: statusCode, payload: payload)
            }
        }
    }

    // MARK: - Messages (编辑 / 删除 / 分支)

    /// 幂等 upsert 一条消息(P4"从此处重开分支":用新 messageId 复制我的消息,
    /// 再以其为 user_message_id 发起 run)。重试时复用同一 `idempotencyKey`。
    @discardableResult
    public func upsertMessage(
        conversationId: String,
        messageId: String,
        parentId: String? = nil,
        parts: [Components.Schemas.MessagePart],
        role: Components.Schemas.MessageRole = .user,
        status: Components.Schemas.MessageStatus = .complete,
        idempotencyKey: String = IdempotencyKey.make()
    ) async throws -> Components.Schemas.StoredMessageResponse {
        let output = try await client.upsertMessage(.init(
            path: .init(conversationId: conversationId, messageId: messageId),
            headers: .init(idempotencyKey: idempotencyKey),
            body: .json(.init(formatVersion: 1, parentId: parentId, parts: parts, role: role, status: status))
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 就地替换消息 parts(P4"编辑并重新生成":先 patch 我的消息,
    /// 再以同一 user_message_id 发起 run,长出新的 TA 兄弟分支)。
    @discardableResult
    public func editMessage(
        conversationId: String,
        messageId: String,
        parts: [Components.Schemas.MessagePart]
    ) async throws -> Components.Schemas.StoredMessageResponse {
        let output = try await client.editMessage(.init(
            path: .init(conversationId: conversationId, messageId: messageId),
            body: .json(.init(parts: parts))
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 软删单条消息(其子消息改挂到其父;分支头若指向它则上移)。
    public func deleteMessage(conversationId: String, messageId: String) async throws {
        let output = try await client.deleteMessage(.init(
            path: .init(conversationId: conversationId, messageId: messageId)
        ))
        switch output {
        case .noContent(_): return
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 软删一条消息及其整个子树,分支头上移到其父。返回删除条数。
    @discardableResult
    public func deleteMessagesFrom(conversationId: String, messageId: String) async throws -> Int {
        let output = try await client.deleteMessagesFrom(.init(
            path: .init(conversationId: conversationId),
            body: .json(.init(messageId: messageId))
        ))
        switch output {
        case let .ok(ok): return Int(try ok.body.json.deletedCount)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 切换当前分支头(F7:左右滑动切换后调用;传 nil 清空分支头)。
    public func updateBranchHead(conversationId: String, messageId: String?) async throws {
        let output = try await client.updateBranchHead(.init(
            path: .init(conversationId: conversationId),
            body: .json(.init(messageId: messageId))
        ))
        switch output {
        case .noContent(_): return
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    // MARK: - Media

    @discardableResult
    public func uploadFile(
        data: Data,
        filename: String,
        idempotencyKey: String = IdempotencyKey.make()
    ) async throws -> Components.Schemas.MediaAssetResponse {
        let part = Components.Schemas.MediaUploadForm.file(.init(
            payload: .init(body: .init(data)),
            filename: filename
        ))
        let output = try await client.uploadFile(.init(
            headers: .init(idempotencyKey: idempotencyKey),
            body: .multipartForm(MultipartBody([part]))
        ))
        switch output {
        case let .created(created): return try created.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .contentTooLarge(response): throw Self.mapError(try response.body.json, statusCode: 413)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 由媒体 id 拼展示 URL(与 Web 端 `getMediaUrl` 一致:`{base}/api/v1/media/{id}`),
    /// 用于写入 `avatar_url` 等字段。
    public func mediaURL(forMediaId id: String) -> URL {
        baseURL.appending(path: "api/v1/media/\(id)")
    }

    /// 拉取媒体字节。媒体端点需要鉴权,`AsyncImage` 直链拿不到,
    /// 头像等场景经此走生成 client(带 token)取数据。
    public func mediaData(id: String) async throws -> Data {
        let output = try await client.serveMediaFile(.init(path: .init(mediaId: id)))
        func collect(_ body: HTTPBody) async throws -> Data {
            var data = Data()
            for try await chunk in body {
                data.append(contentsOf: chunk)
                if data.count > 20 << 20 { break } // 头像场景防御性上限 20MB
            }
            return data
        }
        switch output {
        case let .ok(ok): return try await collect(ok.body.binary)
        case let .partialContent(partial): return try await collect(partial.body.binary)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    // MARK: - Memory(Hindsight 代理;记忆是独立服务,可单独故障,F8)

    /// 记忆库概览(条数 + 开关状态)。`memoryEnabled = false` 时计数全 0。
    public func memoryOverview(characterId: String) async throws -> Components.Schemas.MemoryOverviewResponse {
        let output = try await client.overview(.init(path: .init(characterId: characterId)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .serviceUnavailable(response): throw Self.mapError(try response.body.json, statusCode: 503)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 记忆列表。上游可能夹带已作废(state = invalidated)的条目,调用方自行过滤。
    public func listMemories(
        characterId: String,
        limit: Int32? = nil,
        offset: Int32? = nil
    ) async throws -> Components.Schemas.MemoryListResponse {
        let output = try await client.listMemories(.init(
            path: .init(characterId: characterId),
            query: .init(limit: limit, offset: offset)
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .serviceUnavailable(response): throw Self.mapError(try response.body.json, statusCode: 503)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// "删除"一条记忆(P7):Hindsight 是 append-only 设计,没有硬删除,
    /// 作废 = PATCH `state: invalidated`(移出召回/图谱,保留审计轨迹)。
    /// observation 类派生记忆会被上游 400 拒绝,调用方按错误 toast 处理。
    public func invalidateMemory(characterId: String, memoryId: String) async throws {
        let output = try await client.updateMemory(.init(
            path: .init(characterId: characterId, resourceId: memoryId),
            body: .json(.init(state: "invalidated"))
        ))
        switch output {
        case .ok(_): return
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .serviceUnavailable(response): throw Self.mapError(try response.body.json, statusCode: 503)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    // MARK: - Settings / Profile

    /// 编辑个人资料(P8):一期只开放改名;未传字段保持原值。
    @discardableResult
    public func updateMe(username: String) async throws -> Components.Schemas.UserResponse {
        let output = try await client.updateMe(.init(body: .json(.init(username: username))))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 当前聊天模型(P8 只读展示):取 main_chat 的有效指派;
    /// `model` 为 nil 表示未配置。
    public func currentChatModel() async throws -> Components.Schemas.SettingsModelResponse {
        let output = try await client.getSettingsModel(.init(path: .init(taskType: "main_chat")))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 用户资料列表(P9 资料卡头像来源:取默认资料的 avatar_url)。
    public func listUserProfiles() async throws -> [Components.Schemas.UserProfileResponse] {
        let output = try await client.listProfiles(.init())
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    // MARK: - Error reports(意见反馈,P8)

    /// 提交意见反馈(问题描述 + 自动附版本/系统信息,经 context 上送)。
    public func createErrorReport(
        message: String,
        path: String? = nil,
        context: [String: String]? = nil
    ) async throws {
        var contextContainer: OpenAPIRuntime.OpenAPIValueContainer?
        if let context {
            let data = try JSONEncoder().encode(context)
            contextContainer = try JSONDecoder().decode(OpenAPIRuntime.OpenAPIValueContainer.self, from: data)
        }
        let output = try await client.createErrorReport(.init(body: .json(.init(
            context: contextContainer,
            level: .info,
            message: message,
            path: path
        ))))
        switch output {
        case .created(_): return
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    // MARK: - Error mapping

    static func mapError(_ body: Components.Schemas.ErrorBody, statusCode: Int) -> APIError {
        .http(statusCode: statusCode, code: body.code, message: body.message, retryable: body.retryable)
    }

    static func mapUndocumented(statusCode: Int, payload: OpenAPIRuntime.UndocumentedPayload) async throws -> APIError {
        if let body = payload.body {
            var data = Data()
            do {
                for try await chunk in body {
                    data.append(contentsOf: chunk)
                    if data.count > 1 << 20 { break }
                }
            } catch {
                // 读不出来就走通用分支
            }
            if let errorBody = try? JSONDecoder().decode(UndocumentedErrorBody.self, from: data) {
                return .http(
                    statusCode: statusCode,
                    code: errorBody.code,
                    message: errorBody.message ?? "未知错误",
                    retryable: errorBody.retryable ?? false
                )
            }
        }
        return .http(statusCode: statusCode, code: nil, message: "未记录响应 (\(statusCode))", retryable: statusCode >= 500)
    }

    private struct UndocumentedErrorBody: Decodable {
        let code: String?
        let message: String?
        let retryable: Bool?
    }
}
