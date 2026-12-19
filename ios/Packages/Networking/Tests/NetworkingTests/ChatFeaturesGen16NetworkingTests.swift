import Foundation
import HTTPTypes
import OpenAPIRuntime
import XCTest
@testable import Networking

final class ChatFeaturesGen16NetworkingTests: XCTestCase {
    private func makeClient(
        handler: @escaping @Sendable (HTTPRequest, Data?, String) throws -> (HTTPResponse.Status, String)
    ) async throws -> BlackBoxClient {
        let baseURL = try XCTUnwrap(URL(string: "https://example.invalid"))
        let tokens = TokenStore(storage: InMemoryRefreshTokenStorage())
        try await tokens.setTokens(.init(accessToken: "valid-access", refreshToken: "valid-refresh"))
        let session = AuthSession(tokenStore: tokens) { _ in
            XCTFail("Unexpected refresh call")
            throw APIError.unauthenticated
        }
        let transport = Gen16CapturingTransport(handler: handler)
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

    func testListConversationsForwardsStatusFilter() async throws {
        let client = try await makeClient { request, _, operationID in
            XCTAssertEqual(operationID, "list_conversations")
            XCTAssertTrue(request.path?.contains("status_filter=archived") == true)
            let json = """
            {"items":[],"next_cursor":null,"has_more":false}
            """
            return (.ok, json)
        }
        let page = try await client.listConversations(limit: 20, statusFilter: "archived")
        XCTAssertTrue(page.items.isEmpty)
        XCTAssertFalse(page.hasMore)
    }

    func testSearchConversationMessagesSendsQueryAndLimitAndDecodesHits() async throws {
        let client = try await makeClient { request, _, operationID in
            XCTAssertEqual(operationID, "search_conversation_messages")
            XCTAssertTrue(request.path?.contains("/conversations/conv-1/messages/search") == true)
            XCTAssertTrue(request.path?.contains("limit=15") == true)
            let json = """
            {
              "items": [{
                "id": "msg-1",
                "role": "assistant",
                "content": "我们在京都喝了杏茶",
                "snippet": "我们在京都喝了杏茶",
                "created_at": "2026-12-19T12:00:00Z",
                "bookmarked": true
              }],
              "total_matches": 1
            }
            """
            return (.ok, json)
        }
        let result = try await client.searchConversationMessages(conversationId: "conv-1", q: "京都", limit: 15)
        XCTAssertEqual(result.totalMatches, 1)
        XCTAssertEqual(result.items.first?.id, "msg-1")
        XCTAssertEqual(result.items.first?.bookmarked, true)
    }

    func testSearchConversationMessagesMaps422() async throws {
        let client = try await makeClient { _, _, _ in
            (.unprocessableContent, "{\"code\":\"validation_error\",\"message\":\"Search query cannot be blank\",\"detail\":\"Search query cannot be blank\",\"request_id\":\"req-1\",\"retryable\":false}")
        }
        do {
            _ = try await client.searchConversationMessages(conversationId: "conv-1", q: "  ")
            XCTFail("Expected 422 error")
        } catch let APIError.http(status, _, message, _) {
            XCTAssertEqual(status, 422)
            XCTAssertTrue(message.contains("blank"))
        }
    }

    func testBookmarkAndListBookmarksRoundTrip() async throws {
        let client = try await makeClient { request, body, operationID in
            switch operationID {
            case "set_message_bookmark":
                XCTAssertEqual(request.method, .patch)
                let decoded = body.flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] }
                XCTAssertEqual(decoded?["bookmarked"] as? Bool, true)
                return (.ok, """
                {
                  "id": "msg-1",
                  "conversation_id": "conv-1",
                  "parent_id": null,
                  "role": "assistant",
                  "parts": [{"type": "text", "text": "留作珍藏"}],
                  "metadata": {"bookmarked": true},
                  "status": "complete",
                  "format_version": 1,
                  "created_at": "2026-12-19T12:00:00Z",
                  "updated_at": "2026-12-19T12:01:00Z",
                  "bookmarked": true
                }
                """)
            case "list_bookmarked_messages":
                XCTAssertTrue(request.path?.contains("limit=50") == true)
                return (.ok, """
                {
                  "items": [{
                    "id": "msg-1",
                    "conversation_id": "conv-1",
                    "parent_id": null,
                    "role": "assistant",
                    "parts": [{"type": "text", "text": "留作珍藏"}],
                    "metadata": {},
                    "status": "complete",
                    "format_version": 1,
                    "created_at": "2026-12-19T12:00:00Z",
                    "updated_at": "2026-12-19T12:01:00Z"
                  }]
                }
                """)
            default:
                XCTFail("Unexpected operationID: \(operationID)")
                return (.notFound, "{\"detail\":\"not found\"}")
            }
        }

        let updated = try await client.setMessageBookmark(conversationId: "conv-1", messageId: "msg-1", bookmarked: true)
        XCTAssertTrue(updated.isBookmarked)

        let listed = try await client.listBookmarkedMessages(conversationId: "conv-1", limit: 50)
        XCTAssertEqual(listed.items.count, 1)
        XCTAssertFalse(listed.items[0].isBookmarked, "Missing bookmarked field defaults to false")
    }

    func testExportConversationAndUpdateStatusAndGenerationConfig() async throws {
        let client = try await makeClient { request, body, operationID in
            switch operationID {
            case "export_conversation":
                XCTAssertTrue(request.path?.contains("format=json") == true)
                return (.ok, """
                {
                  "filename": "chat.json",
                  "format": "json",
                  "message_count": 2,
                  "content": "{\\"messages\\":[]}"
                }
                """)
            case "update_conversation":
                let decoded = body.flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] }
                if let status = decoded?["status"] as? String {
                    XCTAssertEqual(status, "archived")
                    XCTAssertNil(decoded?["model_preset_id"])
                } else {
                    XCTAssertNotNil(decoded?["generation_config"])
                    XCTAssertNil(decoded?["model_preset_id"])
                }
                return (.ok, """
                {
                  "id": "conv-1",
                  "created_at": "2026-12-19T12:00:00Z",
                  "updated_at": "2026-12-19T12:05:00Z",
                  "character_id": "char-1",
                  "title": "冬日茶叙",
                  "status": "\(decoded?["status"] as? String ?? "active")",
                  "user_profile_id": "profile-1",
                  "user_profile_name": "默认身份",
                  "last_message_content": null,
                  "message_count": 2,
                  "model_preset_id": "preset-1",
                  "preset_name": "测试模型",
                  "provider": "openai",
                  "model": "gpt-test",
                  "generation_config": {
                    "temperature": 0.6,
                    "top_p": 0.9,
                    "max_tokens": 2048,
                    "reasoning_effort": "medium",
                    "thinking_mode": "enabled"
                  },
                  "model_configuration_invalidated_at": null,
                  "model_available": true
                }
                """)
            default:
                XCTFail("Unexpected operationID: \(operationID)")
                return (.notFound, "{\"detail\":\"not found\"}")
            }
        }

        let exported = try await client.exportConversation(conversationId: "conv-1", format: "json")
        XCTAssertEqual(exported.filename, "chat.json")
        XCTAssertEqual(exported.messageCount, 2)

        let archived = try await client.updateConversationStatus(id: "conv-1", status: "archived")
        XCTAssertEqual(archived.status, "archived")

        let tuned = try await client.updateConversationGenerationConfig(
            id: "conv-1",
            generationConfig: .init(maxTokens: 2048, reasoningEffort: "medium", temperature: 0.6, thinkingMode: "enabled", topP: 0.9)
        )
        XCTAssertEqual(tuned.generationConfig.maxTokens, 2048)
        XCTAssertEqual(tuned.generationConfig.thinkingMode, "enabled")
    }
}

private struct Gen16CapturingTransport: ClientTransport {
    let handler: @Sendable (HTTPRequest, Data?, String) throws -> (HTTPResponse.Status, String)

    func send(
        _ request: HTTPRequest,
        body: HTTPBody?,
        baseURL: URL,
        operationID: String
    ) async throws -> (HTTPResponse, HTTPBody?) {
        let data: Data?
        if let body {
            data = try await Data(collecting: body, upTo: 10 * 1024 * 1024)
        } else {
            data = nil
        }
        let (status, json) = try handler(request, data, operationID)
        var headers = HTTPFields()
        headers.append(HTTPField(name: .contentType, value: "application/json"))
        return (HTTPResponse(status: status, headerFields: headers), HTTPBody(Data(json.utf8)))
    }
}
