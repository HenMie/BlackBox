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

    /// 三期动态真链路:generate(手动催更)→ feed 回读(混合 / 单伙伴过滤)→
    /// 点赞 toggle → 评论(归因身份)→ TA 的 AI 回复异步落库(轮询 interactions,
    /// 依赖本地 dev worker 在跑)。无可用模型时 generate 步骤整体 skip。
    func testMomentsFeedInteractionFlow() async throws {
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

        // 1. 注册 + 身份(评论归因用:取默认身份,注册即自带)
        let suffix = UUID().uuidString.prefix(8).lowercased()
        try await client.register(
            email: "it-moments-\(suffix)@example.com",
            password: "test-pass-\(suffix)",
            username: "it-moments-\(suffix)"
        )
        let profiles = try await client.listUserProfiles()
        guard let profile = profiles.first(where: \.isDefault) ?? profiles.first else {
            XCTFail("注册后应至少有一个身份")
            return
        }

        // 2. 建伙伴
        let character = try await client.createCharacter(name: "集成测试动态角色")

        // 3. 手动催更(trigger=manual;无模型 preset 时 409 整体 skip;
        //    上游模型网关 5xx(如代理 502)按环境不可用 skip,稍后重跑)
        let moment: Components.Schemas.MomentResponse
        do {
            moment = try await client.generateMoment(characterId: character.id, triggerType: "manual")
        } catch let error as APIError where error.isLikelyNoModelAvailable {
            throw XCTSkip("后端无可用模型 preset,跳过动态集成测试: \(error)")
        } catch let error as APIError where error.isTransientUpstreamFailure {
            throw XCTSkip("上游模型网关临时故障(5xx),环境不可用,稍后重跑: \(error)")
        }
        XCTAssertEqual(moment.characterId, character.id)
        XCTAssertEqual(moment.triggerType, "manual")
        XCTAssertFalse(moment.content.isEmpty, "生成的动态应有正文")

        // 4. 混合 feed 回读:该动态在列表里,初始无赞
        let feed = try await client.momentsFeed(limit: 20)
        let mixed = feed.moments.first { $0.id == moment.id }
        XCTAssertNotNil(mixed, "新发布的动态应出现在混合 feed 首页")
        XCTAssertEqual(mixed?.userLiked, false)
        XCTAssertEqual(mixed?.likeCount, 0)

        // 5. 单伙伴过滤:只含该伙伴,且包含这条
        let scoped = try await client.momentsFeed(characterId: character.id, limit: 20)
        XCTAssertTrue(scoped.moments.allSatisfy { $0.characterId == character.id }, "过滤流不应混入其他伙伴")
        XCTAssertTrue(scoped.moments.contains { $0.id == moment.id })

        // 6. 点赞 toggle:赞上 → feed 回读 user_liked + 计数;再 toggle 取消
        let liked = try await client.likeMoment(momentId: moment.id)
        XCTAssertTrue(liked, "首次点赞应返回 liked=true")
        var reread = try await client.momentsFeed(characterId: character.id, limit: 5)
        var row = reread.moments.first { $0.id == moment.id }
        XCTAssertEqual(row?.userLiked, true)
        XCTAssertEqual(row?.likeCount, 1, "点赞后计数应为 1")
        let unliked = try await client.likeMoment(momentId: moment.id)
        XCTAssertFalse(unliked, "再次点赞是 toggle,应取消")

        // 7. 评论:归因当前(默认)身份,响应带回身份 id + 用户名
        let comment = try await client.commentOnMoment(
            momentId: moment.id,
            content: "集成测试评论 \(suffix)",
            userProfileId: profile.id
        )
        XCTAssertEqual(comment.interactionType, "comment")
        XCTAssertEqual(comment.actorType, "user")
        XCTAssertEqual(comment.userProfileId, profile.id)
        XCTAssertEqual(comment.userProfileUsername, profile.username, "评论响应应带回归因身份名(TA 回复时叫得对名字)")

        // 8. 互动列表回读:自己的评论在
        let interactions = try await client.listMomentInteractions(momentId: moment.id)
        XCTAssertTrue(interactions.contains { $0.id == comment.id })

        // 9. TA 的回复(异步):worker 消费 ai_reply 队列后落库。
        //    走查环境 worker 在跑;LLM 偶发慢,轮询上限 60s。
        let deadline = Date.now.addingTimeInterval(60)
        var reply: Components.Schemas.MomentInteractionResponse?
        while reply == nil && Date.now < deadline {
            let rows = try await client.listMomentInteractions(momentId: moment.id)
            reply = rows.first { $0.actorType == "character" && $0.interactionType == "comment" }
            if reply == nil {
                try await Task.sleep(for: .seconds(2))
            }
        }
        let landed = reply
        XCTAssertNotNil(landed, "60s 内未见 TA 的回复(interactions: \(interactions.count) 条)——AI 回复链可能断了,查 worker 日志")
        XCTAssertFalse(landed?.content?.isEmpty ?? true, "TA 的回复应有正文")
    }
}
