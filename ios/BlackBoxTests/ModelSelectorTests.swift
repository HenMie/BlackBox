import Foundation
import Networking
import DesignSystem
import XCTest
@testable import BlackBox

/// A5 聊天页模型选择器:切换请求的生成配置语义(与前端
/// `conversation-model-controls.tsx` + `defaultGenerationConfig` 对齐)。
///
/// 回归背景:此前切换是"回带会话旧配置",旧配置里的温度 / max_tokens 属于
/// 上一个模型,服务端按目标预设的能力与输出上限校验后 400,而失败 toast 被
/// 底部弹层挡住 —— 用户看到的就是"切换使用模型无反应"。
@MainActor
final class ModelSelectorTests: XCTestCase {
    // MARK: - 夹具

    private func preset(
        id: String,
        name: String? = nil,
        maxOutputTokens: Int32 = 4096
    ) throws -> Components.Schemas.ModelPresetResponse {
        let json: [String: Any] = [
            "id": id, "created_at": "2026-09-08T00:00:00Z", "updated_at": "2026-09-08T00:00:00Z",
            "name": name ?? id, "provider": "openai", "model_name": "gpt-5.6-terra",
            "max_output_tokens": maxOutputTokens,
            "capabilities": ["temperature": false, "top_p": false],
            "is_enabled": true, "preset_type": "text", "is_valid": true, "is_global": true,
            "input_price_per_million": 0, "cache_write_input_price_per_million": 0,
            "cache_read_input_price_per_million": 0, "output_price_per_million": 0,
        ]
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        return try decoder.decode(
            Components.Schemas.ModelPresetResponse.self,
            from: JSONSerialization.data(withJSONObject: json)
        )
    }

    private func conversation(
        presetId: String?,
        presetName: String?,
        config: Components.Schemas.GenerationConfigRequest = .init(
            maxTokens: 65_535,
            temperature: 0.7,
            thinkingMode: "enabled"
        )
    ) -> Components.Schemas.ConversationResponse {
        .init(
            characterId: "b3f6c8d2-0000-4000-8000-000000000003",
            createdAt: Date(timeIntervalSince1970: 1_700_000_000),
            generationConfig: config,
            id: "b3f6c8d2-0000-4000-8000-000000000001",
            messageCount: 3,
            modelAvailable: true,
            modelPresetId: presetId,
            presetName: presetName,
            status: "active",
            updatedAt: Date(timeIntervalSince1970: 1_700_000_000),
            userProfileId: "b3f6c8d2-0000-4000-8000-000000000002",
            userProfileName: "默认身份"
        )
    }

    private func makeStore(
        _ transport: ModelSelectorTestTransport,
        sessionExpired: @escaping () -> Void = {},
        toast: @escaping (BBToastMessage) -> Void = { _ in }
    ) -> ModelSelectorStore {
        ModelSelectorStore(
            client: transport,
            conversationId: "b3f6c8d2-0000-4000-8000-000000000001",
            onSessionExpired: sessionExpired,
            onToast: toast
        )
    }

    // MARK: - 切换语义

    func testSwitchSendsTargetPresetDefaultsInsteadOfPreviousConfig() async throws {
        let old = try preset(id: "old", maxOutputTokens: 65_535)
        let new = try preset(id: "new", name: "新模型", maxOutputTokens: 4096)
        // 会话当前配置属于旧模型:温度 0.7 + max_tokens 65535 + thinking enabled。
        let transport = ModelSelectorTestTransport(
            conversation: conversation(presetId: old.id, presetName: old.name),
            presets: [old, new]
        )
        var toasts: [BBToastMessage] = []
        let store = makeStore(transport, toast: { toasts.append($0) })
        await store.load()
        XCTAssertEqual(store.currentPresetId, old.id)
        XCTAssertEqual(store.pillTitle, old.name)

        let switched = await store.select(new)

        XCTAssertTrue(switched)
        XCTAssertNil(store.selectionError)
        XCTAssertEqual(store.currentPresetId, new.id)
        XCTAssertEqual(store.pillTitle, "新模型")
        XCTAssertEqual(toasts.last, BBToastMessage("已切换到 新模型"))
        XCTAssertFalse(store.isSwitching)

        let recorded = await transport.lastUpdate()
        let request = try XCTUnwrap(recorded)
        XCTAssertEqual(request.modelPresetId, new.id)
        // 目标预设的默认配置:清空上一个模型的调参,上限收到目标模型输出上限。
        XCTAssertNil(request.generationConfig.temperature)
        XCTAssertNil(request.generationConfig.topP)
        XCTAssertNil(request.generationConfig.reasoningEffort)
        XCTAssertEqual(request.generationConfig.thinkingMode, "auto")
        XCTAssertEqual(request.generationConfig.maxTokens, 4096)
    }

    func testDefaultGenerationConfigClampsToServerCeiling() throws {
        let huge = try preset(id: "huge", maxOutputTokens: 200_000)
        let config = ModelSelectorStore.defaultGenerationConfig(for: huge)
        // 与前端 outputLimit 一致:上限 65535(服务端再按预设上限校验)。
        XCTAssertEqual(config.maxTokens, 65_535)

        let zero = try preset(id: "zero", maxOutputTokens: 0)
        // max_tokens 必须为正(服务端 bad_request)。
        XCTAssertEqual(ModelSelectorStore.defaultGenerationConfig(for: zero).maxTokens, 1)
    }

    func testSelectingCurrentPresetDoesNotPatch() async throws {
        let current = try preset(id: "current")
        let transport = ModelSelectorTestTransport(
            conversation: conversation(presetId: current.id, presetName: current.name),
            presets: [current]
        )
        let store = makeStore(transport)
        await store.load()

        let switched = await store.select(current)

        XCTAssertTrue(switched)
        let recorded = await transport.lastUpdate()
        XCTAssertNil(recorded)
    }

    // MARK: - 失败反馈

    func testFailedSwitchSurfacesErrorInSheetAndKeepsCurrentPreset() async throws {
        let old = try preset(id: "old")
        let new = try preset(id: "new", name: "新模型", maxOutputTokens: 4096)
        let transport = ModelSelectorTestTransport(
            conversation: conversation(presetId: old.id, presetName: old.name),
            presets: [old, new],
            updateFailure: .http(
                statusCode: 400,
                code: "bad_request",
                message: "max_tokens exceeds model output limit of 4096",
                retryable: false
            )
        )
        let store = makeStore(transport)
        await store.load()

        let switched = await store.select(new)

        XCTAssertFalse(switched)
        // 就地可见的失败原因(弹层盖住了聊天页 toast,不能只发 toast)。
        XCTAssertEqual(store.selectionError, "没切换成功，稍后再试")
        XCTAssertEqual(store.currentPresetId, old.id)
        XCTAssertEqual(store.pillTitle, old.name)
        XCTAssertFalse(store.isSwitching)
    }

    func testRetryClearsPreviousError() async throws {
        let old = try preset(id: "old")
        let new = try preset(id: "new")
        let transport = ModelSelectorTestTransport(
            conversation: conversation(presetId: old.id, presetName: old.name),
            presets: [old, new],
            updateFailure: .transport("boom")
        )
        let store = makeStore(transport)
        await store.load()
        _ = await store.select(new)
        XCTAssertNotNil(store.selectionError)

        await transport.setUpdateFailure(nil)
        let switched = await store.select(new)

        XCTAssertTrue(switched)
        XCTAssertNil(store.selectionError)
        XCTAssertEqual(store.currentPresetId, new.id)
    }

    func testUnauthenticatedSwitchExpiresSession() async throws {
        let old = try preset(id: "old")
        let new = try preset(id: "new")
        let transport = ModelSelectorTestTransport(
            conversation: conversation(presetId: old.id, presetName: old.name),
            presets: [old, new],
            updateFailure: .unauthenticated
        )
        var expired = false
        let store = makeStore(transport, sessionExpired: { expired = true })
        await store.load()

        let switched = await store.select(new)

        XCTAssertFalse(switched)
        XCTAssertTrue(expired)
        XCTAssertNil(store.selectionError)
    }

    func testSlowInitialLoadDoesNotOverwriteNewerRenamedConversationTitle() async throws {
        let model = try preset(id: "model")
        var serverConversation = conversation(presetId: model.id, presetName: model.name)
        serverConversation.title = "旧标题"
        let transport = ModelSelectorTestTransport(
            conversation: serverConversation,
            presets: [model],
            suspendConversationFetch: true
        )
        let store = ModelSelectorStore(
            client: transport,
            conversationId: serverConversation.id,
            initialTitle: "旧标题",
            onSessionExpired: {},
            onToast: { _ in }
        )

        let loadTask = Task { await store.load() }
        await transport.waitForSuspendedConversationFetch()

        // User renames conversation while initial load() is still in flight.
        store.noteConversationTitle("新标题")
        XCTAssertEqual(store.conversationTitle, "新标题")

        await transport.resumeConversationFetch()
        await loadTask.value

        XCTAssertEqual(store.phase, .loaded)
        XCTAssertEqual(store.conversationTitle, "新标题", "Late initial load must not clobber a newer title update")
    }
}

/// 模型选择器的网络替身(记录最后一次 PATCH 的入参)。
private actor ModelSelectorTestTransport: ConversationModelTransporting {
    struct Update: Sendable {
        let modelPresetId: String
        let generationConfig: Components.Schemas.GenerationConfigRequest
    }

    private let base: Components.Schemas.ConversationResponse
    private let presets: [Components.Schemas.ModelPresetResponse]
    private var updateFailure: APIError?
    private var recordedUpdate: Update?
    private var suspendConversationFetch: Bool
    private var conversationContinuation: CheckedContinuation<Void, Never>?
    private var conversationFetchWaiter: CheckedContinuation<Void, Never>?

    init(
        conversation: Components.Schemas.ConversationResponse,
        presets: [Components.Schemas.ModelPresetResponse],
        updateFailure: APIError? = nil,
        suspendConversationFetch: Bool = false
    ) {
        base = conversation
        self.presets = presets
        self.updateFailure = updateFailure
        self.suspendConversationFetch = suspendConversationFetch
    }

    func setUpdateFailure(_ failure: APIError?) { updateFailure = failure }

    func lastUpdate() -> Update? { recordedUpdate }

    func waitForSuspendedConversationFetch() async {
        if conversationContinuation != nil { return }
        await withCheckedContinuation { conversationFetchWaiter = $0 }
    }

    func resumeConversationFetch() {
        suspendConversationFetch = false
        conversationContinuation?.resume()
        conversationContinuation = nil
    }

    func getConversation(id: String) async throws -> Components.Schemas.ConversationResponse {
        if suspendConversationFetch {
            await withCheckedContinuation { continuation in
                conversationContinuation = continuation
                conversationFetchWaiter?.resume()
                conversationFetchWaiter = nil
            }
        }
        return base
    }

    func listModelPresets(presetType: String?) async throws -> [Components.Schemas.ModelPresetResponse] { presets }

    func updateConversationModel(
        id: String,
        modelPresetId: String,
        generationConfig: Components.Schemas.GenerationConfigRequest
    ) async throws -> Components.Schemas.ConversationResponse {
        if let updateFailure { throw updateFailure }
        recordedUpdate = Update(modelPresetId: modelPresetId, generationConfig: generationConfig)
        var updated = base
        updated.modelPresetId = modelPresetId
        updated.presetName = presets.first { $0.id == modelPresetId }?.name
        updated.generationConfig = generationConfig
        return updated
    }
}
