import Foundation
import HTTPTypes
import OpenAPIRuntime
import XCTest
@testable import Networking

final class ClientParityTests: XCTestCase {
    func testExplicitNullPatchEncodingOmitsNilByDefaultAndSerializesExplicitNulls() throws {
        let anniversaryDefault = try JSONSerialization.jsonObject(
            with: JSONEncoder().encode(Components.Schemas.AnniversaryUpdate(title: "相遇日"))
        ) as? [String: Any]
        XCTAssertEqual(anniversaryDefault?["title"] as? String, "相遇日")
        XCTAssertNil(anniversaryDefault?["note"])
        XCTAssertFalse(anniversaryDefault?.keys.contains("note") ?? true)

        let anniversaryCleared = try ExplicitNullPatchContext.$nullKeys.withValue(["note"]) {
            try JSONSerialization.jsonObject(
                with: JSONEncoder().encode(Components.Schemas.AnniversaryUpdate(note: nil, title: "相遇日"))
            ) as? [String: Any]
        }
        XCTAssertTrue(anniversaryCleared?["note"] is NSNull)

        let profileCleared = try ExplicitNullPatchContext.$nullKeys.withValue(["avatar_url", "birthday", "signature"]) {
            try JSONSerialization.jsonObject(
                with: JSONEncoder().encode(Components.Schemas.UserProfileUpdate(username: "小明"))
            ) as? [String: Any]
        }
        XCTAssertEqual(profileCleared?["username"] as? String, "小明")
        XCTAssertTrue(profileCleared?["avatar_url"] is NSNull)
        XCTAssertTrue(profileCleared?["birthday"] is NSNull)
        XCTAssertTrue(profileCleared?["signature"] is NSNull)
        XCTAssertFalse(profileCleared?.keys.contains("persona") ?? true)

        let characterCleared = try ExplicitNullPatchContext.$nullKeys.withValue(["avatar_url"]) {
            try JSONSerialization.jsonObject(
                with: JSONEncoder().encode(Components.Schemas.CharacterUpdateRequest(festivalsEnabled: false))
            ) as? [String: Any]
        }
        XCTAssertEqual(characterCleared?["festivals_enabled"] as? Bool, false)
        XCTAssertTrue(characterCleared?["avatar_url"] is NSNull)

        let userDefault = try JSONSerialization.jsonObject(
            with: JSONEncoder().encode(Components.Schemas.UserUpdate(barkEnabled: false, barkUrl: nil))
        ) as? [String: Any]
        XCTAssertEqual(userDefault?["bark_enabled"] as? Bool, false)
        XCTAssertFalse(userDefault?.keys.contains("bark_url") ?? true)

        let userBarkCleared = try ExplicitNullPatchContext.$nullKeys.withValue(["bark_url"]) {
            try JSONSerialization.jsonObject(
                with: JSONEncoder().encode(Components.Schemas.UserUpdate(barkEnabled: false, barkUrl: nil))
            ) as? [String: Any]
        }
        XCTAssertEqual(userBarkCleared?["bark_enabled"] as? Bool, false)
        XCTAssertTrue(userBarkCleared?["bark_url"] is NSNull)
    }

    func testUpdateMeClearBarkUrlSendsExplicitNullAndOmitsWhenFalse() async throws {
        let baseURL = try XCTUnwrap(URL(string: "https://example.invalid"))
        let tokens = TokenStore(storage: InMemoryRefreshTokenStorage())
        try await tokens.setTokens(.init(accessToken: "valid-access", refreshToken: "valid-refresh"))
        let session = AuthSession(tokenStore: tokens) { _ in
            XCTFail("200 updateMe must not trigger refresh")
            throw APIError.unauthenticated
        }

        final class BodyBox: @unchecked Sendable {
            private let lock = NSLock()
            var bodies: [Data] = []
            func append(_ data: Data?) {
                lock.withLock {
                    if let data { bodies.append(data) }
                }
            }
            func snapshot() -> [Data] { lock.withLock { bodies } }
        }
        let captured = BodyBox()

        let transport = CapturingTransport { _, body, operationID in
            XCTAssertEqual(operationID, "update_me")
            captured.append(body)
            let decoded = body.flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] }
            let returnedBarkUrl: String
            if let value = decoded?["bark_url"] {
                if value is NSNull {
                    returnedBarkUrl = "null"
                } else if let str = value as? String {
                    returnedBarkUrl = "\"\(str)\""
                } else {
                    returnedBarkUrl = "null"
                }
            } else {
                returnedBarkUrl = "\"https://api.day.app/existing\""
            }
            let barkEnabled = (decoded?["bark_enabled"] as? Bool) ?? false
            let barkNotifyChat = (decoded?["bark_notify_chat"] as? Bool) ?? true
            let json = """
            {
              "id": "u1",
              "email": "u@example.com",
              "username": "alice",
              "timezone": "Asia/Shanghai",
              "display_settings": {"font_scale": "md", "chat_timestamp_format": "time_only", "theme_preset": "warm_gold"},
              "status": "active",
              "role": "user",
              "last_online_at": null,
              "bark_url": \(returnedBarkUrl),
              "bark_enabled": \(barkEnabled ? "true" : "false"),
              "bark_notify_chat": \(barkNotifyChat ? "true" : "false")
            }
            """
            var headers = HTTPFields()
            headers.append(HTTPField(name: .contentType, value: "application/json"))
            return (HTTPResponse(status: .ok, headerFields: headers), HTTPBody(Data(json.utf8)))
        }

        let client = BlackBoxClient(
            baseURL: baseURL,
            session: session,
            client: Client(
                serverURL: baseURL,
                configuration: .init(dateTranscoder: LenientISO8601DateTranscoder()),
                transport: transport,
                middlewares: [AuthMiddleware(session: session)]
            )
        )

        // 1. clearBarkUrl: true sends explicit "bark_url": null
        let cleared = try await client.updateMe(
            barkUrl: nil,
            barkEnabled: false,
            barkNotifyChat: true,
            clearBarkUrl: true
        )
        XCTAssertNil(cleared.barkUrl)
        XCTAssertFalse(cleared.barkEnabled)

        // 2. clearBarkUrl: false with barkUrl: nil omits "bark_url"
        let omitted = try await client.updateMe(
            barkUrl: nil,
            barkEnabled: false,
            barkNotifyChat: true,
            clearBarkUrl: false
        )
        XCTAssertEqual(omitted.barkUrl, "https://api.day.app/existing")

        // 3. clearBarkUrl: true overrides even a non-nil barkUrl argument
        let forceCleared = try await client.updateMe(
            barkUrl: "https://api.day.app/should-be-ignored",
            barkEnabled: false,
            clearBarkUrl: true
        )
        XCTAssertNil(forceCleared.barkUrl)

        let bodies = captured.snapshot()
        XCTAssertEqual(bodies.count, 3)

        let firstJSON = try XCTUnwrap(JSONSerialization.jsonObject(with: bodies[0]) as? [String: Any])
        XCTAssertTrue(firstJSON["bark_url"] is NSNull, "Expected explicit JSON null for bark_url when clearBarkUrl is true")
        XCTAssertEqual(firstJSON["bark_enabled"] as? Bool, false)
        XCTAssertEqual(firstJSON["bark_notify_chat"] as? Bool, true)

        let secondJSON = try XCTUnwrap(JSONSerialization.jsonObject(with: bodies[1]) as? [String: Any])
        XCTAssertFalse(secondJSON.keys.contains("bark_url"), "Expected bark_url to be omitted when clearBarkUrl is false and barkUrl is nil")
        XCTAssertEqual(secondJSON["bark_enabled"] as? Bool, false)

        let thirdJSON = try XCTUnwrap(JSONSerialization.jsonObject(with: bodies[2]) as? [String: Any])
        XCTAssertTrue(thirdJSON["bark_url"] is NSNull, "Expected explicit JSON null for bark_url when clearBarkUrl is true")
    }

    func testReasoningMessagePartExtraction() throws {
        let reasoning = Components.Schemas.MessagePart.reasoning("先分析一下上下文")
        let reply = Components.Schemas.MessagePart.text("晚安！")
        XCTAssertEqual(reasoning.reasoningValue, "先分析一下上下文")
        XCTAssertNil(reasoning.textValue)
        XCTAssertNil(reply.reasoningValue)
        XCTAssertEqual(reply.textValue, "晚安！")

        let stored = Components.Schemas.StoredMessageResponse(
            conversationId: "c1",
            createdAt: Date(timeIntervalSince1970: 0),
            formatVersion: 1,
            id: "m1",
            metadata: try OpenAPIValueContainer(),
            parentId: nil,
            parts: [reasoning, reply],
            role: "assistant",
            status: "complete",
            updatedAt: Date(timeIntervalSince1970: 0)
        )
        XCTAssertEqual(stored.reasoningContent, "先分析一下上下文")
        XCTAssertEqual(stored.textContent, "晚安！")
    }

    func testChangePasswordRotatesTokensWithoutBumpingSessionGeneration() async throws {
        let baseURL = try XCTUnwrap(URL(string: "https://example.invalid"))
        let tokens = TokenStore(storage: InMemoryRefreshTokenStorage())
        try await tokens.setTokens(.init(accessToken: "old-access", refreshToken: "old-refresh"))
        let originalSessionGen = await tokens.sessionGeneration

        let session = AuthSession(tokenStore: tokens) { _ in
            XCTFail("200 change-password must not trigger refresh")
            throw APIError.unauthenticated
        }
        let transport = CapturingTransport { _, _, _ in
            let json = #"{"access_token":"new-access","refresh_token":"new-refresh","token_type":"bearer"}"#
            var headers = HTTPFields()
            headers.append(HTTPField(name: .contentType, value: "application/json"))
            return (HTTPResponse(status: .ok, headerFields: headers), HTTPBody(Data(json.utf8)))
        }
        let client = BlackBoxClient(
            baseURL: baseURL,
            session: session,
            client: Client(
                serverURL: baseURL,
                configuration: .init(dateTranscoder: LenientISO8601DateTranscoder()),
                transport: transport,
                middlewares: [AuthMiddleware(session: session)]
            )
        )

        try await client.changePassword(currentPassword: "old-password", newPassword: "new-password")

        let currentAccess = await tokens.currentAccessToken
        let currentRefresh = try await tokens.currentRefreshToken()
        let currentSessionGen = await tokens.sessionGeneration
        XCTAssertEqual(currentAccess, "new-access")
        XCTAssertEqual(currentRefresh, "new-refresh")
        XCTAssertEqual(currentSessionGen, originalSessionGen)
    }

    func testChangePasswordInvalidCurrentPasswordDoesNotTriggerRefresh() async throws {
        let baseURL = try XCTUnwrap(URL(string: "https://example.invalid"))
        let tokens = TokenStore(storage: InMemoryRefreshTokenStorage())
        try await tokens.setTokens(.init(accessToken: "valid-access", refreshToken: "valid-refresh"))

        let session = AuthSession(tokenStore: tokens) { _ in
            XCTFail("invalid_current_password 401 must not trigger refresh")
            throw APIError.unauthenticated
        }
        let transport = CapturingTransport { _, _, _ in
            let json = #"{"code":"invalid_current_password","message":"Current password is incorrect","request_id":"req-1","retryable":false,"detail":"Current password is incorrect"}"#
            var headers = HTTPFields()
            headers.append(HTTPField(name: .contentType, value: "application/json"))
            return (HTTPResponse(status: .unauthorized, headerFields: headers), HTTPBody(Data(json.utf8)))
        }
        let client = BlackBoxClient(
            baseURL: baseURL,
            session: session,
            client: Client(
                serverURL: baseURL,
                configuration: .init(dateTranscoder: LenientISO8601DateTranscoder()),
                transport: transport,
                middlewares: [AuthMiddleware(session: session)]
            )
        )

        do {
            try await client.changePassword(currentPassword: "wrong", newPassword: "new-password")
            XCTFail("Expected invalid_current_password error")
        } catch let error as APIError {
            XCTAssertEqual(error.userFacingMessage, "当前密码不正确")
        }

        let stillAccess = await tokens.currentAccessToken
        XCTAssertEqual(stillAccess, "valid-access")
    }

    func testUserFacingMessagesForNewErrorCodes() {
        let wrongPwd = APIError.http(
            statusCode: 401,
            code: "invalid_current_password",
            message: "Current password is incorrect",
            retryable: false
        )
        XCTAssertEqual(wrongPwd.userFacingMessage, "当前密码不正确")

        let restoring = APIError.http(
            statusCode: 409,
            code: "restoring",
            message: "Restore in progress",
            retryable: true
        )
        XCTAssertEqual(restoring.userFacingMessage, "正在恢复数据，请稍后再试")

        let regClosed = APIError.http(
            statusCode: 403,
            code: "forbidden",
            message: "Public registration is disabled",
            retryable: false
        )
        XCTAssertEqual(regClosed.userFacingMessage, "当前未开放公开注册，请联系管理员创建账号")
    }

    func testUserFacingMessagesLocalizeEnglishBackend4xxErrors() {
        let cases: [(APIError, String)] = [
            (
                .http(statusCode: 422, code: "unprocessable_entity", message: "Invalid timezone", retryable: false),
                "所选时区无效，请重新选择"
            ),
            (
                .http(statusCode: 422, code: "unprocessable_entity", message: "username must be between 1 and 100 characters", retryable: false),
                "称呼长度需在 1 到 100 个字之间"
            ),
            (
                .http(statusCode: 422, code: "unprocessable_entity", message: "bark url must use public HTTPS without embedded credentials", retryable: false),
                "Bark 推送地址格式无效，请使用公网 HTTPS 链接"
            ),
            (
                .http(statusCode: 404, code: "not_found", message: "Conversation not found", retryable: false),
                "对话不存在或已被删除"
            ),
            (
                .http(statusCode: 404, code: "not_found", message: "Ai Character not found", retryable: false),
                "未找到该伙伴，可能已被删除"
            ),
            (
                .http(statusCode: 400, code: "bad_request", message: "Selected model is unavailable", retryable: false),
                "当前所选模型暂不可用，请更换其他模型后再试"
            ),
            (
                .http(statusCode: 429, code: "rate_limited", message: "Too Many Requests", retryable: true),
                "操作太快了，请稍等片刻再试"
            ),
            (
                .http(statusCode: 413, code: "payload_too_large", message: "Payload Too Large", retryable: false),
                "文件体积超出上限，请压缩或换一个小一点的文件"
            ),
            (
                .http(statusCode: 400, code: "bad_request", message: "File too large. Maximum size is 50 MB", retryable: false),
                "文件体积超出上限，请压缩或换一个小一点的文件"
            ),
            (
                .http(statusCode: 403, code: "forbidden", message: "Admin access required", retryable: false),
                "当前账号没有管理员权限"
            ),
            (
                .http(statusCode: 409, code: "conflict", message: "Cannot delete the default profile", retryable: false),
                "默认身份无法删除"
            ),
            (
                .http(statusCode: 409, code: "conflict", message: "Memory is disabled for this character", retryable: false),
                "该伙伴尚未开启记忆功能"
            ),
            // 未显式列出的英文 4xx 也应回落为自然中文，避免向用户透传英文错误。
            (
                .http(statusCode: 403, code: "forbidden", message: "Operation denied by policy", retryable: false),
                "当前没有操作权限"
            ),
            (
                .http(statusCode: 409, code: "conflict", message: "Duplicate resource conflict", retryable: false),
                "当前状态有冲突，请刷新后再试"
            ),
            // 服务端已经给出的中文提示应保持原样透出（含合理英文专有名词与中文 413 文案）。
            (
                .http(statusCode: 403, code: "forbidden", message: "账号已被禁用", retryable: false),
                "账号已被禁用"
            ),
            (
                .http(statusCode: 400, code: "bad_request", message: "不支持非 JSON 文件", retryable: false),
                "不支持非 JSON 文件"
            ),
            (
                .http(statusCode: 400, code: "bad_request", message: "超出最大 Token 上限", retryable: false),
                "超出最大 Token 上限"
            ),
            (
                .http(statusCode: 400, code: "bad_request", message: "资源 Asset 无效", retryable: false),
                "资源 Asset 无效"
            ),
            (
                .http(statusCode: 400, code: "bad_request", message: "不支持 WebP，请换一张图片", retryable: false),
                "不支持 WebP，请换一张图片"
            ),
            (
                .http(statusCode: 400, code: "bad_request", message: "图片大小超过 50MB", retryable: false),
                "图片大小超过 50MB"
            ),
            (
                .http(statusCode: 413, code: "payload_too_large", message: "导出文件过大", retryable: false),
                "导出文件过大"
            ),
            // 英文错误里插值了中文用户输入时，不得被误判为中文透传。
            (
                .http(statusCode: 400, code: "bad_request", message: #"Invalid datetime: "2026年3月15日""#, retryable: false),
                "时间格式不正确，请重新选择"
            ),
            (
                .http(statusCode: 400, code: "bad_request", message: #"Unsupported LobeHub export version: String("旧版"). Only v2.0 is supported."#, retryable: false),
                "暂不支持该版本的聊天记录导出文件"
            ),
            (
                .http(statusCode: 422, code: "unprocessable_entity", message: #"Unexpected field value near "小满""#, retryable: false),
                "提交的信息格式有误，请检查后再试"
            ),
            (
                .http(statusCode: 413, code: "payload_too_large", message: "Request Entity Too Large", retryable: false),
                "文件体积超出上限，请压缩或换一个小一点的文件"
            ),
        ]

        for (error, expected) in cases {
            XCTAssertEqual(error.userFacingMessage, expected, "Mismatch for \(error)")
        }
    }

    func testMapUndocumentedReturnsUnauthenticatedForAuthSessionExpired401() async throws {
        let withMessagePayload = UndocumentedPayload(
            headerFields: HTTPFields(),
            body: HTTPBody(Data(#"{"code":"auth_session_expired","message":"会话已失效,请重新登录","retryable":false}"#.utf8))
        )
        let mappedWithMessage = try await BlackBoxClient.mapUndocumented(statusCode: 401, payload: withMessagePayload)
        XCTAssertEqual(mappedWithMessage, .unauthenticated)

        let withoutMessagePayload = UndocumentedPayload(
            headerFields: HTTPFields(),
            body: HTTPBody(Data(#"{"code":"auth_session_expired"}"#.utf8))
        )
        let mappedWithoutMessage = try await BlackBoxClient.mapUndocumented(statusCode: 401, payload: withoutMessagePayload)
        XCTAssertEqual(mappedWithoutMessage, .unauthenticated)

        let business401Payload = UndocumentedPayload(
            headerFields: HTTPFields(),
            body: HTTPBody(Data(#"{"code":"invalid_current_password","message":"Current password is incorrect","retryable":false}"#.utf8))
        )
        let mappedBusiness401 = try await BlackBoxClient.mapUndocumented(statusCode: 401, payload: business401Payload)
        XCTAssertEqual(
            mappedBusiness401,
            .http(statusCode: 401, code: "invalid_current_password", message: "Current password is incorrect", retryable: false)
        )
        XCTAssertEqual(mappedBusiness401.userFacingMessage, "当前密码不正确")
    }

    func testCreateErrorReportSendsIOSSourceByDefault() async throws {
        let baseURL = try XCTUnwrap(URL(string: "https://example.invalid"))
        let tokens = TokenStore(storage: InMemoryRefreshTokenStorage())
        try await tokens.setTokens(.init(accessToken: "valid-access", refreshToken: "valid-refresh"))
        let session = AuthSession(tokenStore: tokens) { _ in
            XCTFail("201 createErrorReport must not trigger refresh")
            throw APIError.unauthenticated
        }

        final class CapturedBody: @unchecked Sendable {
            private let lock = NSLock()
            var data: Data?
            func set(_ data: Data?) { lock.withLock { self.data = data } }
            func get() -> Data? { lock.withLock { data } }
        }
        let captured = CapturedBody()

        let transport = CapturingTransport { _, body, operationID in
            XCTAssertEqual(operationID, "create_error_report")
            captured.set(body)
            var headers = HTTPFields()
            headers.append(HTTPField(name: .contentType, value: "application/json"))
            return (HTTPResponse(status: .created, headerFields: headers), HTTPBody(Data(#"{"status":"reported"}"#.utf8)))
        }

        let client = BlackBoxClient(
            baseURL: baseURL,
            session: session,
            client: Client(
                serverURL: baseURL,
                configuration: .init(dateTranscoder: LenientISO8601DateTranscoder()),
                transport: transport,
                middlewares: [AuthMiddleware(session: session)]
            )
        )

        try await client.createErrorReport(
            message: "feedback message",
            path: "ios://feedback",
            context: ["kind": "user-feedback"]
        )

        let bodyData = try XCTUnwrap(captured.get())
        let decoded = try XCTUnwrap(JSONSerialization.jsonObject(with: bodyData) as? [String: Any])
        XCTAssertEqual(decoded["source"] as? String, "ios")
        XCTAssertEqual(decoded["message"] as? String, "feedback message")
        XCTAssertEqual(decoded["path"] as? String, "ios://feedback")
    }
}

private struct CapturingTransport: ClientTransport {
    let handler: @Sendable (HTTPRequest, Data?, String) async throws -> (HTTPResponse, HTTPBody?)

    func send(
        _ request: HTTPRequest,
        body: HTTPBody?,
        baseURL: URL,
        operationID: String
    ) async throws -> (HTTPResponse, HTTPBody?) {
        var collected: Data?
        if let body {
            var data = Data()
            for try await chunk in body { data.append(contentsOf: chunk) }
            collected = data
        }
        return try await handler(request, collected, operationID)
    }
}
