import Foundation
import Networking
import SwiftUI
import UIKit
import XCTest
@testable import BlackBox

@MainActor
final class ProfileStoreTests: XCTestCase {
    private func makeClient() -> BlackBoxClient {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [ProfileAndUsageURLProtocol.self]
        return BlackBoxClient(
            baseURL: URL(string: "https://profile-test.example.invalid")!,
            refreshTokenStorage: InMemoryRefreshTokenStorage(),
            urlSession: URLSession(configuration: configuration)
        )
    }

    private func makeDefaults() -> UserDefaults {
        let name = "ProfileStoreTests.\(UUID().uuidString)"
        let defaults = UserDefaults(suiteName: name)!
        defaults.removePersistentDomain(forName: name)
        return defaults
    }

    // MARK: - ProfileEditSaveCoordinator: Default vs Secondary Identity Guard

    func testEditingDefaultIdentityUpdatesBothUserProfileAndAuthMe() async throws {
        let scenario = ProfileAndUsageScenario()
        ProfileAndUsageURLProtocol.scenario = scenario
        let client = makeClient()
        let defaults = makeDefaults()

        let profileStore = ProfileStore(client: client, onSessionExpired: {})
        let identityStore = IdentityStore(client: client, defaults: defaults)
        await profileStore.load()
        await identityStore.load()

        let defaultIdentity = try XCTUnwrap(identityStore.identities.first(where: \.isDefault))
        identityStore.switchTo(defaultIdentity)
        XCTAssertEqual(profileStore.username, "根账号名")

        let changes = ProfileEditSaveCoordinator.Changes(
            trimmedName: "新的默认名",
            trimmedPersona: "更新后的自我介绍",
            trimmedSignature: "新签名",
            formattedBirthday: "1999-05-20",
            nameChanged: true,
            personaChanged: true,
            signatureChanged: true,
            birthdayChanged: true,
            uploadedAvatarUrl: nil,
            shouldClearAvatar: false
        )
        let outcome = try await ProfileEditSaveCoordinator.save(
            targetIdentity: identityStore.current,
            changes: changes,
            store: profileStore,
            identityStore: identityStore
        )

        XCTAssertEqual(outcome, .saved)
        XCTAssertEqual(scenario.patchOrder, ["profile", "me"], "user_profile must be validated and updated before auth/me")
        XCTAssertEqual(scenario.patchMeCalls.count, 1)
        XCTAssertEqual(scenario.patchMeCalls.first?["username"] as? String, "新的默认名")
        XCTAssertEqual(scenario.patchProfileCalls.count, 1)
        XCTAssertEqual(scenario.patchProfileCalls.first?.id, defaultIdentity.id)
        XCTAssertEqual(scenario.patchProfileCalls.first?.body["username"] as? String, "新的默认名")
        XCTAssertEqual(profileStore.username, "新的默认名")
        XCTAssertEqual(identityStore.current?.username, "新的默认名")
    }

    func testProfileUpdateFailureDoesNotMutateAuthMeUsername() async throws {
        let scenario = ProfileAndUsageScenario()
        scenario.failProfilePatchWith422 = true
        ProfileAndUsageURLProtocol.scenario = scenario
        let client = makeClient()
        let defaults = makeDefaults()

        let profileStore = ProfileStore(client: client, onSessionExpired: {})
        let identityStore = IdentityStore(client: client, defaults: defaults)
        await profileStore.load()
        await identityStore.load()

        let defaultIdentity = try XCTUnwrap(identityStore.identities.first(where: \.isDefault))
        identityStore.switchTo(defaultIdentity)
        XCTAssertEqual(profileStore.username, "根账号名")

        let changes = ProfileEditSaveCoordinator.Changes(
            trimmedName: "不应落盘的新名",
            trimmedPersona: "过长的自我介绍",
            trimmedSignature: "非法签名",
            formattedBirthday: nil,
            nameChanged: true,
            personaChanged: true,
            signatureChanged: true,
            birthdayChanged: false,
            uploadedAvatarUrl: nil,
            shouldClearAvatar: false
        )

        do {
            _ = try await ProfileEditSaveCoordinator.save(
                targetIdentity: identityStore.current,
                changes: changes,
                store: profileStore,
                identityStore: identityStore
            )
            XCTFail("Expected 422 validation error from updateIdentity")
        } catch let error as APIError {
            if case let .http(statusCode, _, _, _) = error {
                XCTAssertEqual(statusCode, 422)
            } else {
                XCTFail("Expected HTTP 422 APIError, got \(error)")
            }
        }

        XCTAssertEqual(scenario.patchProfileCalls.count, 1)
        XCTAssertTrue(scenario.patchMeCalls.isEmpty, "updateAccountUsername must not be called when updateIdentity fails")
        XCTAssertEqual(profileStore.username, "根账号名")
    }

    func testEditingSecondaryIdentityUpdatesOnlyUserProfileAndNeverCallsUpdateMe() async throws {
        let scenario = ProfileAndUsageScenario()
        ProfileAndUsageURLProtocol.scenario = scenario
        let client = makeClient()
        let defaults = makeDefaults()

        let profileStore = ProfileStore(client: client, onSessionExpired: {})
        let identityStore = IdentityStore(client: client, defaults: defaults)
        await profileStore.load()
        await identityStore.load()

        let secondaryIdentity = try XCTUnwrap(identityStore.identities.first(where: { !$0.isDefault }))
        identityStore.switchTo(secondaryIdentity)
        XCTAssertEqual(profileStore.username, "根账号名")

        let changes = ProfileEditSaveCoordinator.Changes(
            trimmedName: "次级角色新名字",
            trimmedPersona: "次级角色设定",
            trimmedSignature: "",
            formattedBirthday: nil,
            nameChanged: true,
            personaChanged: true,
            signatureChanged: false,
            birthdayChanged: false,
            uploadedAvatarUrl: nil,
            shouldClearAvatar: false
        )
        let outcome = try await ProfileEditSaveCoordinator.save(
            targetIdentity: identityStore.current,
            changes: changes,
            store: profileStore,
            identityStore: identityStore
        )

        XCTAssertEqual(outcome, .saved)
        XCTAssertTrue(scenario.patchMeCalls.isEmpty, "Editing a secondary identity must never PATCH /api/v1/auth/me")
        XCTAssertEqual(scenario.patchProfileCalls.count, 1)
        XCTAssertEqual(scenario.patchProfileCalls.first?.id, secondaryIdentity.id)
        XCTAssertEqual(scenario.patchProfileCalls.first?.body["username"] as? String, "次级角色新名字")
        XCTAssertEqual(profileStore.username, "根账号名", "Root account username in ProfileStore must remain untouched")
        XCTAssertEqual(identityStore.current?.username, "次级角色新名字")
    }

    func testEditingDefaultIdentityWithoutNameChangeDoesNotCallUpdateMe() async throws {
        let scenario = ProfileAndUsageScenario()
        ProfileAndUsageURLProtocol.scenario = scenario
        let client = makeClient()
        let defaults = makeDefaults()

        let profileStore = ProfileStore(client: client, onSessionExpired: {})
        let identityStore = IdentityStore(client: client, defaults: defaults)
        await profileStore.load()
        await identityStore.load()

        let defaultIdentity = try XCTUnwrap(identityStore.identities.first(where: \.isDefault))
        identityStore.switchTo(defaultIdentity)

        let changes = ProfileEditSaveCoordinator.Changes(
            trimmedName: defaultIdentity.username,
            trimmedPersona: "只改自我介绍",
            trimmedSignature: "",
            formattedBirthday: nil,
            nameChanged: false,
            personaChanged: true,
            signatureChanged: false,
            birthdayChanged: false,
            uploadedAvatarUrl: nil,
            shouldClearAvatar: false
        )
        let outcome = try await ProfileEditSaveCoordinator.save(
            targetIdentity: identityStore.current,
            changes: changes,
            store: profileStore,
            identityStore: identityStore
        )

        XCTAssertEqual(outcome, .saved)
        XCTAssertTrue(scenario.patchMeCalls.isEmpty)
        XCTAssertEqual(scenario.patchProfileCalls.count, 1)
        XCTAssertEqual(scenario.patchProfileCalls.first?.body["persona"] as? String, "只改自我介绍")
    }

    // MARK: - UsageView @State Retention & UsageStore Load

    func testUsageViewStoresUsageStoreInSwiftUIStateAndRetainsAcrossParentRerenders() async throws {
        let scenario = ProfileAndUsageScenario()
        ProfileAndUsageURLProtocol.scenario = scenario
        let client = makeClient()

        let probeStore = UsageStore(client: client, onSessionExpired: {})
        let probeView = UsageView(store: probeStore)
        let hasStateStorage = Mirror(reflecting: probeView).children.contains { child in
            child.label == "_store" && child.value is State<UsageStore>
        }
        XCTAssertTrue(hasStateStorage, "UsageView must retain UsageStore via @State so parent re-renders never reset it to .loading")

        let counter = UsageParentRerenderCounter()
        var createdStores: [UsageStore] = []
        let host = UIHostingController(rootView: UsageParentHost(counter: counter) {
            let store = UsageStore(client: client, onSessionExpired: {})
            createdStores.append(store)
            return store
        })

        let windowScene = try XCTUnwrap(
            UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first
        )
        let window = UIWindow(windowScene: windowScene)
        window.frame = CGRect(x: 0, y: 0, width: 390, height: 844)
        window.rootViewController = host
        window.makeKeyAndVisible()
        defer {
            window.isHidden = true
            window.rootViewController = nil
        }

        host.view.layoutIfNeeded()
        await waitUntil {
            createdStores.first?.phase == .loaded
        }
        XCTAssertEqual(createdStores.count, 1)
        XCTAssertEqual(createdStores[0].monthTokens, 1_500)
        XCTAssertEqual(scenario.usageSummaryCalls, 1)

        // Trigger a parent body re-evaluation that passes a fresh UsageStore (mirroring ProfileHomeView).
        counter.tick += 1
        host.view.setNeedsLayout()
        host.view.layoutIfNeeded()
        try await Task.sleep(for: .milliseconds(80))

        XCTAssertGreaterThanOrEqual(createdStores.count, 2, "Parent body should have re-evaluated and constructed a fresh UsageStore argument")
        XCTAssertEqual(createdStores[0].phase, .loaded)
        XCTAssertEqual(createdStores[1].phase, .loading, "SwiftUI @State must ignore the newly allocated UsageStore on parent re-render")
        XCTAssertEqual(scenario.usageSummaryCalls, 1, "Retained @State UsageStore must not re-trigger initial load skeleton")
    }

    func testUsageStoreLoadsSummaryHistoryAndTransitionsToFailedOnError() async {
        let scenario = ProfileAndUsageScenario()
        ProfileAndUsageURLProtocol.scenario = scenario
        let client = makeClient()

        let store = UsageStore(client: client, onSessionExpired: {})
        XCTAssertEqual(store.phase, .loading)

        await store.load()
        XCTAssertEqual(store.phase, .loaded)
        XCTAssertEqual(store.monthTokens, 1_500)
        XCTAssertEqual(store.monthPromptTokens, 1_100)
        XCTAssertEqual(store.monthCompletionTokens, 400)
        XCTAssertEqual(store.taskBreakdown.count, 1)
        XCTAssertEqual(store.taskBreakdown.first?.taskType, "main_chat")
        XCTAssertEqual(store.history.count, 1)
        XCTAssertTrue(store.historyExhausted)

        scenario.failUsage = true
        await store.load()
        XCTAssertEqual(store.phase, .failed)
    }

    func testUsageStoreStalePaginationDoesNotClearNewerPaginationIsLoadingMore() async {
        let scenario = ProfileAndUsageScenario()
        scenario.usageHistoryPageSize = 20
        scenario.holdHistoryPagination = true
        ProfileAndUsageURLProtocol.scenario = scenario
        let client = makeClient()

        let store = UsageStore(client: client, onSessionExpired: {})
        await store.load()
        XCTAssertEqual(store.phase, .loaded)
        XCTAssertFalse(store.historyExhausted)
        XCTAssertEqual(store.history.count, 20)

        let stalePaging = Task { await store.loadMoreHistory() }
        await waitUntil { scenario.pendingHistoryPaginationCount == 1 }
        XCTAssertTrue(store.isLoadingMore)

        // Switching months triggers a full load(), advancing loadGeneration and resetting isLoadingMore.
        await store.selectPreviousMonth()
        XCTAssertEqual(store.phase, .loaded)
        XCTAssertFalse(store.isLoadingMore)
        XCTAssertFalse(store.historyExhausted)

        let freshPaging = Task { await store.loadMoreHistory() }
        await waitUntil { scenario.pendingHistoryPaginationCount == 2 }
        XCTAssertTrue(store.isLoadingMore)

        // Release the stale generation-1 pagination request first; it must NOT clear generation-2's isLoadingMore.
        scenario.releaseOldestHeldHistoryPagination()
        await stalePaging.value
        XCTAssertTrue(store.isLoadingMore, "Stale UsageStore pagination must not clobber newer generation isLoadingMore")
        XCTAssertEqual(store.history.count, 20)

        // Release generation-2 pagination; isLoadingMore clears cleanly and items append.
        scenario.releaseOldestHeldHistoryPagination()
        await freshPaging.value
        XCTAssertFalse(store.isLoadingMore)
        XCTAssertEqual(store.history.count, 40)
    }

    func testProfileIdentityDisplayDoesNotFallbackToDefaultProfileWhenSecondaryIdentityFieldsAreNil() {
        let secondary = IdentityStore.Identity(
            id: "profile-secondary",
            username: "夜行访客",
            avatarUrl: nil,
            persona: nil,
            signature: nil,
            isDefault: false
        )

        let resolvedSecondary = ProfileIdentityDisplay.resolve(
            current: secondary,
            fallbackUsername: "默认账号",
            fallbackAvatarUrl: "/api/v1/media/default-avatar",
            fallbackSignature: "默认签名",
            fallbackPersona: "默认介绍"
        )
        XCTAssertEqual(resolvedSecondary.name, "夜行访客")
        XCTAssertNil(resolvedSecondary.avatarUrl)
        XCTAssertNil(resolvedSecondary.signature)
        XCTAssertNil(resolvedSecondary.persona)
        XCTAssertNil(resolvedSecondary.subtitle)

        let resolvedFallback = ProfileIdentityDisplay.resolve(
            current: nil,
            fallbackUsername: "默认账号",
            fallbackAvatarUrl: "/api/v1/media/default-avatar",
            fallbackSignature: "默认签名",
            fallbackPersona: "默认介绍"
        )
        XCTAssertEqual(resolvedFallback.name, "默认账号")
        XCTAssertEqual(resolvedFallback.avatarUrl, "/api/v1/media/default-avatar")
        XCTAssertEqual(resolvedFallback.subtitle, "默认签名")
    }

    private func waitUntil(
        _ condition: @escaping @MainActor () -> Bool,
        file: StaticString = #filePath,
        line: UInt = #line
    ) async {
        for _ in 0 ..< 100 {
            if condition() { return }
            try? await Task.sleep(for: .milliseconds(15))
        }
        XCTFail("condition was not met", file: file, line: line)
    }
}

@Observable
@MainActor
private final class UsageParentRerenderCounter {
    var tick = 0
}

private struct UsageParentHost: View {
    let counter: UsageParentRerenderCounter
    let makeStore: () -> UsageStore

    var body: some View {
        let _ = counter.tick
        NavigationStack {
            UsageView(store: makeStore())
        }
    }
}

nonisolated private final class ProfileAndUsageScenario: @unchecked Sendable {
    struct ProfilePatchCall {
        let id: String
        let body: [String: Any]
    }

    private let lock = NSLock()
    private var accountUsername = "根账号名"
    private var defaultProfileName = "根账号名"
    private var defaultPersona: String? = "默认介绍"
    private var secondaryProfileName = "次级身份"
    private var secondaryPersona: String? = "次级介绍"
    private var recordedPatchMe: [[String: Any]] = []
    private var recordedPatchProfiles: [ProfilePatchCall] = []
    private var recordedPatchOrder: [String] = []
    private var summaryCallCount = 0
    private var shouldFailUsage = false
    private var shouldFailProfilePatchWith422 = false
    private var historyPageCount = 1
    private var shouldHoldHistoryPagination = false
    private var heldHistoryCompletions: [() -> Void] = []

    var patchMeCalls: [[String: Any]] { lock.withLock { recordedPatchMe } }
    var patchProfileCalls: [ProfilePatchCall] { lock.withLock { recordedPatchProfiles } }
    var patchOrder: [String] { lock.withLock { recordedPatchOrder } }
    var usageSummaryCalls: Int { lock.withLock { summaryCallCount } }
    var failUsage: Bool {
        get { lock.withLock { shouldFailUsage } }
        set { lock.withLock { shouldFailUsage = newValue } }
    }
    var failProfilePatchWith422: Bool {
        get { lock.withLock { shouldFailProfilePatchWith422 } }
        set { lock.withLock { shouldFailProfilePatchWith422 = newValue } }
    }
    var usageHistoryPageSize: Int {
        get { lock.withLock { historyPageCount } }
        set { lock.withLock { historyPageCount = newValue } }
    }
    var holdHistoryPagination: Bool {
        get { lock.withLock { shouldHoldHistoryPagination } }
        set { lock.withLock { shouldHoldHistoryPagination = newValue } }
    }
    var pendingHistoryPaginationCount: Int {
        lock.withLock { heldHistoryCompletions.count }
    }

    func shouldDelayRequest(_ request: URLRequest) -> Bool {
        guard lock.withLock({ shouldHoldHistoryPagination }) else { return false }
        guard let url = request.url, url.path == "/api/v1/usage/tokens/history",
              let components = URLComponents(url: url, resolvingAgainstBaseURL: false),
              let offsetRaw = components.queryItems?.first(where: { $0.name == "offset" })?.value,
              let offset = Int(offsetRaw), offset > 0 else {
            return false
        }
        return true
    }

    func enqueueHeldHistoryPagination(_ completion: @escaping @Sendable () -> Void) {
        lock.withLock { heldHistoryCompletions.append(completion) }
    }

    func releaseOldestHeldHistoryPagination() {
        let completion: (() -> Void)? = lock.withLock {
            guard !heldHistoryCompletions.isEmpty else { return nil }
            return heldHistoryCompletions.removeFirst()
        }
        completion?()
    }

    func response(_ request: URLRequest, bodyData: Data?) -> (Int, Data) {
        lock.withLock {
            let method = request.httpMethod ?? "GET"
            let path = request.url?.path ?? ""
            let bodyJSON = bodyData.flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] } ?? [:]

            if path == "/api/v1/auth/me" && method == "GET" {
                return (200, makeUserJSON())
            }
            if path == "/api/v1/auth/me" && method == "PATCH" {
                recordedPatchOrder.append("me")
                recordedPatchMe.append(bodyJSON)
                if let newName = bodyJSON["username"] as? String {
                    accountUsername = newName
                }
                return (200, makeUserJSON())
            }
            if path == "/api/v1/user-profiles" && method == "GET" {
                return (200, makeProfilesJSON())
            }
            if path.hasPrefix("/api/v1/user-profiles/") && method == "PATCH" {
                let id = String(path.dropFirst("/api/v1/user-profiles/".count))
                recordedPatchOrder.append("profile")
                recordedPatchProfiles.append(ProfilePatchCall(id: id, body: bodyJSON))
                if shouldFailProfilePatchWith422 {
                    return (422, Data(#"{"code":"validation_error","message":"signature too long","request_id":"req-422","retryable":false,"detail":"signature too long"}"#.utf8))
                }
                if id == "profile-default" {
                    if let name = bodyJSON["username"] as? String { defaultProfileName = name }
                    if let persona = bodyJSON["persona"] as? String { defaultPersona = persona }
                    return (200, makeProfileJSON(id: "profile-default", username: defaultProfileName, persona: defaultPersona, isDefault: true))
                } else {
                    if let name = bodyJSON["username"] as? String { secondaryProfileName = name }
                    if let persona = bodyJSON["persona"] as? String { secondaryPersona = persona }
                    return (200, makeProfileJSON(id: "profile-secondary", username: secondaryProfileName, persona: secondaryPersona, isDefault: false))
                }
            }
            if path == "/api/v1/usage/tokens/summary" && method == "GET" {
                summaryCallCount += 1
                if shouldFailUsage {
                    return (503, Data(#"{"code":"unavailable","message":"usage down","retryable":true}"#.utf8))
                }
                let json = """
                [
                  {
                    "date": "2026-03-15",
                    "task_type": "main_chat",
                    "prompt_tokens": 1100,
                    "cache_write_prompt_tokens": 0,
                    "cache_read_prompt_tokens": 0,
                    "completion_tokens": 400,
                    "total_tokens": 1500,
                    "estimated_cost": 0.015
                  }
                ]
                """
                return (200, Data(json.utf8))
            }
            if path == "/api/v1/usage/tokens/history" && method == "GET" {
                if shouldFailUsage {
                    return (503, Data(#"{"code":"unavailable","message":"usage down","retryable":true}"#.utf8))
                }
                let offset = request.url
                    .flatMap { URLComponents(url: $0, resolvingAgainstBaseURL: false) }?
                    .queryItems?.first(where: { $0.name == "offset" })?.value
                    .flatMap(Int.init) ?? 0
                let items = (1 ... max(1, historyPageCount)).map { index -> String in
                    let id = "usage-entry-\(offset + index)"
                    return """
                      {
                        "id": "\(id)",
                        "provider": "openai",
                        "model": "gpt-5.6-terra",
                        "task_type": "main_chat",
                        "prompt_tokens": 1100,
                        "cache_write_prompt_tokens": 0,
                        "cache_read_prompt_tokens": 0,
                        "completion_tokens": 400,
                        "total_tokens": 1500,
                        "estimated_cost": 0.015,
                        "effective_config": {"provider": "openai", "model": "gpt-5.6-terra"},
                        "created_at": "2026-03-15T10:00:00Z"
                      }
                    """
                }
                return (200, Data("[\(items.joined(separator: ","))]".utf8))
            }
            return (404, Data(#"{"code":"not_found","message":"unexpected route","retryable":false}"#.utf8))
        }
    }

    private func makeUserJSON() -> Data {
        let json = """
        {
          "id": "user-1",
          "email": "user@example.com",
          "username": "\(accountUsername)",
          "timezone": "Asia/Shanghai",
          "display_settings": {"font_scale": "md", "chat_timestamp_format": "time_only", "theme_preset": "warm_gold"},
          "status": "active",
          "role": "user",
          "last_online_at": null,
          "bark_url": null,
          "bark_enabled": false,
          "bark_notify_chat": true
        }
        """
        return Data(json.utf8)
    }

    private func makeProfileJSON(id: String, username: String, persona: String?, isDefault: Bool) -> Data {
        let personaLiteral = persona.map { "\"\($0)\"" } ?? "null"
        let json = """
        {
          "id": "\(id)",
          "username": "\(username)",
          "avatar_url": null,
          "persona": \(personaLiteral),
          "signature": null,
          "birthday": null,
          "is_default": \(isDefault ? "true" : "false"),
          "created_at": "2026-03-01T00:00:00Z",
          "updated_at": "2026-03-15T00:00:00Z"
        }
        """
        return Data(json.utf8)
    }

    private func makeProfilesJSON() -> Data {
        let p1 = String(decoding: makeProfileJSON(id: "profile-default", username: defaultProfileName, persona: defaultPersona, isDefault: true), as: UTF8.self)
        let p2 = String(decoding: makeProfileJSON(id: "profile-secondary", username: secondaryProfileName, persona: secondaryPersona, isDefault: false), as: UTF8.self)
        return Data("[\(p1),\(p2)]".utf8)
    }
}

nonisolated private final class WeakURLProtocolBox: @unchecked Sendable {
    weak var value: URLProtocol?

    init(_ value: URLProtocol) {
        self.value = value
    }
}

nonisolated private final class ProfileAndUsageURLProtocol: URLProtocol {
    nonisolated(unsafe) static var scenario: ProfileAndUsageScenario?

    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        let scenario = Self.scenario!
        let request = self.request
        let bodyData = Self.readBody(from: request)
        let protocolBox = WeakURLProtocolBox(self)
        let deliver: @Sendable () -> Void = {
            guard let urlProtocol = protocolBox.value else { return }
            let (code, data) = scenario.response(request, bodyData: bodyData)
            let response = HTTPURLResponse(
                url: request.url!,
                statusCode: code,
                httpVersion: nil,
                headerFields: ["Content-Type": "application/json"]
            )!
            urlProtocol.client?.urlProtocol(urlProtocol, didReceive: response, cacheStoragePolicy: .notAllowed)
            urlProtocol.client?.urlProtocol(urlProtocol, didLoad: data)
            urlProtocol.client?.urlProtocolDidFinishLoading(urlProtocol)
        }
        if scenario.shouldDelayRequest(request) {
            scenario.enqueueHeldHistoryPagination {
                DispatchQueue.global(qos: .userInitiated).async(execute: deliver)
            }
        } else {
            deliver()
        }
    }

    override func stopLoading() {}

    private static func readBody(from request: URLRequest) -> Data? {
        if let body = request.httpBody { return body }
        guard let stream = request.httpBodyStream else { return nil }
        stream.open()
        defer { stream.close() }
        var data = Data()
        var buffer = [UInt8](repeating: 0, count: 4096)
        while stream.hasBytesAvailable {
            let count = stream.read(&buffer, maxLength: buffer.count)
            if count <= 0 { break }
            data.append(buffer, count: count)
        }
        return data.isEmpty ? nil : data
    }
}
