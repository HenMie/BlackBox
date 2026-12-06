import XCTest
@testable import BlackBox

/// 启动分流:Prod 缺省地址 / 首次确认 / 保存值非法 / Dev 沿用构建地址。
final class ServerLaunchRouterTests: XCTestCase {
    private let bakedIn = URL(string: "https://api.example.com")!

    private func inputs(
        saved: ServerEndpointStore.SavedEndpoint = .none,
        bakedInURL: URL? = nil,
        issue: AppConfiguration.ConfigurationError? = nil,
        hasCompletedSetup: Bool = false,
        requiresExplicitSetup: Bool
    ) -> ServerLaunchInputs {
        ServerLaunchInputs(
            saved: saved,
            bakedIn: AppConfiguration.DefaultEndpoint(
                url: bakedInURL,
                allowsInsecureLocalAPI: false,
                issue: bakedInURL == nil ? (issue ?? .missingAPIBaseURL) : nil
            ),
            hasCompletedSetup: hasCompletedSetup,
            requiresExplicitSetup: requiresExplicitSetup
        )
    }

    /// 1) Prod 无预设 API_BASE_URL:进入独立设置页,不回退 localhost。
    func testProductionWithoutBakedInURLShowsSetup() {
        let decision = ServerLaunchRouter.decide(inputs(requiresExplicitSetup: true))
        guard case let .showSetup(context) = decision else {
            return XCTFail("应以独立设置页分流,实际:\(decision)")
        }
        XCTAssertNil(context.defaultURL)
        XCTAssertNil(context.invalidSaved)
        XCTAssertEqual(context.defaultIssue, .missingAPIBaseURL)
    }

    /// 4) Prod 有编译时默认地址:首次仍先显示设置页(可修改),确认后沿用该地址。
    func testProductionWithBakedInURLStillConfirmsOnce() {
        let first = ServerLaunchRouter.decide(inputs(
            bakedInURL: bakedIn,
            hasCompletedSetup: false,
            requiresExplicitSetup: true
        ))
        guard case let .showSetup(context) = first else {
            return XCTFail("首次启动应先确认服务器地址,实际:\(first)")
        }
        XCTAssertEqual(context.defaultURL, bakedIn)

        let afterConfirmation = ServerLaunchRouter.decide(inputs(
            bakedInURL: bakedIn,
            hasCompletedSetup: true,
            requiresExplicitSetup: true
        ))
        XCTAssertEqual(afterConfirmation, .useServer(bakedIn))
    }

    /// 3) 保存地址优先,且地址变化即换 AppState(按服务器隔离会话/缓存)。
    func testSavedAddressWinsOverBakedInURL() {
        let saved = URL(string: "https://mine.example.com")!
        let decision = ServerLaunchRouter.decide(inputs(
            saved: .valid(saved),
            bakedInURL: bakedIn,
            hasCompletedSetup: true,
            requiresExplicitSetup: true
        ))
        XCTAssertEqual(decision, .useServer(saved))
    }

    /// 非法保存值:显式错误,不静默回退到默认地址。
    func testInvalidSavedValueIsNeverSilentlyReplaced() {
        let decision = ServerLaunchRouter.decide(inputs(
            saved: .invalid(raw: "http://api.example.com", error: .insecureAPIBaseURLNotAllowed),
            bakedInURL: bakedIn,
            requiresExplicitSetup: true
        ))
        XCTAssertEqual(
            decision,
            .savedEndpointInvalid(raw: "http://api.example.com", error: .insecureAPIBaseURLNotAllowed)
        )
    }

    /// Dev 车道默认不插设置页;Prod 车道默认要求首次显式确认。
    func testDebugLaneUsesBakedInURLEagerly() {
        #if DEBUG
        XCTAssertFalse(ServerLaunchRouter.requiresExplicitSetup)
        #else
        XCTAssertTrue(ServerLaunchRouter.requiresExplicitSetup)
        #endif
        XCTAssertEqual(
            ServerLaunchRouter.decide(inputs(bakedInURL: bakedIn, requiresExplicitSetup: false)),
            .useServer(bakedIn)
        )
    }

    /// 未展开的构建变量同样转设置页(不能把 "$(API_BASE_URL)" 当作地址)。
    func testUnresolvedBuildSettingFallsBackToSetup() {
        let decision = ServerLaunchRouter.decide(inputs(
            issue: .unresolvedAPIBaseURL("$(API_BASE_URL)"),
            requiresExplicitSetup: true
        ))
        guard case let .showSetup(context) = decision else {
            return XCTFail("应以独立设置页分流,实际:\(decision)")
        }
        XCTAssertEqual(context.defaultIssue, .unresolvedAPIBaseURL("$(API_BASE_URL)"))
    }
}

/// 地址编辑逻辑:保存 / 读取 / 恢复默认 / 非法输入 / 首次设置必须显式给出地址。
@MainActor
final class ServerAddressDraftTests: XCTestCase {
    private var defaults: UserDefaults!
    private var suiteName: String!
    private let defaultsURL = URL(string: "https://api.example.com")!

    override func setUp() async throws {
        try await super.setUp()
        suiteName = "ServerAddressDraftTests.\(UUID().uuidString)"
        defaults = UserDefaults(suiteName: suiteName)!
    }

    override func tearDown() async throws {
        defaults.removePersistentDomain(forName: suiteName)
        defaults = nil
        try await super.tearDown()
    }

    private func makeDraft(
        defaultURL: URL?,
        savedRaw: String? = nil,
        lane: ServerEndpointStore.Lane = .production
    ) -> ServerAddressDraft {
        ServerAddressDraft(
            defaultURL: defaultURL,
            savedRaw: savedRaw,
            policy: ServerAddressPolicy(lane: lane, plistAllowsInsecureLocalAPI: false),
            lane: lane,
            defaults: defaults
        )
    }

    func testSaveValidAddressPersistsAndResolves() throws {
        let draft = makeDraft(defaultURL: nil)
        draft.input = "https://mine.example.com"

        XCTAssertTrue(draft.save())
        XCTAssertEqual(draft.resolvedURL, try XCTUnwrap(URL(string: "https://mine.example.com")))
        XCTAssertNil(draft.errorMessage)
        XCTAssertEqual(
            defaults.string(forKey: ServerEndpointStore.Lane.production.savedURLKey),
            "https://mine.example.com"
        )
    }

    func testSaveRejectsInvalidAddressAndKeepsPreviousValue() throws {
        let draft = makeDraft(defaultURL: nil)
        draft.input = "https://mine.example.com"
        XCTAssertTrue(draft.save())

        draft.input = "not-a-url"
        XCTAssertFalse(draft.save())
        XCTAssertNotNil(draft.errorMessage)
        XCTAssertEqual(
            ServerEndpointStore.savedEndpoint(policy: draft.policy, lane: .production, defaults: defaults),
            .valid(try XCTUnwrap(URL(string: "https://mine.example.com")))
        )
    }

    func testInitialInputPrefillsValidSavedValueOrStaysEmpty() {
        XCTAssertEqual(makeDraft(defaultURL: nil, savedRaw: "https://mine.example.com").input, "https://mine.example.com")
        XCTAssertEqual(makeDraft(defaultURL: defaultsURL, savedRaw: nil).input, "")
        XCTAssertEqual(makeDraft(defaultURL: defaultsURL, savedRaw: "http://api.example.com").input, "")
    }

    /// 「恢复默认」只改表单:未点保存前不得改动已保存地址,取消必须能撤销。
    func testRestoreDefaultStagesWithoutPersisting() {
        let saved = URL(string: "https://mine.example.com")!
        let draft = makeDraft(defaultURL: defaultsURL)
        draft.input = saved.absoluteString
        XCTAssertTrue(draft.save())

        draft.restoreDefault()

        XCTAssertEqual(draft.input, defaultsURL.absoluteString)
        XCTAssertTrue(draft.hasPendingRestoreDefault)
        XCTAssertTrue(draft.hasSavedOverride)
        XCTAssertEqual(
            defaults.string(forKey: ServerEndpointStore.Lane.production.savedURLKey),
            saved.absoluteString
        )
    }

    /// 点保存才真正清掉显式地址,回到构建配置默认地址。
    func testSaveAfterRestoreDefaultClearsSavedOverride() throws {
        let draft = makeDraft(defaultURL: defaultsURL, savedRaw: "https://mine.example.com")
        draft.restoreDefault()

        XCTAssertTrue(draft.save())

        XCTAssertEqual(draft.resolvedURL, defaultsURL)
        XCTAssertFalse(draft.hasSavedOverride)
        XCTAssertFalse(draft.hasPendingRestoreDefault)
        XCTAssertNil(defaults.string(forKey: ServerEndpointStore.Lane.production.savedURLKey))
    }

    /// 暂存恢复默认后改用其他地址保存:写入的是新地址,不误清存储。
    func testSaveAfterRestoreDefaultUsesEditedAddress() throws {
        let draft = makeDraft(defaultURL: defaultsURL, savedRaw: "https://mine.example.com")
        draft.restoreDefault()
        draft.input = "https://other.example.com"

        XCTAssertTrue(draft.save())

        XCTAssertEqual(draft.resolvedURL, try XCTUnwrap(URL(string: "https://other.example.com")))
        XCTAssertFalse(draft.hasPendingRestoreDefault)
        XCTAssertEqual(
            defaults.string(forKey: ServerEndpointStore.Lane.production.savedURLKey),
            "https://other.example.com"
        )
    }

    /// Prod 首次设置必须给出地址:空输入不算选择了默认之外的任何地址。
    func testFirstSetupRequiresExplicitAddress() {
        let draft = makeDraft(defaultURL: nil)
        draft.input = "   "

        XCTAssertFalse(draft.save(requireExplicitInput: true))
        XCTAssertNotNil(draft.errorMessage)
        XCTAssertNil(draft.resolvedURL)
    }

    /// 恢复默认后 Prod 首次设置仍要求出现一次显式地址(默认地址被预填,可再次确认)。
    func testSaveWithoutExplicitInputFallsBackToDefaultURL() throws {
        let draft = makeDraft(defaultURL: defaultsURL)
        XCTAssertTrue(draft.save())
        XCTAssertEqual(draft.resolvedURL, defaultsURL)
        XCTAssertEqual(draft.input, defaultsURL.absoluteString)
    }

    func testDiscardInvalidSavedValueKeepsDefaultAddress() {
        let draft = makeDraft(defaultURL: defaultsURL, savedRaw: "http://api.example.com")
        draft.discardInvalidSavedValue()

        XCTAssertEqual(draft.resolvedURL, defaultsURL)
        XCTAssertNil(draft.errorMessage)
        XCTAssertNil(defaults.string(forKey: ServerEndpointStore.Lane.production.savedURLKey))
    }

    /// Dev 与 Prod 使用不同存储键:Dev 保存的地址不会成为 Prod 的服务器。
    func testLanesDoNotShareSavedAddress() {
        let debugDraft = makeDraft(defaultURL: nil, lane: .debug)
        debugDraft.input = "http://192.168.1.5:8080"
        XCTAssertTrue(debugDraft.save())

        let prodDraft = makeDraft(defaultURL: nil, lane: .production)
        XCTAssertNil(prodDraft.resolvedURL)
        XCTAssertEqual(
            defaults.string(forKey: ServerEndpointStore.Lane.debug.savedURLKey),
            "http://192.168.1.5:8080"
        )
    }

    func testSaveNormalizesBareDomainToHTTPS() throws {
        let draft = makeDraft(defaultURL: nil)
        draft.input = "mine.example.com"

        XCTAssertTrue(draft.save())
        XCTAssertEqual(draft.resolvedURL, try XCTUnwrap(URL(string: "https://mine.example.com")))
        XCTAssertEqual(draft.input, "https://mine.example.com")
        XCTAssertEqual(
            defaults.string(forKey: ServerEndpointStore.Lane.production.savedURLKey),
            "https://mine.example.com"
        )
    }
}
