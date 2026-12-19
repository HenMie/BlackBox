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
        refreshTokenStorage: (any RefreshTokenStorage)? = nil,
        urlSession: URLSession = .shared,
        runStreamConfiguration: RunStreamConfiguration = .init()
    ) {
        self.baseURL = baseURL
        let tokenStore = TokenStore(storage: refreshTokenStorage ?? KeychainRefreshTokenStorage(serverURL: baseURL))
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
        get async throws { try await session.tokenStore.hasTokens }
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
        let snapshot = try await session.tokenStore.snapshot()
        guard let refreshToken = snapshot.refreshToken else {
            try await session.tokenStore.clear(ifSessionUnchangedSince: snapshot.sessionGeneration)
            return
        }
        let output = try await client.logout(.init(body: .json(.init(refreshToken: refreshToken))))
        switch output {
        case .noContent(_), .unauthorized(_):
            try await session.tokenStore.clear(ifSessionUnchangedSince: snapshot.sessionGeneration)
            return
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 退出所有设备:吊销当前账号的全部会话(含本机,bearer 认证)。
    /// 拿到 204 或 401 后都丢弃本地 token 对;网络等瞬时错误原样上抛,不清本机。
    public func logoutAll() async throws {
        let sessionGeneration = await session.tokenStore.sessionGeneration
        let output = try await AuthRequestContext.$sessionGeneration.withValue(sessionGeneration) {
            try await client.logoutAll(.init())
        }
        switch output {
        case .noContent(_), .unauthorized(_):
            try await session.tokenStore.clear(ifSessionUnchangedSince: sessionGeneration)
            return
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 自助修改密码：校验当前密码后更新密码，吊销所有旧会话，并换发当前设备的新 token 对。
    public func changePassword(currentPassword: String, newPassword: String) async throws {
        let sessionGeneration = await session.tokenStore.sessionGeneration
        let output = try await AuthRequestContext.$sessionGeneration.withValue(sessionGeneration) {
            try await client.changePassword(.init(body: .json(.init(
                currentPassword: currentPassword,
                newPassword: newPassword
            ))))
        }
        switch output {
        case let .ok(ok):
            let tokens = try ok.body.json
            try await session.tokenStore.rotateTokens(
                TokenPair(accessToken: tokens.accessToken, refreshToken: tokens.refreshToken),
                ifSessionUnchangedSince: sessionGeneration
            )
        case let .unauthorized(response):
            throw Self.mapError(try response.body.json, statusCode: 401)
        case let .unprocessableContent(response):
            throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload):
            throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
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
        do {
            _ = try await RefreshService(baseURL: baseURL, urlSession: urlSession).refresh(refreshToken: refreshToken)
        } catch is RefreshFailure {
            throw APIError.unauthenticated
        }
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
    public func createCharacter(
        name: String,
        avatarUrl: String? = nil,
        idempotencyKey: String? = nil
    ) async throws -> Components.Schemas.CharacterResponse {
        let output = try await client.createCharacter(.init(
            headers: .init(idempotencyKey: idempotencyKey),
            body: .json(.init(avatarUrl: avatarUrl, name: name))
        ))
        switch output {
        case let .created(created): return try created.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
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

    /// 部分更新角色（名字 / 头像 / 记忆开关 / 节假日开关 / 人格模板直绑）。
    /// 未传的字段保持原值；`clearAvatar = true` 发送显式 `null` 清空头像。
    @discardableResult
    public func updateCharacter(
        id: String,
        name: String? = nil,
        avatarUrl: String? = nil,
        clearAvatar: Bool = false,
        memoryEnabled: Bool? = nil,
        festivalsEnabled: Bool? = nil,
        promptTemplateId: String? = nil
    ) async throws -> Components.Schemas.CharacterResponse {
        var nullKeys: Set<String> = []
        if clearAvatar { nullKeys.insert("avatar_url") }
        let effectiveAvatar = clearAvatar ? nil : avatarUrl
        let output = try await ExplicitNullPatchContext.$nullKeys.withValue(nullKeys) {
            try await client.updateCharacter(.init(
                path: .init(characterId: id),
                body: .json(.init(
                    avatarUrl: effectiveAvatar,
                    festivalsEnabled: festivalsEnabled,
                    memoryEnabled: memoryEnabled,
                    name: name,
                    promptTemplateId: promptTemplateId
                ))
            ))
        }
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 保存伙伴自动开关与规则。
    public func updateCharacterAutomation(id: String, diaryEnabled: Bool, diaryRule: Data, momentEnabled: Bool, momentRule: Data,
                                          diaryTemplateId: String?, momentTemplateId: String?, diarySchemeId: String?, momentSchemeId: String?) async throws -> Components.Schemas.CharacterResponse {
        let decoder = JSONDecoder()
        let diary = try decoder.decode(OpenAPIRuntime.OpenAPIValueContainer.self, from: diaryRule)
        let moment = try decoder.decode(OpenAPIRuntime.OpenAPIValueContainer.self, from: momentRule)
        let output = try await client.replaceCharacterAutomation(.init(path: .init(characterId: id), body: .json(.init(
            diaryAutoRule: diary, diaryEnabled: diaryEnabled, diarySchemeId: diarySchemeId, diaryTemplateId: diaryTemplateId,
            momentAutoRule: moment, momentEnabled: momentEnabled, momentSchemeId: momentSchemeId, momentTemplateId: momentTemplateId
        ))))
        switch output {
        case let .ok(response): return try response.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    public func socialSchedules(characterId: String) async throws -> [Components.Schemas.ScheduleState] {
        let output = try await client.getScheduleState(.init(query: .init(characterId: characterId)))
        switch output {
        case let .ok(response): return try response.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 删除角色及其拥有的内容。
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
        limit: Int32? = nil,
        statusFilter: String? = nil
    ) async throws -> Components.Schemas.ConversationPageResponse {
        let output = try await client.listConversations(.init(query: .init(
            statusFilter: statusFilter,
            characterId: characterId,
            cursor: cursor,
            limit: limit
        )))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 创建会话(幂等):`userProfileId` 传当前身份;nil = 后端回落默认身份。
    /// 同(伙伴×身份)已有 active 会话时后端返回 200 + 既有会话,不新建。
    @discardableResult
    public func createConversation(
        characterId: String,
        title: String? = nil,
        userProfileId: String? = nil,
        idempotencyKey: String = IdempotencyKey.make()
    ) async throws -> Components.Schemas.ConversationResponse {
        let output = try await client.createConversation(.init(
            headers: .init(idempotencyKey: idempotencyKey),
            body: .json(.init(characterId: characterId, title: title, userProfileId: userProfileId))
        ))
        switch output {
        // 200 = 幂等命中:同(伙伴×身份)已有 active 会话,返回既有会话;
        // 201 = 新建成功。两者响应体同为 ConversationResponse。
        case let .ok(ok): return try ok.body.json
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

    /// 会话详情(A5 模型选择器:当前 `modelPresetId` / `presetName` /
    /// `generationConfig` 的来源)。
    public func getConversation(id: String) async throws -> Components.Schemas.ConversationResponse {
        let output = try await client.getConversation(.init(path: .init(conversationId: id)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 按会话切换模型(A5)。契约语义:改 `model_preset_id` 必须同请求携带
    /// `generation_config`(回带会话当前值即可,见 openapi-mvp.md §13)。
    @discardableResult
    public func updateConversationModel(
        id: String,
        modelPresetId: String,
        generationConfig: Components.Schemas.GenerationConfigRequest
    ) async throws -> Components.Schemas.ConversationResponse {
        let output = try await client.updateConversation(.init(
            path: .init(conversationId: id),
            body: .json(.init(generationConfig: generationConfig, modelPresetId: modelPresetId))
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

    /// 修改会话标题；`clearTitle = true` 发送显式 `null` 清空自定义标题。
    @discardableResult
    public func updateConversationTitle(
        id: String,
        title: String?,
        clearTitle: Bool = false
    ) async throws -> Components.Schemas.ConversationResponse {
        let nullKeys: Set<String> = clearTitle ? ["title"] : []
        let effectiveTitle = clearTitle ? nil : title
        let output = try await ExplicitNullPatchContext.$nullKeys.withValue(nullKeys) {
            try await client.updateConversation(.init(
                path: .init(conversationId: id),
                body: .json(.init(title: effectiveTitle))
            ))
        }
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

    /// 修改会话状态（`"active"` / `"archived"`）。
    @discardableResult
    public func updateConversationStatus(
        id: String,
        status: String
    ) async throws -> Components.Schemas.ConversationResponse {
        let output = try await client.updateConversation(.init(
            path: .init(conversationId: id),
            body: .json(.init(status: status))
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

    /// 仅更新当前会话的生成参数（不切换 `model_preset_id`）。
    @discardableResult
    public func updateConversationGenerationConfig(
        id: String,
        generationConfig: Components.Schemas.GenerationConfigRequest
    ) async throws -> Components.Schemas.ConversationResponse {
        let output = try await client.updateConversation(.init(
            path: .init(conversationId: id),
            body: .json(.init(generationConfig: generationConfig))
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

    /// 导出单个会话活跃分支（`markdown` 或 `json`）。
    public func exportConversation(
        conversationId: String,
        format: String = "markdown"
    ) async throws -> Components.Schemas.ConversationExportResponse {
        let output = try await client.exportConversation(.init(
            path: .init(conversationId: conversationId),
            query: .init(format: format)
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 导入外部聊天记录（`sillytavern` JSONL 或 `lobehub` JSON）到指定会话。
    @discardableResult
    public func importChatHistory(
        conversationId: String,
        format: String,
        data: Data,
        filename: String
    ) async throws -> Components.Schemas.ChatImportResponse {
        let part = Components.Schemas.ChatImportUploadForm.file(.init(
            payload: .init(body: .init(data)),
            filename: filename
        ))
        let output = try await client.importChatHistory(.init(
            path: .init(conversationId: conversationId),
            query: .init(format: format),
            body: .multipartForm(MultipartBody([part]))
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    // MARK: - Model Presets(二期 A5,聊天页模型选择器)

    /// 可选模型列表(全局、服务端已过滤启用且校验通过;`presetType` 传
    /// "text" 取聊天模型,见 openapi-mvp.md §13)。
    public func listModelPresets(presetType: String? = "text") async throws -> [Components.Schemas.ModelPresetResponse] {
        let output = try await client.listModelPresets(.init(query: .init(presetType: presetType)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    // MARK: - Usage(二期 A2,用量统计)

    /// token 汇总(按 日 × task_type,日期降序;`fromDate`/`toDate` 为
    /// YYYY-MM-DD 闭区间,见 openapi-mvp.md §10)。
    public func tokenUsageSummary(
        fromDate: String? = nil,
        toDate: String? = nil
    ) async throws -> [Components.Schemas.TokenUsageSummary] {
        let output = try await client.tokenSummary(.init(query: .init(fromDate: fromDate, toDate: toDate)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// token 明细流水(offset 分页,created_at 降序;`taskType` 可过滤,
    /// 见 openapi-mvp.md §10)。
    public func tokenUsageHistory(
        fromDate: String? = nil,
        toDate: String? = nil,
        taskType: String? = nil,
        limit: Int32? = nil,
        offset: Int32? = nil
    ) async throws -> [Components.Schemas.TokenUsageEntry] {
        let output = try await client.tokenHistory(.init(query: .init(
            fromDate: fromDate, toDate: toDate, taskType: taskType, limit: limit, offset: offset
        )))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 消息历史。`order` 省略 = 升序向前(契约默认,行为不变);
    /// 传 `.desc` = 从最新一页往回翻(B5 真·倒序分页,见 openapi-mvp.md §4)。
    public func listMessages(
        conversationId: String,
        cursor: String? = nil,
        limit: Int32? = nil,
        order: Components.Schemas.MessageHistoryOrder? = nil
    ) async throws -> Components.Schemas.MessageHistoryResponse {
        let output = try await client.listMessages(.init(
            path: .init(conversationId: conversationId),
            query: .init(cursor: cursor, limit: limit, order: order)
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    // MARK: - Social Tasks

    public func socialNotification(taskId: String) async throws -> Components.Schemas.NotificationDelivery {
        let output = try await client.getNotification(.init(path: .init(taskId: taskId)))
        switch output {
        case let .ok(response): return try response.body.json
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    public func retrySocialNotification(taskId: String) async throws -> Components.Schemas.NotificationDelivery {
        let output = try await client.retryNotification(.init(path: .init(taskId: taskId)))
        switch output {
        case let .ok(response): return try response.body.json
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    public func socialTask(id: String) async throws -> Components.Schemas.SocialGenerationTask {
        let output = try await client.getSocialTask(.init(path: .init(taskId: id)))
        switch output {
        case let .ok(response): return try response.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    public func retrySocialTask(id: String) async throws -> Components.Schemas.SocialGenerationTask {
        let output = try await client.retrySocialTask(.init(path: .init(taskId: id)))
        switch output {
        case let .ok(response): return try response.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    public func socialTasks(characterId: String? = nil, kind: Components.Schemas.SocialTaskKind? = nil, cursor: String? = nil) async throws -> Components.Schemas.SocialTaskPage {
        let output = try await client.listSocialTasks(.init(query: .init(characterId: characterId, kind: kind, cursor: cursor)))
        switch output {
        case let .ok(response): return try response.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    public func generateDiary(characterId: String, date: String, idempotencyKey: String) async throws -> Components.Schemas.SocialGenerationTask {
        let output = try await client.generateDiary(.init(headers: .init(idempotencyKey: idempotencyKey), body: .json(.init(characterId: characterId, targetDate: date))))
        switch output {
        case let .accepted(response): return try response.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    public func moment(id: String) async throws -> Components.Schemas.MomentResponse {
        let output = try await client.getMoment(.init(path: .init(momentId: id)))
        switch output {
        case let .ok(response): return try response.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    public func retryMomentMemorySync(momentId: String) async throws -> Components.Schemas.MomentResponse {
        let output = try await client.retryMomentMemorySync(.init(path: .init(momentId: momentId)))
        switch output {
        case let .ok(response): return try response.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    // MARK: - Diary

    /// 日记区间列表，from/to 为 YYYY-MM-DD 闭区间；可选 q 为大小写不敏感关键词筛选。
    public func listDiaryEntries(
        characterId: String,
        from: String,
        to: String,
        q: String? = nil
    ) async throws -> Components.Schemas.DiaryListResponse {
        let trimmedQuery = q?.trimmingCharacters(in: .whitespacesAndNewlines)
        let queryParam = (trimmedQuery?.isEmpty == false) ? trimmedQuery : nil
        let output = try await client.listDiaryEntries(.init(query: .init(characterId: characterId, from: from, to: to, q: queryParam)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 删除指定日记条目（204 No Content）。
    public func deleteDiaryEntry(entryId: String) async throws {
        let output = try await client.deleteDiaryEntry(.init(path: .init(entryId: entryId)))
        switch output {
        case .noContent: return
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 强制重新生成指定日期的日记（force = true，替换旧条目）。
    @discardableResult
    public func regenerateDiary(
        characterId: String,
        date: String,
        idempotencyKey: String = IdempotencyKey.make()
    ) async throws -> Components.Schemas.SocialGenerationTask {
        let output = try await client.generateDiary(.init(
            headers: .init(idempotencyKey: idempotencyKey),
            body: .json(.init(characterId: characterId, force: true, targetDate: date))
        ))
        switch output {
        case let .accepted(response): return try response.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    public func recentDiaryEntries(characterId: String) async throws -> [Components.Schemas.DiaryPreviewResponse] {
        let output = try await client.listRecentDiaryEntries(.init(query: .init(characterId: characterId)))
        switch output {
        case let .ok(response): return try response.body.json.entries
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    public func diaryEntry(characterId: String, date: String) async throws -> Components.Schemas.DiaryEntryResponse {
        let output = try await client.getDiaryByDate(.init(query: .init(characterId: characterId, date: date)))
        switch output {
        case let .ok(response): return try response.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 当月有日记的日期列表(月历打点用;year 1900–2100,month 1–12)。
    public func listDiaryDates(
        characterId: String,
        year: Int32,
        month: Int32
    ) async throws -> [String] {
        let output = try await client.listDiaryDates(.init(query: .init(characterId: characterId, year: year, month: month)))
        switch output {
        case let .ok(ok): return try ok.body.json.dates
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 重试失败的日记记忆同步(409 = 记忆关闭 / 无可重试;五期 Hindsight 降级)。
    @discardableResult
    public func retryDiaryMemorySync(
        entryId: String
    ) async throws -> Components.Schemas.DiaryEntryResponse {
        let output = try await client.retryDiaryMemorySync(.init(path: .init(entryId: entryId)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    // MARK: - Data 备份 / 导出 / 恢复 / 导入(完整自助闭环,异步 job 模式)

    /// 可恢复的备份列表(按文件名即日期降序)。
    public func listBackups() async throws -> [Components.Schemas.BackupInfoContract] {
        let output = try await client.getBackupList(.init())
        switch output {
        case let .ok(ok): return try ok.body.json.backups
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 导出任务历史记录（`downloadReady == true` 的记录可直接重新下载归档）。
    public func listExportHistory() async throws -> [Components.Schemas.ExportHistoryRecordContract] {
        let output = try await client.getExportHistory(.init())
        switch output {
        case let .ok(ok): return try ok.body.json.exports
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 从服务端指定备份快照恢复全部数据（破坏性覆盖；返回异步 job，轮询 `dataJobStatus`）。
    public func restoreBackup(filename: String) async throws -> Components.Schemas.RestoreStartResponseContract {
        let output = try await client.triggerRestore(.init(body: .json(.init(filename: filename))))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 上传本机 `.tar.gz`/`.tgz` 导出归档并覆盖导入当前账号的全部数据（同步执行）。
    public func importDataArchive(
        data: Data,
        filename: String,
        mode: String = "replace"
    ) async throws -> Components.Schemas.ImportSuccessResponseContract {
        let part = Components.Schemas.ImportUploadForm.file(.init(
            payload: .init(body: .init(data)),
            filename: filename
        ))
        let output = try await client.triggerImport(.init(
            query: .init(mode: mode),
            body: .multipartForm(MultipartBody([part]))
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 启动指定日期的备份 job(`targetDate` 为 YYYY-MM-DD)。返回 job 句柄,
    /// 轮询 `dataJobStatus` 直到 completed/failed;串行冲突 409。
    public func startBackup(targetDate: String) async throws -> Components.Schemas.BackupStartResponseContract {
        let output = try await client.triggerBackup(.init(body: .json(.init(targetDate: targetDate))))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 启动导出 job(无请求体)。完成后经 `downloadExport` 取 .tar.gz。
    public func startExport() async throws -> Components.Schemas.ExportStartResponseContract {
        let output = try await client.triggerExport(.init())
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 轮询 job 状态:`status` = pending/running/completed/failed,
    /// failed 时 `errorMessage` 带原因。
    public func dataJobStatus(jobId: String) async throws -> Components.Schemas.AsyncJobBackupStatusResponseContract {
        let output = try await client.getJobStatus(.init(path: .init(jobId: jobId)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 下载已完成的导出归档(.tar.gz 字节;job 未完成 400,文件缺失 404)。
    /// 与 mediaData 同款收集,防御性上限 500MB(与 import 上限对齐)。
    public func downloadExport(jobId: String) async throws -> Data {
        let output = try await client.downloadExport(.init(path: .init(jobId: jobId)))
        func collect(_ body: HTTPBody) async throws -> Data {
            var data = Data()
            for try await chunk in body {
                data.append(contentsOf: chunk)
                if data.count > 500 << 20 { throw APIError.http(statusCode: 413, code: nil, message: "导出文件过大", retryable: false) }
            }
            return data
        }
        switch output {
        case let .ok(ok): return try await collect(ok.body.applicationGzip)
        case let .partialContent(partial): return try await collect(partial.body.applicationGzip)
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    // MARK: - Prompts 模板 / 块(二期 A4,openapi-mvp.md §12)
    //
    // 层级:方案(scheme)→ 模板(template)→ 块(block)。手机端只做模板与块
    // 两层:角色直接绑 `prompt_template_id`(chat scope),不暴露 scheme 管理。
    // 默认模板(is_default)受保护:改/删 403,其块不可增删改,自定义先 duplicate。

    /// 我的模板列表(`scope` 过滤,如 "chat";首次 list 服务端自动补齐默认模板)。
    public func listPromptTemplates(
        scope: String? = nil,
        characterId: String? = nil
    ) async throws -> [Components.Schemas.PromptTemplateResponse] {
        let output = try await client.listTemplates(.init(query: .init(scope: scope, characterId: characterId)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 新建模板(名字 + scope;`characterId` 可同时绑定归属角色)。
    @discardableResult
    public func createPromptTemplate(
        name: String,
        scope: String = "chat",
        characterId: String? = nil
    ) async throws -> Components.Schemas.PromptTemplateResponse {
        let output = try await client.createTemplate(.init(body: .json(.init(
            characterId: characterId, name: name, scope: scope
        ))))
        switch output {
        case let .created(created): return try created.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 模板详情(含按 order_no 排序的块列表)。
    public func getPromptTemplate(id: String) async throws -> Components.Schemas.PromptTemplateDetailResponse {
        let output = try await client.getTemplate(.init(path: .init(templateId: id)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 重命名自定义模板（默认模板受保护返回 403）。
    @discardableResult
    public func updatePromptTemplate(
        id: String,
        name: String
    ) async throws -> Components.Schemas.PromptTemplateResponse {
        let output = try await client.updateTemplate(.init(
            path: .init(templateId: id),
            body: .json(.init(name: name))
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .forbidden(response): throw Self.mapError(try response.body.json, statusCode: 403)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 删除模板。默认模板 403;仍被角色绑定(直绑或经方案)404 之外的 403/409
    /// 由调用方按状态码给行内原因(契约:绑定中删除 409 在方案侧;模板侧被绑
    /// 同样拒绝,UI 以 bound_character_count 预先提示)。
    public func deletePromptTemplate(id: String) async throws {
        let output = try await client.deleteTemplate(.init(path: .init(templateId: id)))
        switch output {
        case .noContent(_): return
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .forbidden(response): throw Self.mapError(try response.body.json, statusCode: 403)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 复制模板(连块一起;副本名 "<name> (副本)",非默认)。
    @discardableResult
    public func duplicatePromptTemplate(id: String) async throws -> Components.Schemas.PromptTemplateDetailResponse {
        let output = try await client.duplicateTemplate(.init(path: .init(templateId: id)))
        switch output {
        case let .created(created): return try created.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 绑定此模板的角色(直绑或经方案;"X 个伙伴在用"明细)。
    public func listPromptTemplateBoundCharacters(id: String) async throws -> [Components.Schemas.CharacterResponse] {
        let output = try await client.getTemplateBoundCharacters(.init(path: .init(templateId: id)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 新建块。默认模板的块不可增(403)。
    @discardableResult
    public func createPromptBlock(
        templateId: String,
        title: String,
        content: String,
        role: String = "system",
        enabled: Bool = true,
        orderNo: Int? = nil
    ) async throws -> Components.Schemas.PromptBlockResponse {
        let output = try await client.createBlock(.init(
            path: .init(templateId: templateId),
            body: .json(.init(content: content, enabled: enabled, orderNo: orderNo.map(Int32.init), role: role, title: title))
        ))
        switch output {
        case let .created(created): return try created.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .forbidden(response): throw Self.mapError(try response.body.json, statusCode: 403)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 更新块(title/content/role/enabled/order_no 均可部分更新;未传保持)。
    /// 默认模板的块不可改(403)。
    @discardableResult
    public func updatePromptBlock(
        id: String,
        title: String? = nil,
        content: String? = nil,
        role: String? = nil,
        enabled: Bool? = nil,
        orderNo: Int? = nil
    ) async throws -> Components.Schemas.PromptBlockResponse {
        let output = try await client.updateBlock(.init(
            path: .init(blockId: id),
            body: .json(.init(
                content: content,
                enabled: enabled,
                orderNo: orderNo.map(Int32.init),
                role: role,
                title: title
            ))
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .forbidden(response): throw Self.mapError(try response.body.json, statusCode: 403)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 删除块。默认模板的块不可删(403)。
    public func deletePromptBlock(id: String) async throws {
        let output = try await client.deleteBlock(.init(path: .init(blockId: id)))
        switch output {
        case .noContent(_): return
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .forbidden(response): throw Self.mapError(try response.body.json, statusCode: 403)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 全量按新顺序提交块 id,返回重排后的完整列表(默认模板 403)。
    @discardableResult
    public func reorderPromptBlocks(
        templateId: String,
        blockIds: [String]
    ) async throws -> [Components.Schemas.PromptBlockResponse] {
        let output = try await client.reorderBlocks(.init(
            path: .init(templateId: templateId),
            body: .json(.init(blockIds: blockIds))
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .forbidden(response): throw Self.mapError(try response.body.json, statusCode: 403)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 统一变量目录(按 namespace 分组;`scope` 仅提示,不改变返回)。
    public func listPromptVariables(scope: String? = nil) async throws -> Components.Schemas.PromptVariableCatalogContracts {
        let output = try await client.listVariables(.init(query: .init(scope: scope)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 渲染预览:变量代换后的块 + 总字符数;`totalTokenEstimate` 是
    /// chars/4 启发估算,仅在有可用 model preset 上下文时给出(契约 §12)。
    public func renderPromptPreview(
        templateId: String,
        characterId: String? = nil,
        modelPresetId: String? = nil,
        variables: [String: String]? = nil
    ) async throws -> Components.Schemas.RenderPreviewResponse {
        let output = try await client.renderPreview(.init(body: .json(.init(
            characterId: characterId,
            modelPresetId: modelPresetId,
            templateId: templateId,
            variables: variables.map(Components.Schemas.RenderPreviewRequest.VariablesPayload.init)
        ))))
        switch output {
        case let .ok(ok): return try ok.body.json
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

    /// 服务端搜索单会话活跃分支消息。
    public func searchConversationMessages(
        conversationId: String,
        q: String,
        limit: Int32? = nil
    ) async throws -> Components.Schemas.ConversationMessageSearchResponse {
        let output = try await client.searchConversationMessages(.init(
            path: .init(conversationId: conversationId),
            query: .init(q: q, limit: limit.map(Int64.init))
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 珍藏 / 取消珍藏单条消息（写入 `chat_messages.metadata.bookmarked`）。
    @discardableResult
    public func setMessageBookmark(
        conversationId: String,
        messageId: String,
        bookmarked: Bool
    ) async throws -> Components.Schemas.StoredMessageResponse {
        let output = try await client.setMessageBookmark(.init(
            path: .init(conversationId: conversationId, messageId: messageId),
            body: .json(.init(bookmarked: bookmarked))
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 列出当前会话中已珍藏的消息（按创建时间倒序）。
    public func listBookmarkedMessages(
        conversationId: String,
        limit: Int32? = nil
    ) async throws -> Components.Schemas.ConversationBookmarksResponse {
        let output = try await client.listBookmarkedMessages(.init(
            path: .init(conversationId: conversationId),
            query: .init(limit: limit.map(Int64.init))
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 请求停止当前在途的聊天生成。返回服务端确认状态（`cancel_requested` / `cancelled` / 既有终态）。
    @discardableResult
    public func cancelRun(conversationId: String, assistantMessageId: String) async throws -> String {
        let output = try await client.cancelRun(.init(
            path: .init(conversationId: conversationId, assistantMessageId: assistantMessageId)
        ))
        switch output {
        case let .accepted(response): return try response.body.json.status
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

    /// 列出当前用户上传的全部媒体资产（游标分页 + 总数量/总字节数汇总）。
    public func listMedia(
        cursor: String? = nil,
        limit: Int32? = nil
    ) async throws -> Components.Schemas.MediaPageResponse {
        let output = try await client.listMediaAssets(.init(
            query: .init(cursor: cursor, limit: limit)
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 删除指定媒体资产（204）。
    public func deleteMedia(id: String) async throws {
        let output = try await client.deleteMedia(.init(path: .init(mediaId: id)))
        switch output {
        case .noContent(_): return
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 由媒体 id 拼展示 URL(与 Web 端 `getMediaUrl` 一致:`{base}/api/v1/media/{id}`),
    /// 用于写入 `avatar_url` 等字段。
    public func mediaURL(forMediaId id: String) -> URL {
        baseURL.appending(path: "api/v1/media/\(id)")
    }

    /// Rust 契约以 */* 声明实际媒体 MIME；生成客户端共用认证与响应隔离。
    public func mediaData(id: String) async throws -> Data {
        let output = try await client.serveMediaFile(.init(path: .init(mediaId: id)))
        func collect(_ body: HTTPBody) async throws -> Data {
            var data = Data()
            for try await chunk in body { data.append(contentsOf: chunk) }
            return data
        }
        switch output {
        case let .ok(response): return try await collect(response.body.any)
        case let .partialContent(response): return try await collect(response.body.any)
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

    /// 记忆列表（支持可选服务端搜索 `q` 与类型/来源/状态筛选）。
    /// 上游可能夹带已作废(state = invalidated)的条目,调用方按需过滤。
    public func listMemories(
        characterId: String,
        limit: Int32? = nil,
        offset: Int32? = nil,
        q: String? = nil,
        types: [String]? = nil,
        tags: [String]? = nil,
        tagsMatch: String? = nil,
        status: String? = nil
    ) async throws -> Components.Schemas.MemoryListResponse {
        let joinedTypes = types?.filter { !$0.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }
        let joinedTags = tags?.filter { !$0.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }
        let output = try await client.listMemories(.init(
            path: .init(characterId: characterId),
            query: .init(
                q: q,
                types: (joinedTypes?.isEmpty == false) ? joinedTypes?.joined(separator: ",") : nil,
                tags: (joinedTags?.isEmpty == false) ? joinedTags?.joined(separator: ",") : nil,
                tagsMatch: tagsMatch,
                status: status,
                limit: limit,
                offset: offset
            )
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

    /// 恢复已作废的记忆(PATCH `state: valid`)。
    public func restoreMemory(characterId: String, memoryId: String) async throws {
        let output = try await client.updateMemory(.init(
            path: .init(characterId: characterId, resourceId: memoryId),
            body: .json(.init(state: "valid"))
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

    /// 语义回忆/综合回忆(`mode`: `"reflect"` 或 `"recall"`)。
    public func queryMemory(
        characterId: String,
        query: String,
        mode: String = "reflect",
        profileId: String? = nil,
        maxTokens: Int32? = nil
    ) async throws -> Components.Schemas.MemoryQueryResponse {
        let output = try await client.queryMemory(.init(
            path: .init(characterId: characterId),
            body: .json(.init(
                maxTokens: maxTokens,
                mode: mode,
                profileId: profileId,
                query: query
            ))
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .serviceUnavailable(response): throw Self.mapError(try response.body.json, statusCode: 503)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 获取关系画像(Mental Models)列表。
    public func listMentalModels(
        characterId: String,
        detail: String? = nil,
        limit: Int32? = nil,
        offset: Int32? = nil
    ) async throws -> Components.Schemas.MentalModelListResponse {
        let output = try await client.listMentalModels(.init(
            path: .init(characterId: characterId),
            query: .init(detail: detail, limit: limit, offset: offset)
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

    /// 新建关系画像(Mental Model)。
    public func createMentalModel(
        characterId: String,
        name: String,
        sourceQuery: String,
        tags: [String]? = nil,
        maxTokens: Int32? = nil
    ) async throws -> Components.Schemas.MentalModelItem {
        let output = try await client.createMentalModel(.init(
            path: .init(characterId: characterId),
            body: .json(.init(
                maxTokens: maxTokens,
                name: name,
                sourceQuery: sourceQuery,
                tags: tags
            ))
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .serviceUnavailable(response): throw Self.mapError(try response.body.json, statusCode: 503)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 编辑关系画像(Mental Model);未传字段保持原值。
    public func updateMentalModel(
        characterId: String,
        mentalModelId: String,
        name: String? = nil,
        sourceQuery: String? = nil,
        tags: [String]? = nil,
        maxTokens: Int32? = nil
    ) async throws -> Components.Schemas.MentalModelItem {
        let output = try await client.updateMentalModel(.init(
            path: .init(characterId: characterId, resourceId: mentalModelId),
            body: .json(.init(
                maxTokens: maxTokens,
                name: name,
                sourceQuery: sourceQuery,
                tags: tags
            ))
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .serviceUnavailable(response): throw Self.mapError(try response.body.json, statusCode: 503)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 删除关系画像(Mental Model)。
    public func deleteMentalModel(characterId: String, mentalModelId: String) async throws {
        let output = try await client.deleteMentalModel(.init(
            path: .init(characterId: characterId, resourceId: mentalModelId)
        ))
        switch output {
        case .ok(_): return
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .serviceUnavailable(response): throw Self.mapError(try response.body.json, statusCode: 503)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 触发刷新指定关系画像(Mental Model)。
    @discardableResult
    public func refreshMentalModel(
        characterId: String,
        mentalModelId: String
    ) async throws -> Components.Schemas.MentalModelRefreshResponse {
        let output = try await client.refreshMentalModel(.init(
            path: .init(characterId: characterId, resourceId: mentalModelId)
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .serviceUnavailable(response): throw Self.mapError(try response.body.json, statusCode: 503)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 获取异步记忆操作列表。
    public func listMemoryOperations(
        characterId: String,
        status: String? = nil,
        type: String? = nil,
        limit: Int32? = nil,
        offset: Int32? = nil
    ) async throws -> Components.Schemas.MemoryOperationListResponse {
        let output = try await client.listOperations(.init(
            path: .init(characterId: characterId),
            query: .init(status: status, _type: type, limit: limit, offset: offset)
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

    /// 查询单条异步记忆操作状态。
    public func getMemoryOperation(
        characterId: String,
        operationId: String
    ) async throws -> Components.Schemas.MemoryOperationItem {
        let output = try await client.getOperation(.init(
            path: .init(characterId: characterId, resourceId: operationId)
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .serviceUnavailable(response): throw Self.mapError(try response.body.json, statusCode: 503)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 重试失败的异步记忆操作。
    @discardableResult
    public func retryMemoryOperation(
        characterId: String,
        operationId: String
    ) async throws -> Components.Schemas.MemoryOperationItem {
        let output = try await client.retryOperation(.init(
            path: .init(characterId: characterId, resourceId: operationId)
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .serviceUnavailable(response): throw Self.mapError(try response.body.json, statusCode: 503)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 修改/纠偏一条事实记忆正文（PATCH `text`；observation 派生记忆上游会以 400 拒绝）。
    public func updateMemoryText(characterId: String, memoryId: String, text: String) async throws {
        let output = try await client.updateMemory(.init(
            path: .init(characterId: characterId, resourceId: memoryId),
            body: .json(.init(text: text))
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

    /// 「告诉 TA 要记住的事」:手动写入一条记忆。202 已受理,retain 异步进行
    /// (返回 operation_id 可供 operations 端点轮询;客户端不轮询,延迟刷新列表即可)。
    /// 记忆归因 `userProfileId`(当前身份),tags 打 `profile:{id}` / `source:manual`。
    @discardableResult
    public func createManualMemory(
        characterId: String,
        content: String,
        userProfileId: String
    ) async throws -> String {
        let output = try await client.createManualMemory(.init(
            path: .init(characterId: characterId),
            body: .json(.init(content: content, userProfileId: userProfileId))
        ))
        switch output {
        case let .accepted(ok): return try ok.body.json.operationId
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .serviceUnavailable(response): throw Self.mapError(try response.body.json, statusCode: 503)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    // MARK: - Settings / Profile

    /// 编辑个人资料(P8 + 三期):改名 / 时区 / Bark 推送配置;未传字段保持原值。
    /// `clearBarkUrl = true` 发送显式 `null` 清空推送链接;地址校验在服务端
    /// (仅 https、拒绝内网目标),非法值 422。
    @discardableResult
    public func updateMe(
        username: String? = nil,
        timezone: String? = nil,
        displaySettings: Components.Schemas.DisplaySettings? = nil,
        barkUrl: String? = nil,
        barkEnabled: Bool? = nil,
        barkNotifyChat: Bool? = nil,
        clearBarkUrl: Bool = false
    ) async throws -> Components.Schemas.UserResponse {
        let nullKeys: Set<String> = clearBarkUrl ? ["bark_url"] : []
        let output = try await ExplicitNullPatchContext.$nullKeys.withValue(nullKeys) {
            try await client.updateMe(.init(body: .json(.init(
                barkEnabled: barkEnabled,
                barkNotifyChat: barkNotifyChat,
                barkUrl: clearBarkUrl ? nil : barkUrl,
                displaySettings: displaySettings,
                timezone: timezone,
                username: username
            ))))
        }
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    @discardableResult
    public func updateDisplaySettings(
        _ displaySettings: Components.Schemas.DisplaySettings
    ) async throws -> Components.Schemas.UserResponse {
        try await updateMe(displaySettings: displaySettings)
    }

    /// 发一条测试 Bark 推送(设置页闭环):未配置/停用 409,地址非法 422,
    /// 网关失败 502(服务端不可达包装为 5xx)。
    public func testBark() async throws {
        let output = try await client.testBark(.init())
        switch output {
        case .ok(_): return
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .badGateway(response): throw Self.mapError(try response.body.json, statusCode: 502)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 当前聊天模型(P8 只读展示):取 main_chat 的有效指派;
    /// `model` 为 nil 表示未配置。
    public func currentChatModel() async throws -> Components.Schemas.SettingsModelResponse {
        try await taskModel(taskType: "main_chat")
    }

    /// 批量读取全部任务模型配置（单次往返）。
    public func listTaskModels() async throws -> [Components.Schemas.SettingsModelResponse] {
        let output = try await client.listSettingsModels(.init())
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    public func taskModel(taskType: String) async throws -> Components.Schemas.SettingsModelResponse {
        let output = try await client.getSettingsModel(.init(path: .init(taskType: taskType)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    public func updateTaskModel(taskType: String, assignmentMode: String, modelPresetId: String?,
                               generationConfig: Components.Schemas.SettingsGenerationConfig) async throws -> Components.Schemas.SettingsModelResponse {
        let output = try await client.updateSettingsModel(.init(path: .init(taskType: taskType), body: .json(.init(
            assignmentMode: assignmentMode, generationConfig: generationConfig, modelPresetId: modelPresetId
        ))))
        switch output {
        case let .ok(response): return try response.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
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

    /// 新建身份(身份体系波 B,设置页「身份管理」)。新建的身份永远不是默认
    /// (后端固定 is_default=false);要默认就走 setDefaultUserProfile。
    /// 支持设置头像、自我介绍、签名与生日（YYYY-MM-DD）。
    @discardableResult
    public func createUserProfile(
        username: String,
        avatarUrl: String? = nil,
        persona: String? = nil,
        signature: String? = nil,
        birthday: String? = nil
    ) async throws -> Components.Schemas.UserProfileResponse {
        let output = try await client.createProfile(.init(body: .json(.init(
            avatarUrl: avatarUrl,
            birthday: birthday,
            persona: persona,
            signature: signature,
            username: username
        ))))
        switch output {
        case let .created(created): return try created.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 编辑身份（改名 / 头像 / 自我介绍 / 签名 / 生日）；`clear* = true` 发送显式 `null` 清空对应字段。
    @discardableResult
    public func updateUserProfile(
        id: String,
        username: String? = nil,
        avatarUrl: String? = nil,
        persona: String? = nil,
        signature: String? = nil,
        birthday: String? = nil,
        clearAvatar: Bool = false,
        clearPersona: Bool = false,
        clearSignature: Bool = false,
        clearBirthday: Bool = false
    ) async throws -> Components.Schemas.UserProfileResponse {
        var nullKeys: Set<String> = []
        if clearAvatar { nullKeys.insert("avatar_url") }
        if clearPersona { nullKeys.insert("persona") }
        if clearSignature { nullKeys.insert("signature") }
        if clearBirthday { nullKeys.insert("birthday") }
        let output = try await ExplicitNullPatchContext.$nullKeys.withValue(nullKeys) {
            try await client.updateProfile(.init(
                path: .init(profileId: id),
                body: .json(.init(
                    avatarUrl: clearAvatar ? nil : avatarUrl,
                    birthday: clearBirthday ? nil : birthday,
                    persona: clearPersona ? nil : persona,
                    signature: clearSignature ? nil : signature,
                    username: username
                ))
            ))
        }
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 删除身份(不做级联,§7)。409 = 默认身份 / 最后一个身份 / 仍绑会话,
    /// UI 侧在发起前已按同规则禁用按钮并引导逐个删会话,409 只作兜底。
    public func deleteUserProfile(id: String) async throws {
        let output = try await client.deleteProfile(.init(path: .init(profileId: id)))
        switch output {
        case .noContent(_): return
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 设为默认身份(同事务内把旧默认降级)。仅服务端兜底语义:
    /// 「当前身份」仍是客户端状态(IdentityStore),不随默认身份变化。
    @discardableResult
    public func setDefaultUserProfile(id: String) async throws -> Components.Schemas.UserProfileResponse {
        let output = try await client.setDefault(.init(path: .init(profileId: id)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    // MARK: - Moments(三期,动态 feed)

    /// 动态信息流(cursor 分页,newest first;`characterId` 过滤单伙伴,
    /// 伙伴主页复用同一列表)。互动数据(评论 / 计数 / user_liked)由 feed
    /// 内嵌返回;TA 的回复异步生成,评论后用 listMomentInteractions 补拉。
    public func momentsFeed(
        characterId: String? = nil,
        cursor: String? = nil,
        limit: Int64? = nil
    ) async throws -> Components.Schemas.MomentFeedResponse {
        let output = try await client.getMomentsFeed(.init(query: .init(characterId: characterId, cursor: cursor, limit: limit)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 提交持久任务。调用方保存任务 id;离页后从服务端查询原任务。
    @discardableResult
    public func generateMoment(
        characterId: String,
        triggerType: String = "manual",
        idempotencyKey: String
    ) async throws -> Components.Schemas.SocialGenerationTask {
        let output = try await client.generateMoment(.init(headers: .init(idempotencyKey: idempotencyKey), body: .json(.init(characterId: characterId, triggerType: triggerType))))
        switch output {
        case let .accepted(response): return try response.body.json
        case let .badRequest(response): throw Self.mapError(try response.body.json, statusCode: 400)
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 保存评论并返回回复任务；调用方持久保存 idempotencyKey 以重放同一请求。
    @discardableResult
    public func commentOnMoment(
        momentId: String,
        content: String,
        userProfileId: String,
        idempotencyKey: String
    ) async throws -> Components.Schemas.MomentInteractionResponse {
        let output = try await client.commentOnMoment(.init(
            path: .init(momentId: momentId),
            headers: .init(idempotencyKey: idempotencyKey),
            body: .json(.init(content: content, userProfileId: userProfileId))
        ))
        switch output {
        case let .created(created): return try created.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 单条动态的互动列表(评论 + 点赞记录;调用方自行过滤 comment)。
    /// 回复任务完成后读取确认的互动内容。
    public func listMomentInteractions(momentId: String) async throws -> [Components.Schemas.MomentInteractionResponse] {
        let output = try await client.listInteractions(.init(path: .init(momentId: momentId)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 用户主动发一条双向动态（支持最多 9 张已上传图片）。
    @discardableResult
    public func createUserMoment(
        characterId: String,
        content: String,
        mediaAssetIds: [String]? = nil,
        userProfileId: String? = nil
    ) async throws -> Components.Schemas.MomentResponse {
        let output = try await client.createUserMoment(.init(
            body: .json(.init(
                characterId: characterId,
                content: content,
                mediaAssetIds: mediaAssetIds,
                userProfileId: userProfileId
            ))
        ))
        switch output {
        case let .created(created): return try created.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 删除指定动态（204 No Content，级联删除媒体与互动）。
    public func deleteMoment(momentId: String) async throws {
        let output = try await client.deleteMoment(.init(path: .init(momentId: momentId)))
        switch output {
        case .noContent: return
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 删除指定动态互动/评论（204 No Content）。
    public func deleteMomentInteraction(momentId: String, interactionId: String) async throws {
        let output = try await client.deleteMomentInteraction(.init(
            path: .init(momentId: momentId, interactionId: interactionId)
        ))
        switch output {
        case .noContent: return
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 提交目标状态，同一目标重试不会反转点赞。
    @discardableResult
    public func setMomentLike(momentId: String, liked: Bool) async throws -> Bool {
        let output = try await client.setMomentLike(.init(path: .init(momentId: momentId), body: .json(.init(liked: liked))))
        switch output {
        case let .ok(ok): return try ok.body.json.liked
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    // MARK: - Stickers(三期,贴纸库)

    /// 我的贴纸包列表(按创建时间)。
    public func listStickerPacks() async throws -> [Components.Schemas.StickerPackResponse] {
        let output = try await client.listPacks(.init())
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 单个贴纸包(含包内贴纸,按创建时间)。
    public func getStickerPack(id: String) async throws -> Components.Schemas.StickerPackWithStickers {
        let output = try await client.getPack(.init(path: .init(packId: id)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 建贴纸包(名字必填)。
    @discardableResult
    public func createStickerPack(name: String, coverUrl: String? = nil) async throws -> Components.Schemas.StickerPackResponse {
        let output = try await client.createPack(.init(body: .json(.init(coverUrl: coverUrl, name: name))))
        switch output {
        case let .created(created): return try created.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 改贴纸包(名字;未传保持)。
    @discardableResult
    public func updateStickerPack(id: String, name: String? = nil) async throws -> Components.Schemas.StickerPackResponse {
        let output = try await client.updatePack(.init(
            path: .init(packId: id),
            body: .json(.init(name: name))
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 删贴纸包(连带包内贴纸记录;媒体资产不动)。
    public func deleteStickerPack(id: String) async throws {
        let output = try await client.deletePack(.init(path: .init(packId: id)))
        switch output {
        case .noContent(_): return
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 加贴纸进包(媒体已上传;tags 空格分隔,搜索/匹配用)。
    @discardableResult
    public func addSticker(packId: String, mediaAssetId: String, tags: String) async throws -> Components.Schemas.StickerResponse {
        let output = try await client.addSticker(.init(
            path: .init(packId: packId),
            body: .json(.init(mediaAssetId: mediaAssetId, tags: tags))
        ))
        switch output {
        case let .created(created): return try created.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .contentTooLarge(response): throw Self.mapError(try response.body.json, statusCode: 413)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 改贴纸标签(未传保持)。
    @discardableResult
    public func updateStickerTags(id: String, tags: String) async throws -> Components.Schemas.StickerResponse {
        let output = try await client.updateSticker(.init(
            path: .init(stickerId: id),
            body: .json(.init(tags: tags))
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 删贴纸。
    public func deleteSticker(id: String) async throws {
        let output = try await client.deleteSticker(.init(path: .init(stickerId: id)))
        switch output {
        case .noContent(_): return
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 用 vision 模型给图片生成贴纸标签(加贴纸时的自动打标;依赖 vision
    /// 模型配置,409 = 模型不可用,调用方可降级为手填)。
    public func autoTagSticker(mediaAssetId: String, locale: String = "zh-CN") async throws -> [String] {
        let output = try await client.autoTag(.init(body: .json(.init(locale: locale, mediaAssetId: mediaAssetId))))
        switch output {
        case let .ok(ok): return try ok.body.json.tags
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 按标签搜索我的贴纸(跨包,创建时间升序;空关键词 422)。
    public func searchStickers(q: String) async throws -> [Components.Schemas.StickerResponse] {
        let output = try await client.searchStickers(.init(query: .init(q: q)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 关键词最佳匹配贴纸(204 = 无匹配,返回 nil)。
    public func matchSticker(keyword: String) async throws -> Components.Schemas.StickerMatchResult? {
        let output = try await client.matchSticker(.init(query: .init(keyword: keyword)))
        switch output {
        case let .ok(ok): return try ok.body.json
        case .noContent(_): return nil
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    // MARK: - Calendar(三期,日历 / 纪念日)

    /// 月历项:内置节日(festivals_enabled 时并入)+ 纪念日(带惰性刷新的
    /// 记忆同步状态)。year 1900-2100,month 1-12。
    public func calendarMonth(
        characterId: String,
        year: Int32,
        month: Int32
    ) async throws -> Components.Schemas.CalendarMonthResponse {
        let output = try await client.getCalendarMonth(.init(
            path: .init(characterId: characterId),
            query: .init(year: year, month: month)
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 新建纪念日(title 1-200 字;date 为 YYYY-MM-DD;记忆开启时异步同步)。
    @discardableResult
    public func createAnniversary(
        characterId: String,
        title: String,
        date: String,
        note: String? = nil
    ) async throws -> Components.Schemas.AnniversaryResponse {
        let output = try await client.createAnniversary(.init(
            path: .init(characterId: characterId),
            body: .json(.init(date: date, note: note, title: title))
        ))
        switch output {
        case let .created(created): return try created.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 改纪念日(未传字段保持原值;`clearNote = true` 发送显式 `null` 清空备注)。
    @discardableResult
    public func updateAnniversary(
        characterId: String,
        eventId: String,
        title: String? = nil,
        date: String? = nil,
        note: String? = nil,
        clearNote: Bool = false
    ) async throws -> Components.Schemas.AnniversaryResponse {
        let nullKeys: Set<String> = clearNote ? ["note"] : []
        let effectiveNote = clearNote ? nil : note
        let output = try await ExplicitNullPatchContext.$nullKeys.withValue(nullKeys) {
            try await client.updateAnniversary(.init(
                path: .init(characterId: characterId, eventId: eventId),
                body: .json(.init(date: date, note: effectiveNote, title: title))
            ))
        }
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .unprocessableContent(response): throw Self.mapError(try response.body.json, statusCode: 422)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 删纪念日(记忆文档删除尽力而为)。
    public func deleteAnniversary(characterId: String, eventId: String) async throws {
        let output = try await client.deleteAnniversary(.init(
            path: .init(characterId: characterId, eventId: eventId)
        ))
        switch output {
        case .noContent(_): return
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    /// 重试失败的纪念日记忆同步(409 = 记忆关闭 / 无可重试)。
    @discardableResult
    public func retryAnniversaryMemorySync(
        characterId: String,
        eventId: String
    ) async throws -> Components.Schemas.AnniversaryResponse {
        let output = try await client.retryAnniversaryMemorySync(.init(
            path: .init(characterId: characterId, eventId: eventId)
        ))
        switch output {
        case let .ok(ok): return try ok.body.json
        case let .unauthorized(response): throw Self.mapError(try response.body.json, statusCode: 401)
        case let .notFound(response): throw Self.mapError(try response.body.json, statusCode: 404)
        case let .conflict(response): throw Self.mapError(try response.body.json, statusCode: 409)
        case let .undocumented(statusCode, payload): throw try await Self.mapUndocumented(statusCode: statusCode, payload: payload)
        }
    }

    // MARK: - Error reports(意见反馈,P8)

    /// 提交意见反馈(问题描述 + 自动附版本/系统信息,经 context 上送)。
    public func createErrorReport(
        message: String,
        path: String? = nil,
        context: [String: String]? = nil,
        source: String = "ios"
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
            path: path,
            source: source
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
        // AuthMiddleware 在 refresh 失败时下发的合成 401(哨兵 code,见
        // AuthMiddleware.sessionExpiredUnauthorized):映射为 .unauthenticated,
        // 让各数据层的 catch APIError.unauthenticated 正常命中(中间件直接抛错
        // 会被 OpenAPIRuntime 包成 ClientError,catch 匹配不到)。
        if statusCode == 401, body.code == "auth_session_expired" {
            return .unauthenticated
        }
        return .http(statusCode: statusCode, code: body.code, message: body.message, retryable: body.retryable)
    }

    static func mapUndocumented(statusCode: Int, payload: OpenAPIRuntime.UndocumentedPayload) async throws -> APIError {
        let retryable = statusCode >= 500 || statusCode == 429
        guard let body = payload.body else {
            return .http(statusCode: statusCode, code: nil, message: "HTTP \(statusCode):响应缺少错误信息", retryable: retryable)
        }
        var data = Data()
        for try await chunk in body { data.append(contentsOf: chunk) }
        let errorBody: UndocumentedErrorBody
        do {
            errorBody = try JSONDecoder().decode(UndocumentedErrorBody.self, from: data)
        } catch {
            return .http(statusCode: statusCode, code: nil, message: "HTTP \(statusCode):错误响应不符合 JSON 契约", retryable: retryable)
        }
        // 与 mapError 保持一致：未在 OpenAPI 声明 401 响应的接口会落入 undocumented，
        // 仍需识别 AuthMiddleware 下发的合成 401 哨兵 code（auth_session_expired）。
        if statusCode == 401, errorBody.code == "auth_session_expired" {
            return .unauthenticated
        }
        guard let message = errorBody.message, !message.isEmpty else {
            return .http(statusCode: statusCode, code: errorBody.code, message: "HTTP \(statusCode):错误响应缺少 message 字段", retryable: errorBody.retryable ?? retryable)
        }
        return .http(statusCode: statusCode, code: errorBody.code, message: message, retryable: errorBody.retryable ?? retryable)
    }

    private struct UndocumentedErrorBody: Decodable {
        let code: String?
        let message: String?
        let retryable: Bool?
    }
}
