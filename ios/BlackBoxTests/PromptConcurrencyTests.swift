import Foundation
import Networking
import XCTest
@testable import BlackBox

@MainActor
final class PromptConcurrencyTests: XCTestCase {
    private func client(_ scenario: PromptScenario) -> BlackBoxClient {
        PromptURLProtocol.scenario = scenario
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [PromptURLProtocol.self]
        return BlackBoxClient(baseURL: URL(string: "https://prompts.example.invalid")!,
            refreshTokenStorage: InMemoryRefreshTokenStorage(), urlSession: URLSession(configuration: configuration))
    }

    func testLateScopeResponseCannotOverwriteCurrentList() async {
        let scenario = PromptScenario(holdFirstList: true)
        let store = PromptTemplateListStore(client: client(scenario), onSessionExpired: {})
        let old = Task { await store.load() }
        await waitFor { scenario.hasHeldRequest }
        await store.setScope("diary")
        scenario.releaseList()
        await old.value
        XCTAssertEqual(store.scope, "diary")
        XCTAssertEqual(store.items.map(\.name), ["diary"])
    }

    func testBlockMutationsCannotDeleteAnInflightToggleIndex() async throws {
        let scenario = PromptScenario(holdFirstList: false)
        let store = PromptTemplateDetailStore(templateId: "template", client: client(scenario), onSessionExpired: {})
        await store.load()
        let block = try XCTUnwrap(store.blocks.first)
        let toggle = Task { await store.setEnabled(block, false) }
        await waitFor { scenario.hasHeldRequest }
        XCTAssertTrue(store.isMutating)
        await store.delete(block)
        XCTAssertEqual(store.blocks.count, 1)
        scenario.releaseToggleFailure()
        await toggle.value
        XCTAssertFalse(store.isMutating)
        XCTAssertEqual(store.blocks.first?.enabled, true)
        XCTAssertNotNil(store.toast)
        await store.delete(block)
        XCTAssertTrue(store.blocks.isEmpty)
    }

    private func waitFor(_ condition: @MainActor () -> Bool) async {
        for _ in 0..<100 {
            if condition() { return }
            try? await Task.sleep(for: .milliseconds(10))
        }
        XCTFail("expected the controlled request")
    }
}

nonisolated private final class PromptScenario: @unchecked Sendable {
    private let lock = NSLock()
    private let holdFirstList: Bool
    private var held: PromptURLProtocol?
    private var listRequests = 0
    init(holdFirstList: Bool) { self.holdFirstList = holdFirstList }
    var hasHeldRequest: Bool { lock.withLock { held != nil } }

    func receive(_ connection: PromptURLProtocol) {
        let shouldHold = lock.withLock {
            let request = connection.request
            if request.httpMethod == "PATCH" { held = connection; return true }
            if request.url!.path.hasSuffix("/templates") {
                listRequests += 1
                if holdFirstList, listRequests == 1 { held = connection; return true }
            }
            return false
        }
        if shouldHold { return }
        if connection.request.httpMethod == "DELETE" { connection.respond(status: 204, body: ""); return }
        if connection.request.url!.path.hasSuffix("/templates") {
            let scope = URLComponents(url: connection.request.url!, resolvingAgainstBaseURL: false)?.queryItems?.first { $0.name == "scope" }?.value ?? "chat"
            connection.respond(status: 200, body: "[\(template(scope: scope))]")
        } else {
            var object = template(scope: "chat")
            object.removeLast()
            connection.respond(status: 200, body: object + #", "blocks":[{"id":"block","template_id":"template","created_at":"2026-09-06T00:00:00Z","updated_at":"2026-09-06T00:00:00Z","role":"system","title":"block","content":"prompt","enabled":true,"order_no":0}]}"#)
        }
    }
    func releaseList() {
        let pending = lock.withLock { let request = held; held = nil; return request }
        pending?.respond(status: 200, body: "[\(template(scope: "chat"))]")
    }
    func releaseToggleFailure() {
        let pending = lock.withLock { let request = held; held = nil; return request }
        pending?.respond(status: 500, body: #"{"code":"failed","message":"update failed","retryable":true}"#)
    }
    private func template(scope: String) -> String {
        "{\"id\":\"template\",\"user_id\":\"user\",\"name\":\"\(scope)\",\"scope\":\"\(scope)\",\"is_default\":false,\"bound_character_count\":0,\"created_at\":\"2026-09-06T00:00:00Z\",\"updated_at\":\"2026-09-06T00:00:00Z\"}"
    }
}

nonisolated private final class PromptURLProtocol: URLProtocol {
    nonisolated(unsafe) static var scenario: PromptScenario?
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func startLoading() { Self.scenario!.receive(self) }
    override func stopLoading() {}
    func respond(status: Int, body: String) {
        client?.urlProtocol(self, didReceive: HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: nil, headerFields: ["Content-Type":"application/json"])!, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(body.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }
}
