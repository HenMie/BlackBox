import XCTest
import Networking
@testable import BlackBox

/// 服务器地址存储与校验(ServerEndpointStore / ServerAddressPolicy):
/// 车道分键、Dev/Prod 放行范围差异、保存/读取/清除、非法值显式暴露。
final class ServerEndpointStoreTests: XCTestCase {
    private var defaults: UserDefaults!
    private var suiteName: String!

    override func setUp() {
        super.setUp()
        suiteName = "ServerEndpointStoreTests.\(UUID().uuidString)"
        defaults = UserDefaults(suiteName: suiteName)!
    }

    override func tearDown() {
        defaults.removePersistentDomain(forName: suiteName)
        defaults = nil
        super.tearDown()
    }

    private var devPolicy: ServerAddressPolicy {
        ServerAddressPolicy(lane: .debug, plistAllowsInsecureLocalAPI: true)
    }

    private var prodPolicy: ServerAddressPolicy {
        ServerAddressPolicy(lane: .production, plistAllowsInsecureLocalAPI: false)
    }

    func testValidateAcceptsHTTPSAnyHostOnBothLanes() throws {
        for policy in [devPolicy, prodPolicy] {
            let url = try ServerEndpointStore.validate("https://mac.tail28ec45.ts.net", policy: policy)
            XCTAssertEqual(url.absoluteString, "https://mac.tail28ec45.ts.net")
        }
    }

    func testDevAcceptsLocalAndPrivateNetworkHTTP() throws {
        for raw in [
            "http://127.0.0.1:8080",
            "http://192.168.6.205:8080",
            "http://10.0.0.8:8080",
            "http://172.16.1.2:8080",
            "http://100.75.230.27:8080", // Tailscale CGNAT
            "http://mac-mini.local:8080",
        ] {
            XCTAssertNoThrow(try ServerEndpointStore.validate(raw, policy: devPolicy), raw)
        }
    }

    /// Prod 用户输入不继承 Dev 的私网放行:凭据不能发到明文内网地址。
    func testProdRejectsLocalAndPrivateNetworkHTTP() {
        for raw in [
            "http://127.0.0.1:8080",
            "http://192.168.6.205:8080",
            "http://100.75.230.27:8080",
            "http://mac-mini.local:8080",
            "http://api.example.com",
        ] {
            XCTAssertThrowsError(try ServerEndpointStore.validate(raw, policy: prodPolicy), raw) { error in
                XCTAssertEqual(
                    error as? AppConfiguration.ConfigurationError,
                    .insecureAPIBaseURLNotAllowed
                )
            }
        }
    }

    /// 构建显式打开本地 HTTP 时(如自建内网 Prod 构建),Prod 也接受回环地址。
    func testProdAcceptsLoopbackHTTPWhenBuildExplicitlyAllowsIt() throws {
        let policy = ServerAddressPolicy(lane: .production, plistAllowsInsecureLocalAPI: true)
        XCTAssertNoThrow(try ServerEndpointStore.validate("http://127.0.0.1:8080", policy: policy))
        XCTAssertThrowsError(try ServerEndpointStore.validate("http://192.168.6.205:8080", policy: policy))
    }

    func testValidateRejectsGarbageCredentialsAndEmptyInput() {
        for raw in ["not-a-url", "https://user:pw@example.com", "", "   ", "ftp://example.com"] {
            XCTAssertThrowsError(try ServerEndpointStore.validate(raw, policy: devPolicy), raw)
        }
    }

    func testSaveReadAndClearPerLane() throws {
        let url = try XCTUnwrap(URL(string: "https://mac.tail28ec45.ts.net"))

        ServerEndpointStore.save(url, lane: .debug, defaults: defaults)

        XCTAssertEqual(
            ServerEndpointStore.savedEndpoint(policy: devPolicy, lane: .debug, defaults: defaults),
            .valid(url)
        )
        // Prod 用独立键:Dev 联调地址不会成为 Prod 的服务器。
        XCTAssertEqual(
            ServerEndpointStore.savedEndpoint(policy: prodPolicy, lane: .production, defaults: defaults),
            .none
        )
        XCTAssertNil(defaults.string(forKey: ServerEndpointStore.Lane.production.savedURLKey))

        ServerEndpointStore.clearSavedURL(lane: .debug, defaults: defaults)
        XCTAssertEqual(
            ServerEndpointStore.savedEndpoint(policy: devPolicy, lane: .debug, defaults: defaults),
            .none
        )
    }

    func testInvalidSavedValueIsSurfacedNotIgnored() {
        defaults.set("http://api.example.com", forKey: ServerEndpointStore.Lane.production.savedURLKey)

        guard case let .invalid(raw, error) = ServerEndpointStore.savedEndpoint(
            policy: prodPolicy,
            lane: .production,
            defaults: defaults
        ) else {
            return XCTFail("非法保存值必须显式暴露")
        }
        XCTAssertEqual(raw, "http://api.example.com")
        XCTAssertEqual(error, .insecureAPIBaseURLNotAllowed)
    }

    func testEmptySavedValueMeansNoExplicitOverride() {
        defaults.set("   ", forKey: ServerEndpointStore.Lane.debug.savedURLKey)
        XCTAssertEqual(
            ServerEndpointStore.classify(rawValue: defaults.string(forKey: ServerEndpointStore.Lane.debug.savedURLKey), policy: devPolicy),
            .none
        )
    }

    func testSetupCompletionIsTrackedPerLane() {
        XCTAssertFalse(ServerEndpointStore.hasCompletedSetup(lane: .production, defaults: defaults))

        ServerEndpointStore.markSetupCompleted(lane: .production, defaults: defaults)

        XCTAssertTrue(ServerEndpointStore.hasCompletedSetup(lane: .production, defaults: defaults))
        XCTAssertFalse(ServerEndpointStore.hasCompletedSetup(lane: .debug, defaults: defaults))
    }

    /// 「重新设置服务器」= 清掉显式地址与确认标记;恢复默认只清地址、保留确认。
    func testResetSetupClearsAddressAndConfirmation() throws {
        let url = try XCTUnwrap(URL(string: "https://mac.tail28ec45.ts.net"))
        ServerEndpointStore.save(url, lane: .production, defaults: defaults)
        ServerEndpointStore.markSetupCompleted(lane: .production, defaults: defaults)

        ServerEndpointStore.clearSavedURL(lane: .production, defaults: defaults)
        XCTAssertTrue(ServerEndpointStore.hasCompletedSetup(lane: .production, defaults: defaults))

        ServerEndpointStore.resetSetup(lane: .production, defaults: defaults)
        XCTAssertFalse(ServerEndpointStore.hasCompletedSetup(lane: .production, defaults: defaults))
        XCTAssertNil(defaults.string(forKey: ServerEndpointStore.Lane.production.savedURLKey))
    }

    func testMalformedPrivateLookingHostIsRejected() {
        for raw in ["http://10.words.0.0.8", "http://10.999.0.1", "http://192.168.-1.2"] {
            XCTAssertThrowsError(try ServerEndpointStore.validate(raw, policy: devPolicy), raw)
        }
    }

    func testLaneKeysAreDistinctAndLaneFollowsBuildConfiguration() {
        XCTAssertNotEqual(
            ServerEndpointStore.Lane.debug.savedURLKey,
            ServerEndpointStore.Lane.production.savedURLKey
        )
        XCTAssertNotEqual(
            ServerEndpointStore.Lane.debug.setupCompletionKey,
            ServerEndpointStore.Lane.production.setupCompletionKey
        )
        #if DEBUG
        XCTAssertEqual(ServerEndpointStore.lane, .debug)
        #else
        XCTAssertEqual(ServerEndpointStore.lane, .production)
        #endif
    }

    func testNormalizeUserInputAddsHTTPSOnlyForBareDomains() {
        XCTAssertEqual(ServerEndpointStore.normalizeUserInput("api.example.com"), "https://api.example.com")
        XCTAssertEqual(ServerEndpointStore.normalizeUserInput("  mac.tail28ec45.ts.net:8443  "), "https://mac.tail28ec45.ts.net:8443")
        XCTAssertEqual(ServerEndpointStore.normalizeUserInput("http://127.0.0.1:8080"), "http://127.0.0.1:8080")
        XCTAssertEqual(ServerEndpointStore.normalizeUserInput("https://example.com"), "https://example.com")
        XCTAssertEqual(ServerEndpointStore.normalizeUserInput("not-a-url"), "not-a-url")
        XCTAssertEqual(ServerEndpointStore.normalizeUserInput("user:pw@example.com"), "user:pw@example.com")
        XCTAssertEqual(ServerEndpointStore.normalizeUserInput("   "), "")
    }

    func testAPIErrorUserFacingMessageHidesTechnicalJargon() {
        let samples: [APIError] = [
            .unauthenticated,
            .http(statusCode: 502, code: "bad_gateway", message: "HTTP 502 upstream timeout", retryable: true),
            .http(statusCode: 429, code: "rate_limited", message: "Too Many Requests", retryable: true),
            .http(statusCode: 400, code: "bad_request", message: "provider request failed", retryable: false),
            .http(statusCode: 403, code: "forbidden", message: "账号已被禁用", retryable: false),
            .transport("NSURLErrorDomain -1009"),
            .decoding("typeMismatch"),
        ]
        for error in samples {
            let message = error.userFacingMessage
            XCTAssertFalse(message.isEmpty)
            XCTAssertFalse(message.localizedCaseInsensitiveContains("HTTP"))
            XCTAssertFalse(message.localizedCaseInsensitiveContains("SSE"))
            XCTAssertFalse(message.localizedCaseInsensitiveContains("token"))
            XCTAssertFalse(message.contains("解码"))
            XCTAssertEqual(error.errorDescription, message)
        }
    }
}
