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
