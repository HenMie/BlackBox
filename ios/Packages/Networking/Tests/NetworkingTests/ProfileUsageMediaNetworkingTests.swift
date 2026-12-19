import Foundation
import HTTPTypes
import OpenAPIRuntime
import XCTest
@testable import Networking

final class ProfileUsageMediaNetworkingTests: XCTestCase {
    private final class HeaderAndBodyBox: @unchecked Sendable {
        private let lock = NSLock()
        var captured: [(operationID: String, headers: HTTPFields, body: Data?)] = []
        func record(_ op: String, _ headers: HTTPFields, _ body: Data?) {
            lock.withLock { captured.append((op, headers, body)) }
        }
        func snapshot() -> [(operationID: String, headers: HTTPFields, body: Data?)] {
            lock.withLock { captured }
        }
    }

    private func makeClient(
        box: HeaderAndBodyBox,
        handler: @escaping @Sendable (HTTPRequest, Data?, String) throws -> (HTTPResponse, HTTPBody?)
    ) async throws -> BlackBoxClient {
        let baseURL = try XCTUnwrap(URL(string: "https://example.invalid"))
        let tokens = TokenStore(storage: InMemoryRefreshTokenStorage())
        try await tokens.setTokens(.init(accessToken: "valid-access", refreshToken: "valid-refresh"))
        let session = AuthSession(tokenStore: tokens) { _ in
            XCTFail("Unexpected refresh during test")
            throw APIError.unauthenticated
        }
        let transport = LocalCapturingTransport { request, body, operationID in
            box.record(operationID, request.headerFields, body)
            return try handler(request, body, operationID)
        }
        return BlackBoxClient(
            baseURL: baseURL,
            session: session,
            client: Client(
                serverURL: baseURL,
                configuration: .init(dateTranscoder: LenientISO8601DateTranscoder()),
                transport: transport,
                middlewares: [AuthMiddleware(session: session)]
            )
        )
    }

    func testListAndDeleteMediaDecodeSummaryAndSendDelete() async throws {
        let box = HeaderAndBodyBox()
        let client = try await makeClient(box: box) { _, _, op in
            var headers = HTTPFields()
            headers.append(HTTPField(name: .contentType, value: "application/json"))
            switch op {
            case "list_media_assets":
                let json = """
                {
                  "items": [
                    {
                      "id": "m-1",
                      "created_at": "2026-03-15T10:00:00Z",
                      "filename": "photo.png",
                      "mime_type": "image/png",
                      "file_size": 2048,
                      "checksum": "abc",
                      "width": 640,
                      "height": 480
                    }
                  ],
                  "next_cursor": "cur-2",
                  "has_more": true,
                  "total_count": 5,
                  "total_bytes": 10240
                }
                """
                return (HTTPResponse(status: .ok, headerFields: headers), HTTPBody(Data(json.utf8)))
            case "delete_media":
                return (HTTPResponse(status: .noContent), nil)
            default:
                XCTFail("Unexpected op: \(op)")
                return (HTTPResponse(status: .internalServerError), nil)
            }
        }

        let page = try await client.listMedia(cursor: "cur-1", limit: 24)
        XCTAssertEqual(page.items.count, 1)
        XCTAssertEqual(page.items[0].filename, "photo.png")
        XCTAssertEqual(page.nextCursor, "cur-2")
        XCTAssertTrue(page.hasMore)
        XCTAssertEqual(page.totalCount, 5)
        XCTAssertEqual(page.totalBytes, 10240)

        try await client.deleteMedia(id: "m-1")
        XCTAssertEqual(box.snapshot().map(\.operationID), ["list_media_assets", "delete_media"])
    }

    func testListTaskModelsAndUpdateDisplaySettingsAndIdempotentCreateCharacter() async throws {
        let box = HeaderAndBodyBox()
        let client = try await makeClient(box: box) { _, _, op in
            var headers = HTTPFields()
            headers.append(HTTPField(name: .contentType, value: "application/json"))
            switch op {
            case "list_settings_models":
                let json = """
                [
                  {
                    "id": null,
                    "task_type": "main_chat",
                    "assignment_mode": "follow_admin",
                    "provider": "openai",
                    "model": "gpt-5.6-terra",
                    "effective_preset_id": "p-1",
                    "effective_preset_name": "默认对话",
                    "admin_preset_id": "p-1",
                    "admin_preset_name": "默认对话",
                    "is_admin_default_configured": true,
                    "created_at": null,
                    "updated_at": null,
                    "warning": null,
                    "generation_config": {"temperature": null, "top_p": null, "max_tokens": 4096, "reasoning_effort": null, "thinking_mode": "auto"}
                  },
                  {
                    "id": null,
                    "task_type": "vision",
                    "assignment_mode": "follow_admin",
                    "provider": "openai",
                    "model": "gpt-5.6-vision",
                    "effective_preset_id": "p-v",
                    "effective_preset_name": "默认识图",
                    "admin_preset_id": "p-v",
                    "admin_preset_name": "默认识图",
                    "is_admin_default_configured": true,
                    "created_at": null,
                    "updated_at": null,
                    "warning": null,
                    "generation_config": {"temperature": null, "top_p": null, "max_tokens": 4096, "reasoning_effort": null, "thinking_mode": "auto"}
                  }
                ]
                """
                return (HTTPResponse(status: .ok, headerFields: headers), HTTPBody(Data(json.utf8)))
            case "update_me":
                let json = """
                {
                  "id": "u1",
                  "email": "u@example.com",
                  "username": "alice",
                  "timezone": "Asia/Shanghai",
                  "display_settings": {"font_scale": "md", "chat_timestamp_format": "relative", "theme_preset": "warm_gold"},
                  "status": "active",
                  "role": "user",
                  "last_online_at": null,
                  "bark_url": null,
                  "bark_enabled": false,
                  "bark_notify_chat": true
                }
                """
                return (HTTPResponse(status: .ok, headerFields: headers), HTTPBody(Data(json.utf8)))
            case "create_character":
                let json = """
                {
                  "id": "ch-1",
                  "created_at": "2026-03-15T10:00:00Z",
                  "updated_at": "2026-03-15T10:00:00Z",
                  "name": "小满",
                  "avatar_url": null,
                  "is_default": true,
                  "memory_enabled": true,
                  "prompt_template_id": null,
                  "diary_template_id": null,
                  "moment_template_id": null,
                  "chat_scheme_id": null,
                  "diary_scheme_id": null,
                  "moment_scheme_id": null,
                  "diary_enabled": true,
                  "diary_auto_rule": {},
                  "moment_enabled": true,
                  "moment_auto_rule": {},
                  "festivals_enabled": true
                }
                """
                return (HTTPResponse(status: .created, headerFields: headers), HTTPBody(Data(json.utf8)))
            default:
                XCTFail("Unexpected op: \(op)")
                return (HTTPResponse(status: .internalServerError), nil)
            }
        }

        let models = try await client.listTaskModels()
        XCTAssertEqual(models.map(\.taskType), ["main_chat", "vision"])

        let updatedUser = try await client.updateDisplaySettings(
            .init(chatTimestampFormat: "relative", fontScale: "md", themePreset: "warm_gold")
        )
        XCTAssertEqual(updatedUser.displaySettings.chatTimestampFormat, "relative")

        let created = try await client.createCharacter(name: "小满", avatarUrl: nil, idempotencyKey: "stable-key-123")
        XCTAssertEqual(created.name, "小满")

        let calls = box.snapshot()
        XCTAssertEqual(calls.count, 3)

        let updateBody = try XCTUnwrap(calls[1].body.flatMap { try JSONSerialization.jsonObject(with: $0) as? [String: Any] })
        let ds = try XCTUnwrap(updateBody["display_settings"] as? [String: Any])
        XCTAssertEqual(ds["chat_timestamp_format"] as? String, "relative")

        let idempotencyHeader = calls[2].headers[HTTPField.Name("Idempotency-Key")!]
        XCTAssertEqual(idempotencyHeader, "stable-key-123")
    }
}

private struct LocalCapturingTransport: ClientTransport {
    let handler: @Sendable (HTTPRequest, Data?, String) async throws -> (HTTPResponse, HTTPBody?)

    func send(
        _ request: HTTPRequest,
        body: HTTPBody?,
        baseURL: URL,
        operationID: String
    ) async throws -> (HTTPResponse, HTTPBody?) {
        let data: Data?
        if let body {
            var buffer = Data()
            for try await chunk in body { buffer.append(contentsOf: chunk) }
            data = buffer
        } else {
            data = nil
        }
        return try await handler(request, data, operationID)
    }
}
