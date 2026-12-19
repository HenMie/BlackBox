import Foundation
import HTTPTypes
import OpenAPIRuntime
import XCTest
@testable import Networking

final class MemoryTests: XCTestCase {
    private struct MemoryCapturingTransport: ClientTransport {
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

    private func makeClient(
        handler: @escaping @Sendable (HTTPRequest, Data?, String) async throws -> (HTTPResponse, HTTPBody?)
    ) async throws -> BlackBoxClient {
        let baseURL = try XCTUnwrap(URL(string: "https://example.invalid"))
        let tokens = TokenStore(storage: InMemoryRefreshTokenStorage())
        try await tokens.setTokens(.init(accessToken: "valid-access", refreshToken: "valid-refresh"))
        let session = AuthSession(tokenStore: tokens) { _ in
            XCTFail("Unexpected token refresh in MemoryTests")
            throw APIError.unauthenticated
        }
        return BlackBoxClient(
            baseURL: baseURL,
            session: session,
            client: Client(
                serverURL: baseURL,
                configuration: .init(dateTranscoder: LenientISO8601DateTranscoder()),
                transport: MemoryCapturingTransport(handler: handler),
                middlewares: [AuthMiddleware(session: session)]
            )
        )
    }

    private static func jsonResponse(_ json: String, status: HTTPResponse.Status = .ok) -> (HTTPResponse, HTTPBody) {
        var headers = HTTPFields()
        headers.append(HTTPField(name: .contentType, value: "application/json"))
        return (HTTPResponse(status: status, headerFields: headers), HTTPBody(Data(json.utf8)))
    }

    func testListMemoriesForwardsFacetQueryParamsAndRestoresMemory() async throws {
        let recorded = RecordedRequests()
        let client = try await makeClient { request, body, operationID in
            await recorded.record(method: request.method.rawValue, path: request.path ?? "", body: body, operationID: operationID)
            if operationID == "list_memories" {
                return Self.jsonResponse(#"{"items":[{"id":"m1","text":"喜欢茶","state":"valid","tags":["source:manual"]}],"total":1,"limit":50,"offset":0}"#)
            }
            return Self.jsonResponse(#"{"ok":true}"#)
        }

        let response = try await client.listMemories(
            characterId: "char-1",
            limit: 50,
            offset: 0,
            q: "茶",
            types: ["world", "experience"],
            tags: ["source:diary", "source:moment"],
            tagsMatch: "any",
            status: "valid"
        )
        XCTAssertEqual(response.items.first?.id, "m1")

        try await client.restoreMemory(characterId: "char-1", memoryId: "m1")

        let calls = await recorded.all()
        XCTAssertEqual(calls.count, 2)
        let listPath = calls[0].path
        XCTAssertTrue(listPath.contains("/api/v1/memory/char-1/memories?"))
        XCTAssertTrue(listPath.contains("types=world,experience") || listPath.contains("types=world%2Cexperience"))
        XCTAssertTrue(listPath.contains("tags=source:diary,source:moment") || listPath.contains("tags=source%3Adiary%2Csource%3Amoment"))
        XCTAssertTrue(listPath.contains("tags_match=any"))
        XCTAssertTrue(listPath.contains("status=valid"))
        XCTAssertEqual(calls[1].method, "PATCH")
        XCTAssertEqual(calls[1].path, "/api/v1/memory/char-1/memories/m1")
        let restoreBody = try XCTUnwrap(
            calls[1].body.flatMap { try JSONSerialization.jsonObject(with: $0) as? [String: Any] }
        )
        XCTAssertEqual(restoreBody["state"] as? String, "valid")
    }

    func testQueryMemoryDecodesReflectAndRecallResponses() async throws {
        let recorded = RecordedRequests()
        let client = try await makeClient { request, body, operationID in
            await recorded.record(method: request.method.rawValue, path: request.path ?? "", body: body, operationID: operationID)
            let jsonObject = body.flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] }
            if jsonObject?["mode"] as? String == "reflect" {
                return Self.jsonResponse(#"{"text":"你最近在忙着准备答辩。","results":[{"id":"r1","text":"下周论文答辩","tags":["source:chat"]}]}"#)
            }
            return Self.jsonResponse(#"{"results":[{"id":"r2","text":"不喜欢香菜","fact_type":"world","tags":["source:manual"]}]}"#)
        }

        let reflected = try await client.queryMemory(characterId: "char-1", query: "我最近在忙什么", mode: "reflect", maxTokens: 1024)
        XCTAssertEqual(reflected.text, "你最近在忙着准备答辩。")
        XCTAssertEqual(reflected.results?.count, 1)

        let recalled = try await client.queryMemory(characterId: "char-1", query: "香菜", mode: "recall")
        XCTAssertNil(recalled.text)
        XCTAssertEqual(recalled.results?.first?.text, "不喜欢香菜")
        XCTAssertEqual(recalled.results?.first?.id, "r2")

        let calls = await recorded.all()
        XCTAssertEqual(calls.count, 2)
        XCTAssertEqual(calls[0].path, "/api/v1/memory/char-1/query")
        XCTAssertEqual(calls[0].method, "POST")
    }

    func testMentalModelsCRUDAndRefresh() async throws {
        let recorded = RecordedRequests()
        let client = try await makeClient { request, body, operationID in
            await recorded.record(method: request.method.rawValue, path: request.path ?? "", body: body, operationID: operationID)
            switch operationID {
            case "list_mental_models":
                return Self.jsonResponse(#"{"items":[{"id":"mm-1","name":"关系画像","source_query":"我们关系如何","content":"彼此信任","last_refreshed_at":"2026-12-19T12:00:00Z"}]}"#)
            case "create_mental_model":
                return Self.jsonResponse(#"{"id":"mm-2","name":"生活节奏","source_query":"我最近的生活节奏","content":""}"#)
            case "update_mental_model":
                return Self.jsonResponse(#"{"id":"mm-2","name":"近期节奏","source_query":"我最近的生活节奏"}"#)
            case "refresh_mental_model":
                return Self.jsonResponse(#"{"operation_id":"op-refresh-1","status":"pending"}"#)
            case "delete_mental_model":
                return Self.jsonResponse(#"{"ok":true}"#)
            default:
                XCTFail("Unexpected op: \(operationID)")
                return Self.jsonResponse(#"{}"#)
            }
        }

        let listed = try await client.listMentalModels(characterId: "char-1")
        XCTAssertEqual(listed.items?.first?.id, "mm-1")
        XCTAssertEqual(listed.items?.first?.content, "彼此信任")

        let created = try await client.createMentalModel(characterId: "char-1", name: "生活节奏", sourceQuery: "我最近的生活节奏")
        XCTAssertEqual(created.id, "mm-2")

        let updated = try await client.updateMentalModel(characterId: "char-1", mentalModelId: "mm-2", name: "近期节奏")
        XCTAssertEqual(updated.name, "近期节奏")

        let refreshed = try await client.refreshMentalModel(characterId: "char-1", mentalModelId: "mm-2")
        XCTAssertEqual(refreshed.operationId, "op-refresh-1")

        try await client.deleteMentalModel(characterId: "char-1", mentalModelId: "mm-2")

        let calls = await recorded.all()
        XCTAssertEqual(calls.map(\.method), ["GET", "POST", "PATCH", "POST", "DELETE"])
        XCTAssertEqual(calls[3].path, "/api/v1/memory/char-1/mental-models/mm-2/refresh")
    }

    func testOperationsListGetRetryAndErrorMapping() async throws {
        let client = try await makeClient { _, _, operationID in
            switch operationID {
            case "list_operations":
                return Self.jsonResponse(#"{"items":[{"id":"op-1","status":"failed","error_message":"upstream timeout"}],"total":1}"#)
            case "get_operation":
                return Self.jsonResponse(#"{"id":"op-1","status":"completed"}"#)
            case "retry_operation":
                return Self.jsonResponse(#"{"operation_id":"op-1","status":"pending"}"#)
            case "query_memory":
                return Self.jsonResponse(
                    #"{"code":"validation_error","message":"query cannot be empty","request_id":"req-1","retryable":false,"detail":"query cannot be empty"}"#,
                    status: .unprocessableContent
                )
            default:
                return Self.jsonResponse(#"{}"#)
            }
        }

        let listed = try await client.listMemoryOperations(characterId: "char-1", status: "failed", limit: 20, offset: 0)
        XCTAssertEqual(listed.items?.first?.errorMessage, "upstream timeout")

        let op = try await client.getMemoryOperation(characterId: "char-1", operationId: "op-1")
        XCTAssertEqual(op.status, "completed")

        let retried = try await client.retryMemoryOperation(characterId: "char-1", operationId: "op-1")
        XCTAssertEqual(retried.status, "pending")

        do {
            _ = try await client.queryMemory(characterId: "char-1", query: " ", mode: "reflect")
            XCTFail("Expected 422 APIError")
        } catch let APIError.http(statusCode, _, message, _) {
            XCTAssertEqual(statusCode, 422)
            XCTAssertEqual(message, "query cannot be empty")
        }
    }

    private actor RecordedRequests {
        struct Entry: Sendable {
            let method: String
            let path: String
            let body: Data?
            let operationID: String
        }
        private var entries: [Entry] = []

        func record(method: String, path: String, body: Data?, operationID: String) {
            entries.append(Entry(method: method, path: path, body: body, operationID: operationID))
        }

        func all() -> [Entry] { entries }
    }
}
