import Foundation
import XCTest
@testable import Networking

/// 打本地 Rust 后端(http://127.0.0.1:8080)的端到端集成测试。
///
/// 后端不可达时整体 graceful skip;run 步骤在"无可用模型"4xx 下单独 skip,
/// 但之前的 register / login / me / 建角色 / 建会话 / 消息列表步骤必须全部通过。
final class IntegrationTests: XCTestCase {

    private var baseURL: URL {
        if let value = ProcessInfo.processInfo.environment["BLACKBOX_TEST_BASE_URL"],
           let url = URL(string: value) {
            return url
        }
        return URL(string: "http://127.0.0.1:8080")!
    }

    func testFullAuthChatFlow() async throws {
        let urlSession = URLSession(configuration: .ephemeral)
        let client = BlackBoxClient(
            baseURL: baseURL,
            refreshTokenStorage: InMemoryRefreshTokenStorage(),
            urlSession: urlSession
        )

        // 0. 可达性探测
        do {
            _ = try await client.registerStatus()
        } catch {
            throw XCTSkip("后端不可达(\(baseURL)): \(error.localizedDescription),跳过集成测试")
        }

        // 1. 注册(随机邮箱)
        let suffix = UUID().uuidString.prefix(8).lowercased()
        let email = "it-\(suffix)@example.com"
        let password = "test-pass-\(suffix)"
        let username = "it-\(suffix)"
        try await client.register(email: email, password: password, username: username)
        let loggedInAfterRegister = await client.isLoggedIn
        XCTAssertTrue(loggedInAfterRegister)

        // 2. 登录
        try await client.login(email: email, password: password)

        // 3. GET me
        let me = try await client.me()
        XCTAssertEqual(me.email, email)

        // 4. 建会话(前置:创建角色)
        let character = try await client.createCharacter(name: "集成测试角色")
        let conversation = try await client.createConversation(characterId: character.id, title: "集成测试会话")

        // 5. 消息列表(应为空)
        let messages = try await client.listMessages(conversationId: conversation.id)
        XCTAssertTrue(messages.messages.isEmpty)
        XCTAssertFalse(messages.hasMore)

        // 5b. 消息编辑 / 分支端点(不依赖模型 preset):
        // upsert 一条我的消息 → patch 改内容 → 分支头指向它 → delete-from 清掉
        let draftId = UUID().uuidString.lowercased()
        let upserted = try await client.upsertMessage(
            conversationId: conversation.id,
            messageId: draftId,
            parts: [.text("第一条草稿")]
        )
        XCTAssertEqual(upserted.id, draftId)
        XCTAssertEqual(upserted.textContent, "第一条草稿")
        let edited = try await client.editMessage(
            conversationId: conversation.id,
            messageId: draftId,
            parts: [.text("第一条草稿(改)")]
        )
        XCTAssertEqual(edited.textContent, "第一条草稿(改)")
        try await client.updateBranchHead(conversationId: conversation.id, messageId: draftId)
        let afterHead = try await client.listMessages(conversationId: conversation.id)
        XCTAssertEqual(afterHead.headId, draftId)
        let deletedCount = try await client.deleteMessagesFrom(conversationId: conversation.id, messageId: draftId)
        XCTAssertEqual(deletedCount, 1)
        let afterDelete = try await client.listMessages(conversationId: conversation.id)
        XCTAssertTrue(afterDelete.messages.isEmpty)
        XCTAssertNil(afterDelete.headId)

        // 6. 发起 run 收 SSE,直到 done 或 error
        do {
            var eventTypes: [String] = []
            for try await event in client.streamRun(conversationId: conversation.id, text: "你好,集成测试") {
                eventTypes.append(event.type)
                if event.type == "done" || event.type == "error" { break }
            }
            XCTAssertTrue(
                eventTypes.contains("done") || eventTypes.contains("error"),
                "SSE 流应以 done 或 error 收尾,实际事件: \(eventTypes)"
            )
        } catch let error as APIError where error.isLikelyNoModelAvailable {
            throw XCTSkip("后端无可用模型 preset,跳过 run 步骤: \(error)")
        }

        // 7. logout
        let oldRefreshToken = await client.session.tokenStore.currentRefreshToken()
        XCTAssertNotNil(oldRefreshToken)
        try await client.logout()
        let loggedInAfterLogout = await client.isLoggedIn
        XCTAssertFalse(loggedInAfterLogout)

        // 8. refresh 重放应 401(一次性 refresh token,logout 已吊销)
        do {
            try await client.refreshWithTokenForTesting(oldRefreshToken!, urlSession: urlSession)
            XCTFail("已吊销的 refresh token 重放应返回 401")
        } catch let error as APIError {
            XCTAssertEqual(error, .unauthenticated, "期望 unauthenticated,实际: \(error)")
        }
    }
}
