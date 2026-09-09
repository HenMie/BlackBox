import Foundation
import OpenAPIURLSession
import XCTest
@testable import Networking

/// 打本地 Rust 后端(http://127.0.0.1:8080)的端到端集成测试。
///
/// 手动选择真实环境后运行。不可达、模型错误或终态缺失均报告失败，
/// 不以跳过或 error 事件替代完整聊天成功证据。
final class IntegrationTests: XCTestCase {
    private func waitForSocialTask(_ initial: Components.Schemas.SocialGenerationTask, client: BlackBoxClient) async throws -> Components.Schemas.SocialGenerationTask {
        var task = initial
        let deadline = ContinuousClock.now.advanced(by: .seconds(60))
        while task.status == .queued || task.status == .running {
            guard ContinuousClock.now < deadline else { throw APIError.transport("Social task did not finish within 60 seconds: \(task.id)") }
            try await Task.sleep(for: .seconds(1))
            task = try await client.socialTask(id: task.id)
        }
        guard task.status == .completed else { throw APIError.transport(task.errorMessage ?? "Social task did not complete") }
        return task
    }

    private var baseURL: URL {
        if let value = ProcessInfo.processInfo.environment["BLACKBOX_TEST_BASE_URL"],
           let url = URL(string: value) {
            return url
        }
        return URL(string: "http://127.0.0.1:8080")!
    }

    func testMediaBytesReplayAndAccountIsolation() async throws {
        func registeredClient() async throws -> BlackBoxClient {
            let client = BlackBoxClient(
                baseURL: baseURL,
                refreshTokenStorage: InMemoryRefreshTokenStorage(),
                urlSession: URLSession(configuration: .ephemeral)
            )
            let suffix = UUID().uuidString.prefix(8).lowercased()
            try await client.register(email: "it-media-\(suffix)@example.com", password: "test-pass-\(suffix)", username: "it-media-\(suffix)")
            return client
        }
        let owner = try await registeredClient()
        let stranger = try await registeredClient()
        let png = Data(base64Encoded: "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")!
        let key = IdempotencyKey.make()
        let uploaded = try await owner.uploadFile(data: png, filename: "acceptance.png", idempotencyKey: key)
        XCTAssertEqual(uploaded.mimeType, "image/png")
        let replayed = try await owner.uploadFile(data: png, filename: "acceptance.png", idempotencyKey: key)
        XCTAssertEqual(replayed.id, uploaded.id)
        let received = try await owner.mediaData(id: uploaded.id)
        XCTAssertEqual(received, png)
        do {
            _ = try await stranger.mediaData(id: uploaded.id)
            XCTFail("另一个账号不应读取媒体")
        } catch let APIError.http(statusCode, _, _, retryable) {
            XCTAssertEqual(statusCode, 404)
            XCTAssertFalse(retryable)
        }
        try await owner.logout()
        try await stranger.logout()
    }

    func testDiaryGenerationAndListRoundTrip() async throws {
        let urlSession = URLSession(configuration: .ephemeral)
        let client = BlackBoxClient(baseURL: baseURL, refreshTokenStorage: InMemoryRefreshTokenStorage(), urlSession: urlSession)
        let suffix = UUID().uuidString.prefix(8).lowercased()
        try await client.register(email: "it-diary-\(suffix)@example.com", password: "test-pass-\(suffix)", username: "it-diary-\(suffix)")
        _ = try await client.updateMe(timezone: "UTC")
        let character = try await client.createCharacter(name: "集成测试日记角色")
        let conversation = try await client.createConversation(characterId: character.id, title: "日记上下文")
        let message = try await client.upsertMessage(conversationId: conversation.id, messageId: UUID().uuidString, parts: [.text("今天一起去公园散步，看见了盛开的花，心情很好。")])
        try await client.updateBranchHead(conversationId: conversation.id, messageId: message.id)
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.timeZone = TimeZone(secondsFromGMT: 0)
        formatter.dateFormat = "yyyy-MM-dd"
        let date = formatter.string(from: Date())
        let task = try await waitForSocialTask(try await client.generateDiary(characterId: character.id, date: date, idempotencyKey: IdempotencyKey.make()), client: client)
        let diaryList = try await client.listDiaryEntries(characterId: character.id, from: date, to: date)
        let entry = try XCTUnwrap(diaryList.entries.first(where: { $0.id == task.resultId }))
        XCTAssertFalse(entry.content.isEmpty)
        XCTAssertEqual(entry.entryDate, date)
        XCTAssertEqual(entry.characterId, character.id)
        let listed = try await client.listDiaryEntries(characterId: character.id, from: date, to: date)
        XCTAssertEqual(listed.entries.first(where: { $0.id == entry.id })?.content, entry.content)
        let operationId = try XCTUnwrap(entry.memoryOperationId)
        try await waitForMemoryOperation(characterId: character.id, operationId: operationId, client: client, urlSession: urlSession)
        let completed = try await client.listDiaryEntries(characterId: character.id, from: date, to: date)
        XCTAssertEqual(completed.entries.first(where: { $0.id == entry.id })?.memorySyncStatus, "completed")
        try await client.deleteCharacter(id: character.id)
        try await client.logout()
    }

    func testFullAuthChatFlow() async throws {
        let urlSession = URLSession(configuration: .ephemeral)
        let client = BlackBoxClient(
            baseURL: baseURL,
            refreshTokenStorage: InMemoryRefreshTokenStorage(),
            urlSession: urlSession
        )

        // 0. 可达性探测
        _ = try await client.registerStatus()

        // 1. 注册(随机邮箱)
        let suffix = UUID().uuidString.prefix(8).lowercased()
        let email = "it-\(suffix)@example.com"
        let password = "test-pass-\(suffix)"
        let username = "it-\(suffix)"
        try await client.register(email: email, password: password, username: username)
        let loggedInAfterRegister = try await client.isLoggedIn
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

        // 6. A successful acceptance requires body text and a committed done.
        var sawDone = false
        var receivedText = ""
        var memoryOperationId: String?
        for try await event in client.streamRun(conversationId: conversation.id, text: "你好,请用一句话介绍这次集成测试") {
            if event.type == "error" {
                throw APIError.transport("真实模型返回 error 事件: \(String(describing: event.data))")
            }
            if event.type == "content_chunk", case let .object(data) = event.data,
               case let .string(text) = data["content"] { receivedText += text }
            if event.type == "memory_retain", case let .object(data) = event.data,
               case let .string(operationId) = data["operation_id"] { memoryOperationId = operationId }
            if event.type == "done" {
                guard case let .object(data) = event.data, data["status"] == .string("complete") else {
                    throw APIError.decoding("真实聊天 run 未以 complete 终态结束")
                }
                sawDone = true
            }
        }
        XCTAssertTrue(sawDone)
        XCTAssertFalse(receivedText.isEmpty)
        let history = try await client.listMessages(conversationId: conversation.id)
        XCTAssertEqual(history.messages.last(where: { $0.role == "assistant" })?.textContent, receivedText)
        try await waitForMemoryOperation(characterId: character.id, operationId: XCTUnwrap(memoryOperationId), client: client, urlSession: urlSession)
        try await client.deleteCharacter(id: character.id)

        // 7. logout
        let oldRefreshToken = try await client.session.tokenStore.currentRefreshToken()
        XCTAssertNotNil(oldRefreshToken)
        try await client.logout()
        let loggedInAfterLogout = try await client.isLoggedIn
        XCTAssertFalse(loggedInAfterLogout)

        // 8. refresh 重放应 401(一次性 refresh token,logout 已吊销)
        do {
            try await client.refreshWithTokenForTesting(oldRefreshToken!, urlSession: urlSession)
            XCTFail("已吊销的 refresh token 重放应返回 401")
        } catch let error as APIError {
            XCTAssertEqual(error, .unauthenticated, "期望 unauthenticated,实际: \(error)")
        }
    }

    // Real extraction includes an asynchronous worker and model call, so allow 120s.
    private func waitForMemoryOperation(characterId: String, operationId: String, client: BlackBoxClient, urlSession: URLSession) async throws {
        let deadline = Date().addingTimeInterval(120)
        while Date() < deadline {
            let accessToken = await client.session.tokenStore.currentAccessToken
            let token = try XCTUnwrap(accessToken)
            var request = URLRequest(url: baseURL.appending(path: "api/v1/memory/\(characterId)/operations/\(operationId)"))
            request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
            let (data, response) = try await urlSession.data(for: request)
            XCTAssertEqual((response as? HTTPURLResponse)?.statusCode, 200)
            let operation = try XCTUnwrap(JSONSerialization.jsonObject(with: data) as? [String: Any])
            let status = try XCTUnwrap(operation["status"] as? String)
            if status == "completed" { return }
            if status == "failed" || status == "cancelled" {
                throw APIError.transport("Memory operation \(status): \(operation["error_message"] ?? "")")
            }
            try await Task.sleep(for: .seconds(2))
        }
        throw APIError.transport("Memory operation did not complete within 120s")
    }

    /// 三期动态真链路:generate(手动催更)→ feed 回读(混合 / 单伙伴过滤)→
    /// 点赞目标重放 → 评论(归因身份)→ TA 的 AI 回复异步落库(轮询 interactions,
    /// 依赖所选环境的 worker 在跑)。无可用模型或上游失败均记录为验收失败。
    func testMomentsFeedInteractionFlow() async throws {
        let urlSession = URLSession(configuration: .ephemeral)
        let client = BlackBoxClient(
            baseURL: baseURL,
            refreshTokenStorage: InMemoryRefreshTokenStorage(),
            urlSession: urlSession
        )

        // 0. 可达性探测
        _ = try await client.registerStatus()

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

        // 3. Model/environment failures remain failed acceptance results.
        let task = try await waitForSocialTask(try await client.generateMoment(characterId: character.id, triggerType: "manual", idempotencyKey: IdempotencyKey.make()), client: client)
        let moment = try await client.moment(id: XCTUnwrap(task.resultId))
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

        // 6. 重放相同点赞目标，状态和计数保持不变。
        let liked = try await client.setMomentLike(momentId: moment.id, liked: true)
        XCTAssertTrue(liked, "首次点赞应返回 liked=true")
        let likedAgain = try await client.setMomentLike(momentId: moment.id, liked: true)
        XCTAssertTrue(likedAgain)
        let reread = try await client.momentsFeed(characterId: character.id, limit: 5)
        let row = reread.moments.first { $0.id == moment.id }
        XCTAssertEqual(row?.userLiked, true)
        XCTAssertEqual(row?.likeCount, 1, "点赞后计数应为 1")
        let unliked = try await client.setMomentLike(momentId: moment.id, liked: false)
        XCTAssertFalse(unliked, "提交 false 应取消点赞")
        let unlikedAgain = try await client.setMomentLike(momentId: moment.id, liked: false)
        XCTAssertFalse(unlikedAgain)

        // 7. 评论:归因当前(默认)身份,响应带回身份 id + 用户名
        let comment = try await client.commentOnMoment(
            momentId: moment.id,
            content: "集成测试评论 \(suffix)",
            userProfileId: profile.id,
            idempotencyKey: "moment-comment-\(suffix)"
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
            reply = rows.first { $0.actorType == "ai" && $0.interactionType == "comment" }
            if reply == nil {
                try await Task.sleep(for: .seconds(2))
            }
        }
        let landed = reply
        XCTAssertNotNil(landed, "60s 内未见 TA 的回复(interactions: \(interactions.count) 条)——AI 回复链可能断了,查 worker 日志")
        XCTAssertFalse(landed?.content?.isEmpty ?? true, "TA 的回复应有正文")
    }
}
