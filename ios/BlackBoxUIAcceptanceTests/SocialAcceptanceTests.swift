import XCTest
import UIKit

@MainActor
final class SocialAcceptanceTests: XCTestCase {
    private struct Fixture: Decodable {
        let email: String
        let password: String
        let userId: String
        let characterId: String
        let characterName: String
        let baseURL: String
        let presetId: String?
        let presetName: String?
        let diaryTemplateName: String?
        let momentTemplateName: String?
        let diaryTemplateId: String?
        let momentTemplateId: String?
    }

    private struct SavedSettings: Decodable {
        struct Character: Decodable {
            struct DiaryRule: Decodable { let time: String }
            struct MomentRule: Decodable { let mode: String; let daily_max_posts: Int }
            let diary_enabled: Bool
            let moment_enabled: Bool
            let diary_auto_rule: DiaryRule
            let moment_auto_rule: MomentRule
            let diary_template_id: String?
            let moment_template_id: String?
        }
        struct Model: Decodable {
            struct Generation: Decodable { let max_tokens: Int }
            let assignment_mode: String
            let effective_preset_id: String?
            let generation_config: Generation
        }
        let character: Character
        let diary: Model
        let moment: Model
    }

    private struct Lifecycle: Codable {
        struct TaskState: Codable {
            let id: String
            let kind: String
            let status: String
            let result_id: String?
            let source_interaction_id: String?
            let error_code: String?
            let retryable: Bool
            let attempt: Int
        }
        struct Moment: Codable {
            struct Interaction: Codable {
                let id: String
                let actor_type: String
                let content: String?
                let reply_task_id: String?
                let user_profile_username: String?
            }
            let id: String
            let content: String
            let interactions: [Interaction]
        }
        struct Provider: Codable { let calls: Int; let pending: [Int] }
        struct Network: Codable {
            struct Write: Codable { let path: String; let key: String?; let mode: String; let status: Int? }
            let mode: String
            let blocked: Int
            let logins: Int
            let writes: [Write]
        }
        let tasks: [TaskState]
        let moment: Moment?
        let usage: Int
        let taskReads: Int
        let provider: Provider
        let network: Network
    }

    private var fixture: Fixture?
    private var ownedFixtures: [Fixture] = []
    private var findings: [String] = []

    override func tearDown() async throws {
        XCUIApplication().terminate()
        XCUIDevice.shared.orientation = .portrait
        for fixture in ownedFixtures {
            var request = URLRequest(url: URL(string: "http://127.0.0.1:18082/fixtures/\(fixture.userId)")!)
            request.httpMethod = "DELETE"
            let (_, response) = try await URLSession.shared.data(for: request)
            XCTAssertEqual((response as? HTTPURLResponse)?.statusCode, 204)
        }
        try await super.tearDown()
    }

    func testSocialLight() async throws { try await inspect(darkLarge: false) }
    func testSocialDarkLarge() async throws { try await inspect(darkLarge: true) }

    func testInvalidServerConfigurationIsVisibleWithoutFallback() throws {
        let app = XCUIApplication()
        app.launchArguments = ["-bb.customApiBaseURL", "http://api.example.com", "-bb.appearanceMode", "light"]
        app.launch()
        let error = app.staticTexts["服务器配置无效"]
        try require(error, in: app)
        XCTAssertTrue(app.staticTexts["普通网址请使用 https://，http:// 仅支持本机或局域网调试地址"].exists)
        XCTAssertTrue(app.buttons["重新设置服务器地址"].exists)
        XCTAssertFalse(app.textFields["邮箱"].exists)
        capture(app, "invalid-server-configuration")
        app.terminate()
    }

    private func createFixture(longMoment: Bool = false, settings: Bool = false, lifecycle: Bool = false,
                               seedContent: Bool = false, templates: Bool = false, characterName: String? = nil,
                               longList: Bool = false, memoryCount: Int = 0) async throws -> Fixture {
        var url = URLComponents(string: "http://127.0.0.1:18082/fixtures")!
        url.queryItems = [URLQueryItem(name: "long", value: longMoment ? "1" : "0"),
                          URLQueryItem(name: "settings", value: settings ? "1" : "0"),
                          URLQueryItem(name: "lifecycle", value: lifecycle ? "1" : "0"),
                          URLQueryItem(name: "seed", value: seedContent ? "1" : "0")]
        url.queryItems?.append(URLQueryItem(name: "templates", value: templates ? "1" : "0"))
        url.queryItems?.append(URLQueryItem(name: "longList", value: longList ? "1" : "0"))
        if memoryCount > 0 { url.queryItems?.append(URLQueryItem(name: "memoryCount", value: String(memoryCount))) }
        if let characterName { url.queryItems?.append(URLQueryItem(name: "name", value: characterName)) }
        var request = URLRequest(url: try XCTUnwrap(url.url))
        request.httpMethod = "POST"
        let (data, response) = try await URLSession.shared.data(for: request)
        XCTAssertEqual((response as? HTTPURLResponse)?.statusCode, 201)
        let fixture = try JSONDecoder().decode(Fixture.self, from: data)
        ownedFixtures.append(fixture)
        return fixture
    }

    private func launchFixture(darkLarge: Bool, longMoment: Bool = false, settings: Bool = false, lifecycle: Bool = false,
                               seedContent: Bool = false, templates: Bool = false, characterName: String? = nil,
                               longList: Bool = false, memoryCount: Int = 0) async throws -> XCUIApplication {
        continueAfterFailure = false
        let fixture = try await createFixture(longMoment: longMoment, settings: settings, lifecycle: lifecycle,
                                               seedContent: seedContent, templates: templates, characterName: characterName,
                                               longList: longList, memoryCount: memoryCount)
        self.fixture = fixture
        let app = XCUIApplication()
        let baseURL = fixture.baseURL
        app.launchArguments = ["-bb.customApiBaseURL", baseURL, "-bb.lastLoginEmail", "", "-bb.appearanceMode", darkLarge ? "dark" : "light"]
        if darkLarge { app.launchArguments += ["-UIPreferredContentSizeCategoryName", "UICTContentSizeCategoryAccessibilityM"] }
        app.launch()
        try signIn(fixture, in: app)
        return app
    }

    private func signIn(_ account: Fixture, in app: XCUIApplication) throws {
        try require(app.textFields["邮箱"], in: app)
        app.textFields["邮箱"].tap()
        app.textFields["邮箱"].typeText(account.email)
        app.secureTextFields["密码"].tap()
        app.secureTextFields["密码"].typeText(account.password)
        app.buttons["登录"].tap()
        try require(app.navigationBars["对话"], in: app)
        // Begin page acceptance from the real persisted session, after the system password suggestion.
        app.terminate()
        app.launch()
        try selectTab("发现", in: app)
    }

    private func savedSettings() async throws -> SavedSettings {
        let fixture = try XCTUnwrap(fixture)
        let url = URL(string: "http://127.0.0.1:18082/fixtures/\(fixture.userId)/settings")!
        let (data, response) = try await URLSession.shared.data(from: url)
        XCTAssertEqual((response as? HTTPURLResponse)?.statusCode, 200)
        return try JSONDecoder().decode(SavedSettings.self, from: data)
    }

    private func openPartner(in app: XCUIApplication, characterName: String? = nil) throws {
        let fixture = try XCTUnwrap(fixture)
        try selectTab("伙伴", in: app)
        let partner = app.buttons.matching(NSPredicate(format: "label CONTAINS %@", characterName ?? fixture.characterName)).firstMatch
        try require(partner, in: app)
        partner.tap()
        try require(app.buttons["编辑资料"], in: app)
    }

    private func openAutomation(in app: XCUIApplication) throws {
        try openPartner(in: app)
        app.buttons["编辑资料"].tap()
        let automationButton = app.buttons["自动写日记与发动态"]
        reveal(automationButton, in: app)
        try require(automationButton, in: app)
        automationButton.tap()
        try require(app.switches["自动写日记"], in: app)
    }

    private func triggerTodayDiary(in app: XCUIApplication) throws {
        let write = app.buttons["让 TA 写日记"]
        reveal(write, in: app)
        try require(write, in: app)
        write.tap()
        let start = app.buttons["开始写"]
        try require(start, in: app)
        start.tap()
    }

    private func lifecycleState(for account: Fixture? = nil) async throws -> Lifecycle {
        let fixture = try XCTUnwrap(account ?? fixture)
        let url = URL(string: "http://127.0.0.1:18082/fixtures/\(fixture.userId)/lifecycle")!
        let (data, response) = try await URLSession.shared.data(from: url)
        XCTAssertEqual((response as? HTTPURLResponse)?.statusCode, 200)
        return try JSONDecoder().decode(Lifecycle.self, from: data)
    }

    private func waitForLifecycle(kind: String, status: String, calls: Int) async throws -> Lifecycle {
        let deadline = ContinuousClock.now.advanced(by: .seconds(20))
        repeat {
            let state = try await lifecycleState()
            if state.provider.calls > calls { throw failure("Unexpected duplicate provider request") }
            if let task = state.tasks.first(where: { $0.kind == kind }) {
                if task.status == status && state.provider.calls == calls {
                    return state
                }
                if task.status != status && !["queued", "running"].contains(task.status) {
                    throw failure("Unexpected \(kind) state \(task.status): \(task.error_code ?? "no error code")")
                }
            }
            try await Task.sleep(for: .milliseconds(200))
        } while ContinuousClock.now < deadline
        throw failure("Lifecycle \(kind) did not reach \(status)")
    }

    private func releaseProvider(_ number: Int) async throws {
        let fixture = try XCTUnwrap(fixture)
        var request = URLRequest(url: URL(string: "http://127.0.0.1:18082/fixtures/\(fixture.userId)/lifecycle/release/\(number)")!)
        request.httpMethod = "POST"
        let (_, response) = try await URLSession.shared.data(for: request)
        XCTAssertEqual((response as? HTTPURLResponse)?.statusCode, 204)
    }

    private func setNetwork(_ mode: String) async throws {
        let fixture = try XCTUnwrap(fixture)
        var request = URLRequest(url: URL(string: "http://127.0.0.1:18082/fixtures/\(fixture.userId)/network/\(mode)")!)
        request.httpMethod = "POST"
        let (_, response) = try await URLSession.shared.data(for: request)
        XCTAssertEqual((response as? HTTPURLResponse)?.statusCode, 204)
    }

    private func controlFixture(_ action: String) async throws {
        let account = try XCTUnwrap(fixture)
        var request = URLRequest(url: URL(string: "http://127.0.0.1:18082/fixtures/\(account.userId)/\(action)")!)
        request.httpMethod = "POST"
        let (_, response) = try await URLSession.shared.data(for: request)
        XCTAssertEqual((response as? HTTPURLResponse)?.statusCode, 204)
    }

    func testFailedPreparationRetriesSameTaskAndUncertainDoesNotRetry() async throws {
        let app = try await launchFixture(darkLarge: false, lifecycle: true)
        try await controlFixture("model-key/invalid")
        try openPartner(in: app)
        let generate = app.buttons["让 TA 发一条"]
        reveal(generate, in: app)
        generate.tap()
        let failed = try await waitForLifecycle(kind: "moment", status: "failed", calls: 0)
        let initial = try XCTUnwrap(failed.tasks.first)
        XCTAssertTrue(initial.retryable)
        XCTAssertNil(initial.result_id)
        XCTAssertEqual(failed.usage, 0)
        let retry = app.buttons["再试一次"]
        try require(retry, in: app)
        reveal(retry, in: app)
        capture(app, "generation-preparation-failed")
        app.terminate()
        app.launch()
        try openPartner(in: app)
        reveal(retry, in: app)
        try require(retry, in: app)
        try await controlFixture("model-key/restore")
        retry.tap()
        let running = try await waitForLifecycle(kind: "moment", status: "running", calls: 1)
        XCTAssertEqual(running.tasks.map(\.id), [initial.id])
        XCTAssertEqual(running.tasks.first?.attempt, initial.attempt + 1)
        try await controlFixture("lifecycle/interrupt/1")
        let uncertain = try await waitForLifecycle(kind: "moment", status: "uncertain", calls: 1)
        XCTAssertEqual(uncertain.tasks.map(\.id), [initial.id])
        XCTAssertEqual(uncertain.tasks.first?.retryable, false)
        XCTAssertEqual(uncertain.tasks.first?.error_code, "provider_result_unknown")
        XCTAssertNil(uncertain.tasks.first?.result_id)
        XCTAssertEqual(uncertain.usage, 0)
        try require(app.staticTexts["结果暂未确认"], in: app)
        XCTAssertFalse(retry.exists)
        XCTAssertFalse(app.buttons["查看动态"].exists)
        capture(app, "generation-result-uncertain")
        app.terminate()
        app.launch()
        try openPartner(in: app)
        reveal(app.staticTexts["结果暂未确认"], in: app)
        try require(app.staticTexts["结果暂未确认"], in: app)
        XCTAssertFalse(retry.exists)
        let restored = try await lifecycleState()
        XCTAssertEqual(restored.tasks.map(\.id), [initial.id])
        XCTAssertEqual(restored.provider.calls, 1)
        XCTAssertEqual(restored.usage, 0)
        let evidence = XCTAttachment(data: try JSONEncoder().encode(restored), uniformTypeIdentifier: "public.json")
        evidence.name = "failed-and-uncertain-server-evidence"
        evidence.lifetime = .keepAlways
        add(evidence)
    }

    func testUnreachableServerAtColdStartRecoversAccountAndDraft() async throws {
        let app = try await launchFixture(darkLarge: false, lifecycle: true, seedContent: true)
        let input = try openCommentDraft(in: app)
        input.tap()
        input.typeText("断网启动前保存的草稿")
        app.terminate()
        try await setNetwork("offline")
        app.launch()
        try require(app.staticTexts["暂时无法打开"], in: app)
        XCTAssertFalse(app.buttons["发现"].exists)
        XCTAssertFalse(app.textFields["评论内容"].exists)
        XCTAssertFalse(app.textFields["邮箱"].exists)
        XCTAssertTrue(app.buttons["重试"].isHittable)
        capture(app, "cold-start-unreachable-server")
        let unavailable = try await lifecycleState()
        XCTAssertGreaterThan(unavailable.network.blocked, 0)
        try await setNetwork("online")
        app.buttons["重试"].tap()
        let restored = try openCommentDraft(in: app)
        XCTAssertEqual(restored.value as? String, "断网启动前保存的草稿")
        let recovered = try await lifecycleState()
        XCTAssertEqual(recovered.network.logins, 1)
        capture(app, "cold-start-account-and-draft-recovered")
    }

    private func signOut(in app: XCUIApplication) throws {
        try selectTab("我的", in: app)
        app.buttons["设置"].tap()
        try require(app.buttons["退出登录"], in: app)
        app.buttons["退出登录"].tap()
        let confirmation = app.alerts.buttons["退出登录"]
        try require(confirmation, in: app)
        confirmation.tap()
        try require(app.textFields["邮箱"], in: app)
        XCTAssertFalse(app.buttons["设置"].exists)
    }

    private func openCommentDraft(in app: XCUIApplication) throws -> XCUIElement {
        try selectTab("发现", in: app)
        app.buttons["动态"].firstMatch.tap()
        let comments = app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "评论，当前")).firstMatch
        try require(comments, in: app)
        comments.tap()
        let input = app.textFields["评论内容"]
        try require(input, in: app)
        return input
    }

    func testAccountSwitchIsolatesDraftsAndRunningTasks() async throws {
        let app = try await launchFixture(darkLarge: false, lifecycle: true, seedContent: true, characterName: "甲账号的伙伴")
        let first = try XCTUnwrap(fixture)
        let second = try await createFixture(lifecycle: true, seedContent: true, characterName: "乙账号的伙伴")
        try openPartner(in: app)
        let generate = app.buttons["让 TA 发一条"]
        reveal(generate, in: app)
        generate.tap()
        let started = try await waitForLifecycle(kind: "moment", status: "running", calls: 1)
        let taskID = try XCTUnwrap(started.tasks.first?.id)
        app.navigationBars.buttons.element(boundBy: 0).tap()
        let firstDraft = try openCommentDraft(in: app)
        firstDraft.tap()
        firstDraft.typeText("只属于甲账号的草稿")
        app.navigationBars.buttons.element(boundBy: 0).tap()
        try signOut(in: app)
        XCTAssertFalse(app.staticTexts["只属于甲账号的草稿"].exists)

        app.terminate()
        app.launch()
        try signIn(second, in: app)
        try openPartner(in: app, characterName: second.characterName)
        XCTAssertFalse(app.staticTexts["TA 正在写…"].exists)
        XCTAssertFalse(app.staticTexts[first.characterName].exists)
        let otherState = try await lifecycleState(for: second)
        XCTAssertTrue(otherState.tasks.isEmpty)
        XCTAssertEqual(otherState.provider.calls, 0)
        capture(app, "account-b-without-account-a-task")
        app.navigationBars.buttons.element(boundBy: 0).tap()
        let secondDraft = try openCommentDraft(in: app)
        XCTAssertEqual(secondDraft.value as? String, "说点什么…")
        secondDraft.tap()
        secondDraft.typeText("只属于乙账号的草稿")
        capture(app, "account-b-own-draft")
        app.navigationBars.buttons.element(boundBy: 0).tap()
        try signOut(in: app)

        app.terminate()
        app.launch()
        try signIn(first, in: app)
        let restoredDraft = try openCommentDraft(in: app)
        XCTAssertEqual(restoredDraft.value as? String, "只属于甲账号的草稿")
        XCTAssertFalse(app.staticTexts["只属于乙账号的草稿"].exists)
        capture(app, "account-a-restored-own-draft")
        app.navigationBars.buttons.element(boundBy: 0).tap()
        try openPartner(in: app)
        let writing = app.staticTexts["TA 正在写…"]
        reveal(writing, in: app)
        try require(writing, in: app)
        let restored = try await lifecycleState()
        XCTAssertEqual(restored.tasks.map(\.id), [taskID])
        XCTAssertEqual(restored.provider.calls, 1)
        capture(app, "account-a-restored-running-task")
        try await releaseProvider(1)
        let completed = try await waitForLifecycle(kind: "moment", status: "completed", calls: 1)
        XCTAssertEqual(completed.tasks.map(\.id), [taskID])
        XCTAssertEqual(completed.usage, 1)
        let unchanged = try await lifecycleState(for: second)
        XCTAssertTrue(unchanged.tasks.isEmpty)
        XCTAssertEqual(unchanged.usage, 0)
        let evidence = XCTAttachment(data: try JSONEncoder().encode(["accountA": completed, "accountB": unchanged]), uniformTypeIdentifier: "public.json")
        evidence.name = "account-isolation-server-evidence"
        evidence.lifetime = .keepAlways
        add(evidence)
    }

    func testAccountSwitchDuringReplyKeepsOriginalAttribution() async throws {
        let app = try await launchFixture(darkLarge: false, lifecycle: true, seedContent: true,
                                          characterName: "甲账号回复伙伴")
        let first = try XCTUnwrap(fixture)
        let second = try await createFixture(lifecycle: true, seedContent: true,
                                             characterName: "乙账号回复伙伴")
        let input = try openCommentDraft(in: app)
        input.tap()
        input.typeText("甲账号发送的评论")
        app.buttons["发送评论"].tap()
        let running = try await waitForLifecycle(kind: "moment_reply", status: "running", calls: 1)
        let task = try XCTUnwrap(running.tasks.first)
        let source = try XCTUnwrap(running.moment?.interactions.first { $0.actor_type == "user" })
        XCTAssertEqual(task.source_interaction_id, source.id)
        XCTAssertEqual(source.reply_task_id, task.id)
        try require(app.staticTexts["TA 正在回复"], in: app)
        capture(app, "account-a-reply-running")
        app.navigationBars.buttons.element(boundBy: 0).tap()
        try signOut(in: app)

        app.terminate()
        app.launch()
        try signIn(second, in: app)
        _ = try openCommentDraft(in: app)
        XCTAssertFalse(app.staticTexts["甲账号发送的评论"].exists)
        XCTAssertFalse(app.staticTexts["TA 正在回复"].exists)
        try await releaseProvider(1)
        let completed = try await waitForLifecycle(kind: "moment_reply", status: "completed", calls: 1)
        // Reload the active account after the other account's reply commits.
        app.terminate()
        app.launch()
        _ = try openCommentDraft(in: app)
        XCTAssertFalse(app.staticTexts["甲账号发送的评论"].exists)
        XCTAssertFalse(app.staticTexts["原生生命周期测试内容 1"].exists)
        let other = try await lifecycleState(for: second)
        XCTAssertTrue(other.tasks.isEmpty)
        XCTAssertTrue(try XCTUnwrap(other.moment?.interactions).isEmpty)
        XCTAssertEqual(other.provider.calls, 0)
        XCTAssertEqual(other.usage, 0)
        capture(app, "account-b-after-account-a-reply-completed")
        app.navigationBars.buttons.element(boundBy: 0).tap()
        try signOut(in: app)

        app.terminate()
        app.launch()
        try signIn(first, in: app)
        _ = try openCommentDraft(in: app)
        try require(app.staticTexts["原生生命周期测试内容 1"], in: app)
        XCTAssertEqual(app.staticTexts.matching(identifier: "甲账号发送的评论").count, 1)
        XCTAssertEqual(app.staticTexts.matching(identifier: "原生生命周期测试内容 1").count, 1)
        XCTAssertFalse(app.staticTexts["TA 正在回复"].exists)
        let restored = try await lifecycleState()
        XCTAssertEqual(restored.tasks.map(\.id), [task.id])
        XCTAssertEqual(restored.tasks.first?.result_id, completed.tasks.first?.result_id)
        XCTAssertEqual(restored.provider.calls, 1)
        XCTAssertEqual(restored.usage, 1)
        let interactions = try XCTUnwrap(restored.moment?.interactions)
        XCTAssertEqual(interactions.count, 2)
        XCTAssertEqual(interactions.first { $0.actor_type == "user" }?.id, source.id)
        XCTAssertEqual(interactions.first { $0.actor_type == "user" }?.user_profile_username,
                       source.user_profile_username)
        XCTAssertEqual(restored.tasks.first?.source_interaction_id, source.id)
        capture(app, "account-a-original-reply-restored-once")
        let evidence = XCTAttachment(data: try JSONEncoder().encode(["accountA": restored, "accountB": other]),
                                     uniformTypeIdentifier: "public.json")
        evidence.name = "reply-account-isolation-server-evidence"
        evidence.lifetime = .keepAlways
        add(evidence)
    }

    private func saveServer(_ address: String?, in app: XCUIApplication) throws {
        let server = app.buttons["自定义服务器地址,点按修改"]
        try require(server, in: app)
        server.tap()
        let field = app.textFields["服务器地址"]
        try require(field, in: app)
        if let address {
            field.tap()
            field.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: 160))
            field.typeText(address)
            XCTAssertEqual(field.value as? String, address)
        }
        app.buttons["保存"].tap()
        XCTAssertTrue(app.navigationBars["服务器地址"].waitForNonExistence(timeout: 15))
        try require(app.textFields["邮箱"], in: app)
    }

    func testServerSwitchKeepsSameAccountDraftsSeparate() async throws {
        let app = try await launchFixture(darkLarge: false, lifecycle: true, seedContent: true)
        let account = try XCTUnwrap(fixture)
        let otherServer = try await createFixture(lifecycle: true, seedContent: true)
        let firstDraft = try openCommentDraft(in: app)
        firstDraft.tap()
        firstDraft.typeText("仅属于服务器甲的草稿")
        app.navigationBars.buttons.element(boundBy: 0).tap()
        try signOut(in: app)

        // Persist the initial address through the actual settings UI before removing its launch override.
        try saveServer(nil, in: app)
        app.terminate()
        XCTAssertEqual(app.launchArguments.first, "-bb.customApiBaseURL")
        app.launchArguments = Array(app.launchArguments.dropFirst(2))
        app.launch()
        try saveServer(otherServer.baseURL, in: app)
        try signIn(account, in: app)
        let secondDraft = try openCommentDraft(in: app)
        XCTAssertEqual(secondDraft.value as? String, "说点什么…")
        secondDraft.tap()
        secondDraft.typeText("仅属于服务器乙的草稿")
        capture(app, "server-b-same-account-separate-draft")
        let routedToB = try await lifecycleState(for: otherServer)
        XCTAssertEqual(routedToB.network.logins, 1)
        app.navigationBars.buttons.element(boundBy: 0).tap()
        try signOut(in: app)

        try saveServer(account.baseURL, in: app)
        try signIn(account, in: app)
        let restored = try openCommentDraft(in: app)
        XCTAssertEqual(restored.value as? String, "仅属于服务器甲的草稿")
        capture(app, "server-a-same-account-draft-restored")
        let routedToA = try await lifecycleState()
        XCTAssertEqual(routedToA.network.logins, 2)
        XCTAssertEqual(routedToA.provider.calls, 0)
        let evidence = XCTAttachment(data: try JSONEncoder().encode(["serverA": routedToA, "serverB": routedToB]), uniformTypeIdentifier: "public.json")
        evidence.name = "server-isolation-routing-evidence"
        evidence.lifetime = .keepAlways
        add(evidence)
    }

    func testLostResponsesAndOfflineRecoveryReuseOriginalWrites() async throws {
        let app = try await launchFixture(darkLarge: false, lifecycle: true)
        try openPartner(in: app)
        let generate = app.buttons["让 TA 发一条"]
        reveal(generate, in: app)
        try await setNetwork("drop-writes")
        generate.tap()
        let started = try await waitForLifecycle(kind: "moment", status: "running", calls: 1)
        let taskID = try XCTUnwrap(started.tasks.first?.id)
        let retry = app.buttons["再试一次"]
        try require(retry, in: app)
        capture(app, "moment-response-lost")
        app.terminate()
        try await setNetwork("online")
        app.launch()
        try openPartner(in: app)
        reveal(retry, in: app)
        try require(retry, in: app)
        retry.tap()
        XCTAssertTrue(retry.waitForNonExistence(timeout: 15))
        let confirmed = try await lifecycleState()
        XCTAssertEqual(confirmed.tasks.map(\.id), [taskID])
        XCTAssertEqual(confirmed.provider.calls, 1)

        try await setNetwork("offline")
        let refresh = app.buttons["状态没刷出来，请重试"]
        try require(refresh, in: app)
        reveal(refresh, in: app)
        capture(app, "moment-offline-with-task")
        try await releaseProvider(1)
        _ = try await waitForLifecycle(kind: "moment", status: "completed", calls: 1)
        try await setNetwork("online")
        refresh.tap()
        let viewMoment = app.buttons["查看动态"]
        try require(viewMoment, in: app)
        reveal(viewMoment, in: app)
        viewMoment.tap()
        try require(app.staticTexts["原生生命周期测试内容 1"], in: app)

        let comments = app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "评论，当前")).firstMatch
        comments.tap()
        let input = app.textFields["评论内容"]
        try require(input, in: app)
        input.tap()
        input.typeText("响应丢失评论")
        try await setNetwork("drop-writes")
        app.buttons["发送评论"].tap()
        let replying = try await waitForLifecycle(kind: "moment_reply", status: "running", calls: 2)
        let sourceID = try XCTUnwrap(replying.moment?.interactions.first { $0.actor_type == "user" }?.id)
        let retryComment = app.buttons["再试一次发送评论"]
        try require(retryComment, in: app)
        capture(app, "comment-response-lost")
        app.terminate()
        try await setNetwork("online")
        app.launch()
        try selectTab("发现", in: app)
        app.buttons["动态"].firstMatch.tap()
        try require(comments, in: app)
        comments.tap()
        try require(retryComment, in: app)
        reveal(retryComment, in: app)
        retryComment.tap()
        XCTAssertTrue(retryComment.waitForNonExistence(timeout: 15))
        XCTAssertEqual(input.value as? String, "说点什么…")
        try await releaseProvider(2)
        let completed = try await waitForLifecycle(kind: "moment_reply", status: "completed", calls: 2)
        try require(app.staticTexts["原生生命周期测试内容 2"], in: app)
        XCTAssertEqual(app.staticTexts.matching(identifier: "响应丢失评论").count, 1)
        XCTAssertEqual(completed.moment?.interactions.count, 2)
        XCTAssertEqual(completed.moment?.interactions.first { $0.actor_type == "user" }?.id, sourceID)
        XCTAssertEqual(completed.tasks.count, 2)
        XCTAssertEqual(completed.usage, 2)
        XCTAssertGreaterThan(completed.network.blocked, 0)
        for path in ["/api/v1/moments/generate", "/api/v1/moments/\(try XCTUnwrap(completed.moment?.id))/comment"] {
            let writes = completed.network.writes.filter { $0.path == path }
            XCTAssertGreaterThanOrEqual(writes.count, 2)
            XCTAssertEqual(Set(writes.compactMap(\.key)).count, 1)
            XCTAssertTrue(writes.contains { $0.mode == "drop-writes" && (200..<300).contains($0.status ?? 0) })
            XCTAssertTrue(writes.contains { $0.mode == "online" && (200..<300).contains($0.status ?? 0) })
        }
        capture(app, "lost-response-recovered-once")
        let evidence = XCTAttachment(data: try JSONEncoder().encode(completed), uniformTypeIdentifier: "public.json")
        evidence.name = "network-recovery-server-evidence"
        evidence.lifetime = .keepAlways
        add(evidence)
    }

    private func checkBackgroundPollingStops(_ app: XCUIApplication) async throws {
        let navigationFrame = app.navigationBars.firstMatch.frame
        XCUIDevice.shared.press(.home)
        try await Task.sleep(for: .seconds(1))
        let settled = try await lifecycleState().taskReads
        // Observe more than one polling interval while the real app is in the background.
        try await Task.sleep(for: .seconds(3))
        let stillBackground = try await lifecycleState().taskReads
        XCTAssertEqual(stillBackground, settled)
        app.activate()
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 10))
        let restoredFrame = NSPredicate { _, _ in app.navigationBars.firstMatch.frame == navigationFrame }
        let restored = await XCTWaiter.fulfillment(of: [XCTNSPredicateExpectation(predicate: restoredFrame, object: nil)], timeout: 10)
        XCTAssertEqual(restored, .completed)
    }

    func testMomentAndReplyRecoverAcrossNavigationAndRestart() async throws {
        let app = try await launchFixture(darkLarge: false, lifecycle: true)
        try openPartner(in: app)
        let generate = app.buttons["让 TA 发一条"]
        reveal(generate, in: app)
        try require(generate, in: app)
        generate.tap()
        let started = try await waitForLifecycle(kind: "moment", status: "running", calls: 1)
        let momentTaskID = try XCTUnwrap(started.tasks.first?.id)
        try require(app.staticTexts["TA 正在写…"], in: app)
        XCTAssertFalse(generate.isEnabled)
        capture(app, "moment-generating")

        app.navigationBars.buttons.element(boundBy: 0).tap()
        try selectTab("发现", in: app)
        try openPartner(in: app)
        reveal(app.staticTexts["TA 正在写…"], in: app)
        try require(app.staticTexts["TA 正在写…"], in: app)
        try await checkBackgroundPollingStops(app)
        app.terminate()
        app.launch()
        try openPartner(in: app)
        reveal(app.staticTexts["TA 正在写…"], in: app)
        try require(app.staticTexts["TA 正在写…"], in: app)
        let restored = try await lifecycleState()
        XCTAssertEqual(restored.tasks.map(\.id), [momentTaskID])
        XCTAssertEqual(restored.provider.calls, 1)
        capture(app, "moment-running-after-restart")

        try await releaseProvider(1)
        _ = try await waitForLifecycle(kind: "moment", status: "completed", calls: 1)
        let viewMoment = app.buttons["查看动态"]
        try require(viewMoment, in: app)
        reveal(viewMoment, in: app)
        viewMoment.tap()
        try require(app.staticTexts["原生生命周期测试内容 1"], in: app)
        let comments = app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "评论，当前")).firstMatch
        comments.tap()
        let input = app.textFields["评论内容"]
        try require(input, in: app)
        input.tap()
        input.typeText("生命周期评论")
        app.buttons["发送评论"].tap()
        let replying = try await waitForLifecycle(kind: "moment_reply", status: "running", calls: 2)
        let replyTask = try XCTUnwrap(replying.tasks.first { $0.kind == "moment_reply" })
        let source = try XCTUnwrap(replying.moment?.interactions.first { $0.actor_type == "user" })
        XCTAssertEqual(replyTask.source_interaction_id, source.id)
        XCTAssertEqual(source.reply_task_id, replyTask.id)
        try require(app.staticTexts["TA 正在回复"], in: app)
        try await checkBackgroundPollingStops(app)
        app.terminate()
        app.launch()
        try selectTab("发现", in: app)
        app.buttons["动态"].firstMatch.tap()
        try require(comments, in: app)
        comments.tap()
        try require(app.staticTexts["TA 正在回复"], in: app)
        XCTAssertEqual(app.staticTexts.matching(identifier: "生命周期评论").count, 1)
        capture(app, "reply-running-after-restart")

        try await releaseProvider(2)
        let completed = try await waitForLifecycle(kind: "moment_reply", status: "completed", calls: 2)
        try require(app.staticTexts["原生生命周期测试内容 2"], in: app)
        XCTAssertEqual(app.staticTexts.matching(identifier: "原生生命周期测试内容 2").count, 1)
        XCTAssertEqual(completed.tasks.count, 2)
        XCTAssertEqual(completed.usage, 2)
        let interactions = try XCTUnwrap(completed.moment?.interactions)
        XCTAssertEqual(interactions.count, 2)
        XCTAssertEqual(interactions.first { $0.actor_type == "user" }?.user_profile_username, source.user_profile_username)
        XCTAssertEqual(completed.tasks.first { $0.kind == "moment_reply" }?.id, replyTask.id)
        capture(app, "reply-complete-once")
        let evidence = XCTAttachment(data: try JSONEncoder().encode(completed), uniformTypeIdentifier: "public.json")
        evidence.name = "lifecycle-server-evidence"
        evidence.lifetime = .keepAlways
        add(evidence)
    }

    func testDiaryRecoversAndReopensSameResult() async throws {
        let app = try await launchFixture(darkLarge: false, lifecycle: true)
        try openPartner(in: app)
        try triggerTodayDiary(in: app)
        let started = try await waitForLifecycle(kind: "diary", status: "running", calls: 1)
        let taskID = try XCTUnwrap(started.tasks.first?.id)
        let writing = app.staticTexts.matching(NSPredicate(format: "label ENDSWITH %@", "TA 正在写…")).firstMatch
        try require(writing, in: app)
        try await checkBackgroundPollingStops(app)
        app.navigationBars.buttons.element(boundBy: 0).tap()
        try selectTab("发现", in: app)
        app.terminate()
        app.launch()
        try openPartner(in: app)
        reveal(writing, in: app)
        try require(writing, in: app)
        let restored = try await lifecycleState()
        XCTAssertEqual(restored.tasks.map(\.id), [taskID])
        XCTAssertEqual(restored.provider.calls, 1)
        capture(app, "diary-running-after-restart")
        try await releaseProvider(1)
        let completed = try await waitForLifecycle(kind: "diary", status: "completed", calls: 1)
        XCTAssertNotNil(completed.tasks.first?.result_id)
        let read = app.buttons["阅读日记"]
        try require(read, in: app)
        reveal(read, in: app)
        read.tap()
        try require(app.staticTexts["原生生命周期测试内容 1"], in: app)
        capture(app, "diary-completed-result")
        app.navigationBars.buttons.element(boundBy: 0).tap()
        try triggerTodayDiary(in: app)
        try require(app.staticTexts["原生生命周期测试内容 1"], in: app)
        let reopened = try await lifecycleState()
        XCTAssertEqual(reopened.tasks.map(\.id), [taskID])
        XCTAssertEqual(reopened.tasks.first?.result_id, completed.tasks.first?.result_id)
        XCTAssertEqual(reopened.provider.calls, 1)
        XCTAssertEqual(reopened.usage, 1)
        capture(app, "diary-reopened-existing-result")
    }

    func testDiaryResponseLossReusesOriginalTask() async throws {
        let app = try await launchFixture(darkLarge: false, lifecycle: true)
        try openPartner(in: app)
        try await setNetwork("drop-writes")
        try triggerTodayDiary(in: app)
        let started = try await waitForLifecycle(kind: "diary", status: "running", calls: 1)
        let taskID = try XCTUnwrap(started.tasks.first?.id)
        let retry = app.buttons["再试一次"]
        try require(retry, in: app)
        capture(app, "diary-response-lost")
        app.terminate()
        try await setNetwork("online")
        app.launch()
        try openPartner(in: app)
        reveal(retry, in: app)
        try require(retry, in: app)
        retry.tap()
        XCTAssertTrue(retry.waitForNonExistence(timeout: 15))
        let confirmed = try await lifecycleState()
        XCTAssertEqual(confirmed.tasks.map(\.id), [taskID])
        XCTAssertEqual(confirmed.provider.calls, 1)
        try await releaseProvider(1)
        let completed = try await waitForLifecycle(kind: "diary", status: "completed", calls: 1)
        let read = app.buttons["阅读日记"]
        try require(read, in: app)
        reveal(read, in: app)
        read.tap()
        try require(app.staticTexts["原生生命周期测试内容 1"], in: app)
        XCTAssertEqual(completed.usage, 1)
        XCTAssertEqual(confirmed.tasks.count, 1)
        capture(app, "diary-response-recovered")
    }

    func testAutomationSaveAndDiscardAcrossRestart() async throws {
        let app = try await launchFixture(darkLarge: false, templates: true)
        try openAutomation(in: app)
        app.switches["自动写日记"].switches.firstMatch.tap()
        XCTAssertEqual(app.switches["自动写日记"].value as? String, "1")
        app.switches["自动发动态"].switches.firstMatch.tap()
        XCTAssertEqual(app.switches["自动发动态"].value as? String, "1")
        capture(app, "automation-before-mode-selection")
        let mode = app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "发布方式")).firstMatch
        reveal(mode, in: app)
        try require(mode, in: app)
        mode.tap()
        app.buttons["概率"].tap()
        let templates = app.buttons.matching(identifier: "表达模板")
        try require(templates.firstMatch, in: app)
        templates.firstMatch.tap()
        let diaryTemplate = app.buttons[try XCTUnwrap(fixture?.diaryTemplateName)]
        try require(diaryTemplate, in: app)
        diaryTemplate.tap()
        app.navigationBars["表达模板"].buttons.element(boundBy: 0).tap()
        let momentPickers = app.buttons.matching(identifier: "表达模板")
        try require(momentPickers.firstMatch, in: app)
        momentPickers.element(boundBy: 1).tap()
        let momentTemplate = app.buttons[try XCTUnwrap(fixture?.momentTemplateName)]
        try require(momentTemplate, in: app)
        momentTemplate.tap()
        app.navigationBars["表达模板"].buttons.element(boundBy: 0).tap()
        XCTAssertTrue(app.buttons.matching(NSPredicate(format: "label CONTAINS %@", "检查间隔")).firstMatch.exists)
        mode.tap()
        app.buttons["定时"].tap()
        try require(app.staticTexts["发布时间"], in: app)
        mode.tap()
        app.buttons["随机时间段"].tap()
        reveal(app.staticTexts["开始时间"], in: app)
        try require(app.staticTexts["开始时间"], in: app)
        reveal(app.staticTexts["结束时间"], in: app)
        try require(app.staticTexts["结束时间"], in: app)
        XCTAssertTrue(app.staticTexts["每天最多发 1 条"].exists)
        mode.tap()
        app.buttons["概率"].tap()
        app.buttons["保存"].tap()
        try require(app.buttons["自动写日记与发动态"], in: app)
        let saved = try await savedSettings().character
        XCTAssertTrue(saved.diary_enabled)
        XCTAssertTrue(saved.moment_enabled)
        XCTAssertEqual(saved.diary_auto_rule.time, "23:00")
        XCTAssertEqual(saved.moment_auto_rule.mode, "probability")
        XCTAssertEqual(saved.moment_auto_rule.daily_max_posts, 2)
        XCTAssertEqual(saved.diary_template_id, fixture?.diaryTemplateId)
        XCTAssertEqual(saved.moment_template_id, fixture?.momentTemplateId)

        app.terminate()
        app.launch()
        try openAutomation(in: app)
        XCTAssertEqual(app.switches["自动写日记"].value as? String, "1")
        XCTAssertEqual(app.switches["自动发动态"].value as? String, "1")
        capture(app, "automation-saved-after-restart")
        app.switches["自动写日记"].switches.firstMatch.tap()
        XCTAssertEqual(app.switches["自动写日记"].value as? String, "0")
        app.buttons["取消"].tap()
        try require(app.buttons["放弃修改"], in: app)
        app.buttons["放弃修改"].tap()
        try require(app.buttons["自动写日记与发动态"], in: app)
        let afterDiscard = try await savedSettings().character
        XCTAssertTrue(afterDiscard.diary_enabled)
        app.buttons["自动写日记与发动态"].tap()
        try require(app.switches["自动写日记"], in: app)
        XCTAssertEqual(app.switches["自动写日记"].value as? String, "1")
    }

    private func openModel(_ title: String, in app: XCUIApplication) throws {
        try selectTab("我的", in: app)
        app.buttons["设置"].tap()
        reveal(app.buttons[title], in: app)
        app.buttons[title].tap()
        try require(app.navigationBars[title], in: app)
        let advanced = app.buttons["高级参数"]
        try require(advanced, in: app)
        advanced.tap()
        try require(app.textFields["最大回复长度"], in: app)
    }

    func testTaskModelsPersistEffectiveSelection() async throws {
        let app = try await launchFixture(darkLarge: false, settings: true)
        for title in ["日记模型", "动态模型"] {
            if title == "动态模型" { app.terminate(); app.launch() }
            try openModel(title, in: app)
            app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "使用模型")).firstMatch.tap()
            let preset = app.buttons[try XCTUnwrap(fixture?.presetName)]
            try require(preset, in: app)
            preset.tap()
            let tokens = app.textFields["最大回复长度"]
            try require(tokens, in: app)
            tokens.doubleTap()
            tokens.typeText("1024")
            XCTAssertEqual(tokens.value as? String, "1024")
            app.buttons["保存"].tap()
            guard app.navigationBars[title].waitForNonExistence(timeout: 15) else {
                capture(app, "task-model-save-not-dismissed")
                throw failure("Model settings did not finish saving")
            }
            let saved = try await savedSettings()
            let model = title == "日记模型" ? saved.diary : saved.moment
            XCTAssertEqual(model.assignment_mode, "custom")
            XCTAssertEqual(model.effective_preset_id, fixture?.presetId)
            XCTAssertEqual(model.generation_config.max_tokens, 1024)
        }
        app.terminate()
        app.launch()
        try openModel("日记模型", in: app)
        XCTAssertEqual(app.textFields["最大回复长度"].value as? String, "1024")
        XCTAssertTrue(app.buttons.matching(NSPredicate(format: "label CONTAINS %@", try XCTUnwrap(fixture?.presetName))).firstMatch.exists)
        capture(app, "task-model-saved-after-restart")
    }

    func testTaskModelValidationIsVisibleAndKeepsInput() async throws {
        let app = try await launchFixture(darkLarge: false, settings: true)
        try openModel("日记模型", in: app)
        app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "使用模型")).firstMatch.tap()
        let preset = app.buttons[try XCTUnwrap(fixture?.presetName)]
        try require(preset, in: app)
        preset.tap()
        let tokens = app.textFields["最大回复长度"]
        tokens.doubleTap()
        tokens.typeText("99999")
        XCTAssertEqual(tokens.value as? String, "99999")
        app.buttons["保存"].tap()
        let error = app.staticTexts["最大回复长度须为 1–4096 之间的整数"]
        try require(error, in: app)
        capture(app, "task-model-invalid-output")
        XCTAssertTrue(error.isHittable)
        XCTAssertFalse(app.keyboards.firstMatch.exists)
        XCTAssertEqual(tokens.value as? String, "99999")
        let saved = try await savedSettings()
        XCTAssertEqual(saved.diary.assignment_mode, "follow_admin")
    }

    func testMonthSelectionAndReversibleLongMoment() async throws {
        let app = try await launchFixture(darkLarge: false, longMoment: true)
        app.buttons["动态"].firstMatch.tap()
        let expand = app.buttons["展开全文"]
        try require(expand, in: app)
        let content = app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH %@", "长文起点")).firstMatch
        let collapsedHeight = content.frame.height
        expand.tap()
        let collapse = app.buttons["收起全文"]
        try require(collapse, in: app)
        XCTAssertGreaterThan(content.frame.height, collapsedHeight)
        capture(app, "long-moment-expanded")
        reveal(collapse, in: app)
        collapse.tap()
        try require(expand, in: app)
        XCTAssertEqual(content.frame.height, collapsedHeight, accuracy: 1)
        capture(app, "long-moment-collapsed")
        app.navigationBars.buttons.element(boundBy: 0).tap()
        app.buttons["日记"].firstMatch.tap()
        try require(app.buttons["选择日记月份"], in: app)
        app.buttons["选择日记月份"].tap()
        try require(app.pickerWheels.firstMatch, in: app)
        XCTAssertGreaterThanOrEqual(app.pickerWheels.count, 2)
        capture(app, "diary-month-picker")
        app.buttons["查看"].tap()
        try require(app.buttons["选择日记月份"], in: app)
        let selectedMonth = app.buttons["选择日记月份"].value as? String
        app.buttons["上个月"].tap()
        XCTAssertNotEqual(app.buttons["选择日记月份"].value as? String, selectedMonth)
        app.buttons["回到本月"].tap()
        XCTAssertEqual(app.buttons["选择日记月份"].value as? String, selectedMonth)
    }

    func testDiaryDynamicTypeMatchesBodyScale() async throws {
        let app = try await launchFixture(darkLarge: true)
        app.buttons["日记"].firstMatch.tap()
        let entry = app.buttons.matching(NSPredicate(format: "label CONTAINS %@", "今天的小事")).firstMatch
        try require(entry, in: app)
        entry.tap()
        let sample = "今天在图书馆读了关于京都庭园的书，回家后练习了二十分钟日语听力。"
        let paragraph = app.staticTexts[sample]
        try require(paragraph, in: app)
        let font = UIFont.preferredFont(forTextStyle: .body,
            compatibleWith: UITraitCollection(preferredContentSizeCategory: .accessibilityMedium))
        let style = NSMutableParagraphStyle()
        style.lineSpacing = 3 * font.pointSize / 17
        let bounds = (sample as NSString).boundingRect(
            with: CGSize(width: paragraph.frame.width, height: .greatestFiniteMagnitude),
            options: [.usesLineFragmentOrigin, .usesFontLeading],
            attributes: [.font: font, .paragraphStyle: style], context: nil)
        // One line allows for renderer-specific wrapping; a second Dynamic Type scale exceeds it.
        XCTAssertLessThanOrEqual(paragraph.frame.height, ceil(bounds.height) + font.lineHeight)
        capture(app, "diary-dynamic-type")
    }

    func testDiaryRotationPreservesReadableContent() async throws {
        let app = try await launchFixture(darkLarge: false)
        app.buttons["日记"].firstMatch.tap()
        let entry = app.buttons.matching(NSPredicate(format: "label CONTAINS %@", "今天的小事")).firstMatch
        try require(entry, in: app)
        entry.tap()
        try require(app.staticTexts["今天的小事"], in: app)
        XCUIDevice.shared.orientation = .landscapeLeft
        let landscape = NSPredicate { _, _ in
            app.windows.firstMatch.frame.width > app.windows.firstMatch.frame.height
        }
        let rotated = await XCTWaiter.fulfillment(of: [XCTNSPredicateExpectation(predicate: landscape, object: nil)], timeout: 10)
        capture(app, "diary-rotation-landscape")
        XCTAssertEqual(rotated, .completed)
        XCTAssertTrue(app.staticTexts["今天的小事"].isHittable)
        XCTAssertLessThanOrEqual(app.staticTexts["今天的小事"].frame.width, 760)
        XCUIDevice.shared.orientation = .portrait
        let portrait = NSPredicate { _, _ in
            app.windows.firstMatch.frame.height > app.windows.firstMatch.frame.width
        }
        let restored = await XCTWaiter.fulfillment(of: [XCTNSPredicateExpectation(predicate: portrait, object: nil)], timeout: 10)
        XCTAssertEqual(restored, .completed)
        XCTAssertTrue(app.staticTexts["今天的小事"].isHittable)
        capture(app, "diary-rotation-portrait")
    }

    func testThousandMomentScrollPerformanceAndInteraction() async throws {
        struct FeedEvidence: Codable { let count: Int; let cursors: [String] }
        let app = try await launchFixture(darkLarge: false, longList: true)
        app.buttons["动态"].firstMatch.tap()
        let comments = app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "评论，当前"))
        try require(comments.firstMatch, in: app)
        capture(app, "thousand-moments-before-scroll")
        let options = XCTMeasureOptions()
        options.iterationCount = 3
        measure(metrics: [XCTClockMetric(), XCTCPUMetric(application: app), XCTMemoryMetric(application: app)],
                options: options) {
            for _ in 0..<8 { app.swipeUp() }
        }
        let account = try XCTUnwrap(fixture)
        let url = try XCTUnwrap(URL(string: "http://127.0.0.1:18082/fixtures/\(account.userId)/feed"))
        let (data, response) = try await URLSession.shared.data(from: url)
        XCTAssertEqual((response as? HTTPURLResponse)?.statusCode, 200)
        let evidence = try JSONDecoder().decode(FeedEvidence.self, from: data)
        XCTAssertEqual(evidence.count, 1000)
        XCTAssertTrue(evidence.cursors.contains { !$0.isEmpty }, "Scrolling must request another real page")
        let visibleComments = try XCTUnwrap(comments.allElementsBoundByIndex.first { $0.isHittable })
        visibleComments.tap()
        let input = app.textFields["评论内容"]
        reveal(input, in: app)
        try require(input, in: app)
        input.tap()
        input.typeText("滚动后的草稿")
        XCTAssertEqual(input.value as? String, "滚动后的草稿")
        XCTAssertTrue(app.buttons["发送评论"].isHittable)
        capture(app, "thousand-moments-comment-after-scroll")
        let attachment = XCTAttachment(data: data, uniformTypeIdentifier: "public.json")
        attachment.name = "thousand-moment-feed-evidence"
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    func testLargeMemoryListScrollPerformanceAndPagination() async throws {
        struct MemoryEvidence: Codable {
            struct PageRequest: Codable { let limit: Int; let offset: Int }
            let count: Int
            let requests: [PageRequest]
        }
        let app = try await launchFixture(darkLarge: false, memoryCount: 500)
        try openPartner(in: app)
        let countLabel = app.staticTexts.matching(NSPredicate(format: "label CONTAINS %@", "共同记忆 500 条")).firstMatch
        try require(countLabel, in: app)
        let previewRow = app.staticTexts.matching(NSPredicate(format: "label CONTAINS %@", "共同记忆条目 0001")).firstMatch
        reveal(previewRow, in: app)
        try require(previewRow, in: app)
        capture(app, "large-memory-partner-preview")

        let seeAll = app.buttons["character-memory-see-all"]
        reveal(seeAll, in: app)
        try require(seeAll, in: app)
        seeAll.tap()
        try require(app.navigationBars["TA 的记忆"], in: app)
        try require(app.staticTexts["共同记忆 500 条"], in: app)
        try require(app.staticTexts.matching(NSPredicate(format: "label CONTAINS %@", "共同记忆条目 0001")).firstMatch, in: app)
        capture(app, "large-memory-list-before-scroll")

        let options = XCTMeasureOptions()
        options.iterationCount = 3
        measure(metrics: [XCTClockMetric(), XCTCPUMetric(application: app), XCTMemoryMetric(application: app)],
                options: options) {
            for _ in 0..<8 { app.swipeUp() }
        }

        let account = try XCTUnwrap(fixture)
        let url = try XCTUnwrap(URL(string: "http://127.0.0.1:18082/fixtures/\(account.userId)/memories"))
        let (data, response) = try await URLSession.shared.data(from: url)
        XCTAssertEqual((response as? HTTPURLResponse)?.statusCode, 200)
        let evidence = try JSONDecoder().decode(MemoryEvidence.self, from: data)
        XCTAssertEqual(evidence.count, 500)
        XCTAssertTrue(evidence.requests.contains { $0.limit == 3 && $0.offset == 0 }, "Partner preview must request only 3 items")
        XCTAssertTrue(evidence.requests.contains { $0.offset == 0 && $0.limit >= 50 }, "Memory list must fetch first page")
        XCTAssertTrue(evidence.requests.contains { $0.offset > 0 }, "Scrolling 500 memories must request paginated offsets")
        XCTAssertTrue(app.navigationBars["TA 的记忆"].buttons.element(boundBy: 0).isHittable)
        capture(app, "large-memory-list-after-scroll")
        let attachment = XCTAttachment(data: data, uniformTypeIdentifier: "public.json")
        attachment.name = "large-memory-list-evidence"
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    func testDarkLargeLandscapeAndKeyboardReachability() async throws {
        let app = try await launchFixture(darkLarge: true, settings: true, seedContent: true)
        let input = try openCommentDraft(in: app)
        try await setOrientation(.landscapeLeft, in: app, name: "dark-large-comment-landscape")
        let scroller = app.collectionViews.firstMatch.exists ? app.collectionViews.firstMatch : app.scrollViews.firstMatch
        for _ in 0..<6 where !input.isHittable { scroller.swipeUp() }
        try require(input, in: app)
        input.tap()
        input.typeText("深色大字横屏键盘输入")
        XCTAssertEqual(input.value as? String, "深色大字横屏键盘输入")
        let send = app.buttons["发送评论"]
        try require(send, in: app)
        XCTAssertTrue(send.isHittable)
        XCTAssertGreaterThanOrEqual(send.frame.width.rounded(), 44)
        XCTAssertGreaterThanOrEqual(send.frame.height.rounded(), 44)
        let landscapeWindow = app.windows.firstMatch.frame
        XCTAssertGreaterThanOrEqual(send.frame.minX.rounded(), landscapeWindow.minX.rounded())
        XCTAssertLessThanOrEqual(send.frame.maxX.rounded(), landscapeWindow.maxX.rounded())
        capture(app, "dark-large-landscape-comment-keyboard")

        try await setOrientation(.portrait, in: app, name: "dark-large-comment-portrait")
        XCTAssertEqual(input.value as? String, "深色大字横屏键盘输入")
        for _ in 0..<4 where !send.isHittable { scroller.swipeUp() }
        XCTAssertTrue(send.isHittable)
        capture(app, "dark-large-portrait-comment-keyboard")

        app.navigationBars.buttons.element(boundBy: 0).tap()
        app.buttons["日记"].firstMatch.tap()
        let entry = app.buttons.matching(NSPredicate(format: "label CONTAINS %@", "今天的小事")).firstMatch
        try require(entry, in: app)
        entry.tap()
        try require(app.staticTexts["今天的小事"], in: app)
        try await setOrientation(.landscapeLeft, in: app, name: "dark-large-diary-landscape")
        XCTAssertTrue(app.staticTexts["今天的小事"].isHittable)
        XCTAssertLessThanOrEqual(app.staticTexts["今天的小事"].frame.width, 760)
        capture(app, "dark-large-landscape-diary")
        try await setOrientation(.portrait, in: app, name: "dark-large-diary-portrait")
        XCTAssertTrue(app.staticTexts["今天的小事"].isHittable)
        capture(app, "dark-large-portrait-diary")

        app.terminate()
        app.launch()
        try openModel("日记模型", in: app)
        try await setOrientation(.landscapeLeft, in: app, name: "dark-large-task-model-landscape")
        let tokens = app.textFields["最大回复长度"]
        let formScroller = app.collectionViews.firstMatch.exists ? app.collectionViews.firstMatch : app.scrollViews.firstMatch
        for _ in 0..<7 where !tokens.isHittable { formScroller.swipeUp() }
        try require(tokens, in: app)
        XCTAssertTrue(tokens.isHittable)
        tokens.tap()
        tokens.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: 12) + "1024")
        XCTAssertEqual(tokens.value as? String, "1024")
        let save = app.buttons["保存"]
        XCTAssertTrue(save.isHittable)
        capture(app, "dark-large-landscape-task-model-keyboard")
        try await setOrientation(.portrait, in: app, name: "dark-large-task-model-portrait")
        XCTAssertTrue(save.isHittable)
    }

    func testReduceMotionFlowAndLongMomentReversibility() async throws {
        struct ReduceMotionEvidence: Codable {
            let reduceMotionEnabled: Bool
            let deviceName: String
        }
        let reduceMotionEnabled = UIAccessibility.isReduceMotionEnabled
        if ProcessInfo.processInfo.environment["BLACKBOX_EXPECT_REDUCE_MOTION"] == "1" {
            XCTAssertTrue(reduceMotionEnabled, "Expected simulator Reduce Motion to be enabled")
        }

        let app = try await launchFixture(darkLarge: false, longMoment: true)
        app.buttons["动态"].firstMatch.tap()
        let expand = app.buttons["展开全文"]
        try require(expand, in: app)
        let content = app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH %@", "长文起点")).firstMatch
        let collapsedHeight = content.frame.height
        expand.tap()
        let collapse = app.buttons["收起全文"]
        try require(collapse, in: app)
        XCTAssertGreaterThan(content.frame.height, collapsedHeight)
        capture(app, "reduce-motion-long-moment-expanded")
        reveal(collapse, in: app)
        collapse.tap()
        try require(expand, in: app)
        XCTAssertEqual(content.frame.height, collapsedHeight, accuracy: 1)

        let comments = app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "评论，当前")).firstMatch
        try require(comments, in: app)
        comments.tap()
        try require(app.textFields["评论内容"], in: app)
        capture(app, "reduce-motion-moment-comments-expanded")
        app.navigationBars.buttons.element(boundBy: 0).tap()

        try openPartner(in: app)
        capture(app, "reduce-motion-partner-detail")
        app.buttons["编辑资料"].tap()
        let automationButton = app.buttons["自动写日记与发动态"]
        reveal(automationButton, in: app)
        try require(automationButton, in: app)
        automationButton.tap()
        try require(app.switches["自动写日记"], in: app)
        capture(app, "reduce-motion-automation")
        app.buttons["取消"].tap()
        app.navigationBars.buttons.element(boundBy: 0).tap()
        let diary = app.buttons.matching(NSPredicate(format: "label CONTAINS %@", "今天的小事")).firstMatch
        reveal(diary, in: app)
        try require(diary, in: app)
        diary.tap()
        try require(app.staticTexts["今天的小事"], in: app)
        capture(app, "reduce-motion-diary-detail")

        let evidence = ReduceMotionEvidence(reduceMotionEnabled: reduceMotionEnabled, deviceName: UIDevice.current.name)
        let attachment = XCTAttachment(data: try JSONEncoder().encode(evidence), uniformTypeIdentifier: "public.json")
        attachment.name = "reduce-motion-evidence"
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    private func setOrientation(_ orientation: UIDeviceOrientation, in app: XCUIApplication, name: String) async throws {
        XCUIDevice.shared.orientation = orientation
        let isLandscape = orientation.isLandscape
        let deadline = ContinuousClock.now.advanced(by: .seconds(10))
        while ContinuousClock.now < deadline {
            let frame = app.windows.firstMatch.frame
            if isLandscape ? frame.width > frame.height : frame.height > frame.width {
                return
            }
            try await Task.sleep(for: .milliseconds(150))
        }
        capture(app, "\(name)-not-settled")
        throw failure("\(name): orientation did not settle")
    }

    func testMainPagesRemainReachableAcrossRotation() async throws {
        let app = try await launchFixture(darkLarge: false, lifecycle: true, seedContent: true)
        try await captureRotation(app, "discover", anchor: app.buttons["动态"].firstMatch)
        app.buttons["日历"].tap()
        try await captureRotation(app, "calendar", anchor: app.buttons["下个月"])
        app.navigationBars.buttons.element(boundBy: 0).tap()

        try selectTab("对话", in: app)
        let account = try XCTUnwrap(fixture)
        let conversation = app.buttons.matching(NSPredicate(format: "label CONTAINS %@", account.characterName)).firstMatch
        try await captureRotation(app, "conversations", anchor: conversation)
        conversation.tap()
        let chatInput = app.textFields["和 TA 说点什么…"]
        try await captureRotation(app, "chat", anchor: chatInput)
        app.navigationBars.buttons.element(boundBy: 0).tap()

        try openPartner(in: app)
        try await captureRotation(app, "partner", anchor: app.buttons["编辑资料"])
        app.buttons["编辑资料"].tap()
        let automationButton = app.buttons["自动写日记与发动态"]
        reveal(automationButton, in: app)
        try require(automationButton, in: app)
        automationButton.tap()
        try await captureRotation(app, "automation", anchor: app.switches["自动写日记"].firstMatch)
        app.buttons["取消"].tap()
        app.navigationBars.buttons.element(boundBy: 0).tap()
        app.navigationBars.buttons.element(boundBy: 0).tap()

        let commentInput = try openCommentDraft(in: app)
        try await captureRotation(app, "moments-comments", anchor: commentInput)
        app.navigationBars.buttons.element(boundBy: 0).tap()
        try selectTab("我的", in: app)
        try await captureRotation(app, "profile", anchor: app.buttons["设置"])
        app.buttons["设置"].tap()
        let diaryModel = app.buttons["日记模型"]
        reveal(diaryModel, in: app)
        try await captureRotation(app, "settings", anchor: diaryModel)
        diaryModel.tap()
        try await captureRotation(app, "task-model", anchor: app.navigationBars["日记模型"])
    }

    private func captureRotation(_ app: XCUIApplication, _ name: String, anchor: XCUIElement) async throws {
        try require(anchor, in: app)
        for orientation in [UIDeviceOrientation.landscapeLeft, .portrait] {
            XCUIDevice.shared.orientation = orientation
            let isLandscape = orientation == .landscapeLeft
            let settled = NSPredicate { _, _ in
                let frame = app.windows.firstMatch.frame
                return isLandscape ? frame.width > frame.height : frame.height > frame.width
            }
            let result = await XCTWaiter.fulfillment(
                of: [XCTNSPredicateExpectation(predicate: settled, object: nil)], timeout: 10)
            XCTAssertEqual(result, .completed, "\(name): orientation did not settle")
            // A concrete scroll container carries the rotated window's coordinate space.
            let scroller = app.collectionViews.firstMatch.exists ? app.collectionViews.firstMatch : app.scrollViews.firstMatch
            for _ in 0..<7 {
                if anchor.isHittable { break }
                if anchor.frame.maxY < app.navigationBars.firstMatch.frame.maxY { scroller.swipeDown() }
                else { scroller.swipeUp() }
            }
            guard anchor.isHittable else {
                capture(app, "rotation-\(name)-unreachable")
                throw failure("\(name): key control is not reachable")
            }
            let window = app.windows.firstMatch.frame
            XCTAssertGreaterThanOrEqual(anchor.frame.minX.rounded(), window.minX.rounded())
            XCTAssertLessThanOrEqual(anchor.frame.maxX.rounded(), window.maxX.rounded())
            capture(app, "rotation-\(name)-\(isLandscape ? "landscape" : "portrait")")
        }
    }

    private func inspect(darkLarge: Bool) async throws {
        let app = try await launchFixture(darkLarge: darkLarge)
        let fixture = try XCTUnwrap(fixture)
        try require(app.buttons["动态"].firstMatch, in: app)
        app.buttons["动态"].firstMatch.tap()
        let comment = app.buttons.matching(NSPredicate(format: "label BEGINSWITH %@", "评论，当前")).firstMatch
        try require(comment, in: app)
        try inspectScreen(app, "moments")
        comment.tap()
        let input = app.textFields["评论内容"]
        try require(input, in: app)
        input.tap()
        input.typeText("重启后仍保留的评论草稿")
        XCTAssertTrue(app.buttons["发送评论"].isHittable)
        XCTAssertGreaterThanOrEqual(app.buttons["发送评论"].frame.width.rounded(), 44)
        XCTAssertGreaterThanOrEqual(app.buttons["发送评论"].frame.height.rounded(), 44)
        capture(app, "comment-keyboard")
        app.terminate()
        app.launch()
        try selectTab("发现", in: app)
        app.buttons["动态"].firstMatch.tap()
        try require(comment, in: app)
        comment.tap()
        XCTAssertEqual(input.value as? String, "重启后仍保留的评论草稿")
        try inspectScreen(app, "comment-restored")
        app.navigationBars.buttons.element(boundBy: 0).tap()
        try selectTab("伙伴", in: app)
        let partner = app.buttons.matching(NSPredicate(format: "label CONTAINS %@", fixture.characterName)).firstMatch
        try require(partner, in: app)
        partner.tap()
        try require(app.buttons["编辑资料"], in: app)
        try inspectScreen(app, "partner")
        app.buttons["编辑资料"].tap()
        let automationButton = app.buttons["自动写日记与发动态"]
        reveal(automationButton, in: app)
        try require(automationButton, in: app)
        automationButton.tap()
        try require(app.switches["自动写日记"], in: app)
        try inspectScreen(app, "automation")
        let logsToggle = app.buttons["运行记录"]
        reveal(logsToggle, in: app)
        try require(logsToggle, in: app)
        logsToggle.tap()
        revealFully(app.staticTexts["暂无运行记录"], in: app)
        try inspectScreen(app, "automation-bottom")
        app.buttons["取消"].tap()
        app.navigationBars.buttons.element(boundBy: 0).tap()
        let diary = app.buttons.matching(NSPredicate(format: "label CONTAINS %@", "今天的小事")).firstMatch
        reveal(diary, in: app)
        guard diary.isHittable else { capture(app, "diary-unavailable"); throw failure("Historical diary is not reachable") }
        diary.tap()
        try require(app.navigationBars["\(fixture.characterName)的日记"], in: app)
        try inspectScreen(app, "diary")
        revealFully(app.staticTexts["记忆已关闭"], in: app)
        try inspectScreen(app, "diary-bottom")
        if UIDevice.current.userInterfaceIdiom == .pad {
            XCUIDevice.shared.orientation = .landscapeLeft
            let landscape = NSPredicate { _, _ in
                app.windows.firstMatch.frame.width > app.windows.firstMatch.frame.height
            }
            guard await XCTWaiter.fulfillment(of: [XCTNSPredicateExpectation(predicate: landscape, object: nil)], timeout: 10) == .completed else {
                capture(app, "landscape-not-settled")
                throw failure("Landscape window did not settle")
            }
            try inspectScreen(app, "diary-landscape")
            XCUIDevice.shared.orientation = .portrait
        }
        app.terminate()
        app.launch()
        try selectTab("我的", in: app)
        app.buttons["设置"].tap()
        let diaryModel = app.buttons["日记模型"]
        reveal(diaryModel, in: app)
        diaryModel.tap()
        try require(app.navigationBars["日记模型"], in: app)
        try inspectScreen(app, "task-model")
        XCTAssertTrue(findings.isEmpty, findings.joined(separator: "\n"))
    }

    private func reveal(_ element: XCUIElement, in app: XCUIApplication) {
        for _ in 0..<7 {
            if element.exists && element.isHittable { return }
            app.swipeUp()
        }
    }

    private func revealFully(_ element: XCUIElement, in app: XCUIApplication) {
        for _ in 0..<7 {
            if element.exists && element.isHittable,
               element.frame.maxY < app.windows.firstMatch.frame.maxY - 44 {
                return
            }
            app.swipeUp()
        }
    }

    private func require(_ element: XCUIElement, in app: XCUIApplication) throws {
        guard element.waitForExistence(timeout: 15) else {
            capture(app, "missing-element")
            throw failure("Required element missing: \(element.description)")
        }
    }

    private func selectTab(_ name: String, in app: XCUIApplication) throws {
        let tab = app.buttons[name].firstMatch
        let hittable = XCTNSPredicateExpectation(predicate: NSPredicate(format: "hittable == true"), object: tab)
        guard XCTWaiter.wait(for: [hittable], timeout: 15) == .completed else {
            capture(app, "tab-unavailable")
            throw failure("Tab is not hittable: \(name)")
        }
        tab.tap()
        let selected = XCTNSPredicateExpectation(predicate: NSPredicate(format: "selected == true"), object: tab)
        guard XCTWaiter.wait(for: [selected], timeout: 10) == .completed else {
            capture(app, "tab-not-selected")
            throw failure("Tab was not selected: \(name)")
        }
    }

    private func failure(_ message: String) -> NSError {
        NSError(domain: "SocialAcceptance", code: 1, userInfo: [NSLocalizedDescriptionKey: message])
    }

    private func inspectScreen(_ app: XCUIApplication, _ name: String) throws {
        capture(app, name)
        try app.performAccessibilityAudit(for: [.contrast, .textClipped, .sufficientElementDescription]) { issue in
            self.findings.append("\(name): \(issue.compactDescription)\n\(issue.detailedDescription)\n\(issue.element?.debugDescription ?? "No element supplied")")
            return true
        }
    }

    private func capture(_ app: XCUIApplication, _ name: String) {
        let screenshot = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        screenshot.name = name
        screenshot.lifetime = .keepAlways
        add(screenshot)
        let tree = XCTAttachment(string: app.debugDescription)
        tree.name = "\(name)-accessibility-tree"
        tree.lifetime = .keepAlways
        add(tree)
    }
}
