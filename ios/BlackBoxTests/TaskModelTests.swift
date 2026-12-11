import Foundation
import Networking
import XCTest
@testable import BlackBox

@MainActor
final class TaskModelTests: XCTestCase {
    private func response(mode: String = "follow_admin", effective: String? = "model", max: Int32 = 512) -> Components.Schemas.SettingsModelResponse {
        .init(adminPresetId: "model", adminPresetName: "默认模型", assignmentMode: mode,
              effectivePresetId: effective, effectivePresetName: effective == nil ? nil : "模型",
              generationConfig: .init(maxTokens: max, temperature: 0.7, thinkingMode: "auto"),
              isAdminDefaultConfigured: true, taskType: "diary")
    }

    private func preset(
        id: String = "model",
        capabilities: [String: Any] = ["temperature": true],
        isEnabled: Bool = true
    ) throws -> Components.Schemas.ModelPresetResponse {
        let json: [String: Any] = ["id": id, "created_at": "2026-09-08T00:00:00Z", "updated_at": "2026-09-08T00:00:00Z",
            "name": id, "provider": "provider", "model_name": id, "max_output_tokens": 4096,
            "capabilities": capabilities, "is_enabled": isEnabled, "preset_type": "text", "is_valid": true, "is_global": true,
            "input_price_per_million": 0, "cache_write_input_price_per_million": 0,
            "cache_read_input_price_per_million": 0, "output_price_per_million": 0]
        let decoder = JSONDecoder(); decoder.dateDecodingStrategy = .iso8601
        return try decoder.decode(Components.Schemas.ModelPresetResponse.self, from: JSONSerialization.data(withJSONObject: json))
    }

    func testFollowAdminResolvesAdminPresetAndKeepsServerParameters() async throws {
        let client = TaskModelTestClient(response: response(), presets: [try preset()])
        let store = TaskModelStore(task: .diary, client: client, onSessionExpired: {})
        await store.load()
        XCTAssertNil(store.loadError)
        XCTAssertEqual(store.selectedPreset?.id, "model")
        XCTAssertFalse(store.hasChanges)
        store.draft?.maxTokens = "1024"
        let success = await store.save()
        XCTAssertTrue(success)
        let savedRequest = await client.lastSaved()
        let saved = try XCTUnwrap(savedRequest)
        XCTAssertEqual(saved.task, "diary")
        XCTAssertEqual(saved.mode, "follow_admin")
        XCTAssertNil(saved.preset)
        XCTAssertEqual(saved.config.maxTokens, 1024)
        XCTAssertEqual(saved.config.temperature, 0.7)
        XCTAssertFalse(store.hasChanges)
    }

    func testSwitchingModelDoesNotSilentlyDropUnsupportedParameters() async throws {
        let client = TaskModelTestClient(response: response(), presets: [try preset(), try preset(id: "other", capabilities: [:])])
        let store = TaskModelStore(task: .moment, client: client, onSessionExpired: {})
        await store.load()
        store.draft?.selection = .preset("other")
        let invalid = await store.save()
        XCTAssertFalse(invalid)
        XCTAssertEqual(store.draft?.temperature, "0.7")
        XCTAssertTrue(store.saveError?.contains("不支持创意度（温度）") == true)
        store.draft?.temperature = ""
        let saved = await store.save()
        XCTAssertTrue(saved)
        let savedRequest = await client.lastSaved()
        let request = try XCTUnwrap(savedRequest)
        XCTAssertEqual(request.task, "moment")
        XCTAssertEqual(request.preset, "other")
        XCTAssertNil(request.config.temperature)
    }

    func testLimitsAndInvalidNumbersFailWithoutChangingDraft() async throws {
        let client = TaskModelTestClient(response: response(), presets: [try preset()])
        let store = TaskModelStore(task: .diary, client: client, onSessionExpired: {})
        await store.load()
        for value in ["0", "4097", "2.5", "", "invalid"] {
            store.draft?.maxTokens = value
            XCTAssertThrowsError(try store.configuration())
            XCTAssertEqual(store.draft?.maxTokens, value)
        }
        store.draft?.maxTokens = "4096"
        for value in ["NaN", "infinity", "2.1", "invalid"] {
            store.draft?.temperature = value
            XCTAssertThrowsError(try store.configuration())
        }
    }

    func testUnavailableCustomDoesNotBecomeFollowAdmin() async throws {
        let client = TaskModelTestClient(response: response(mode: "custom", effective: nil), presets: [try preset()])
        let store = TaskModelStore(task: .diary, client: client, onSessionExpired: {})
        await store.load()
        XCTAssertEqual(store.draft?.selection, .unavailable)
        XCTAssertNil(store.selectedPreset)
        let saved = await store.save()
        XCTAssertFalse(saved)
        let request = await client.lastSaved()
        XCTAssertNil(request)
    }

    func testFailureKeepsInputsAndCanRetrySameTask() async throws {
        let client = TaskModelTestClient(response: response(), presets: [try preset()], failSave: true)
        let store = TaskModelStore(task: .moment, client: client, onSessionExpired: {})
        await store.load()
        store.draft?.maxTokens = "2048"
        let before = store.draft
        let saved = await store.save()
        XCTAssertFalse(saved)
        XCTAssertEqual(store.draft, before)
        XCTAssertTrue(store.hasChanges)
        XCTAssertNotNil(store.saveError)
    }

    func testReasoningAndThinkingUseDeclaredCapabilities() async throws {
        let client = TaskModelTestClient(response: response(), presets: [try preset(capabilities: ["temperature":true, "reasoning":true, "reasoning_efforts":["low", "high"], "thinking":true])])
        let store = TaskModelStore(task: .diary, client: client, onSessionExpired: {})
        await store.load()
        store.draft?.reasoningEffort = "unknown"
        XCTAssertThrowsError(try store.configuration())
        store.draft?.reasoningEffort = "high"
        store.draft?.thinkingMode = "enabled"
        XCTAssertEqual(try store.configuration().reasoningEffort, "high")
        XCTAssertEqual(try store.configuration().thinkingMode, "enabled")
    }

    func testChatTaskModelIsEditable() async throws {
        let client = TaskModelTestClient(response: response(), presets: [try preset(id: "model"), try preset(id: "chat-v2")])
        let store = TaskModelStore(task: .chat, client: client, onSessionExpired: {})
        await store.load()
        XCTAssertEqual(SocialModelTask.chat.rawValue, "main_chat")
        XCTAssertEqual(SocialModelTask.chat.title, "默认对话模型")
        store.draft?.selection = .preset("chat-v2")
        let saved = await store.save()
        XCTAssertTrue(saved)
        let savedRequest = await client.lastSaved()
        let request = try XCTUnwrap(savedRequest)
        XCTAssertEqual(request.task, "main_chat")
        XCTAssertEqual(request.mode, "custom")
        XCTAssertEqual(request.preset, "chat-v2")
    }

    func testDisabledPresetsAreExcludedFromSelectionAndBoundDisabledPresetBecomesUnavailable() async throws {
        let enabled = try preset(id: "enabled-model", isEnabled: true)
        let disabled = try preset(id: "disabled-model", isEnabled: false)
        let client = TaskModelTestClient(
            response: response(mode: "custom", effective: "disabled-model"),
            presets: [enabled, disabled]
        )
        let store = TaskModelStore(task: .chat, client: client, onSessionExpired: {})
        await store.load()

        XCTAssertEqual(store.presets.map(\.id), ["enabled-model"])
        XCTAssertEqual(store.draft?.selection, .unavailable)
        XCTAssertNil(store.selectedPreset)

        let rejectedSave = await store.save()
        XCTAssertFalse(rejectedSave)
        let savedBeforeSwitch = await client.lastSaved()
        XCTAssertNil(savedBeforeSwitch)

        store.draft?.selection = .preset("enabled-model")
        XCTAssertEqual(store.selectedPreset?.id, "enabled-model")
        let acceptedSave = await store.save()
        XCTAssertTrue(acceptedSave)
        let savedAfterSwitch = await client.lastSaved()
        XCTAssertEqual(savedAfterSwitch?.preset, "enabled-model")
    }
}

private actor TaskModelTestClient: TaskModelTransporting {
    struct Saved: Sendable {
        let task: String
        let mode: String
        let preset: String?
        let config: Components.Schemas.SettingsGenerationConfig
    }
    let response: Components.Schemas.SettingsModelResponse
    let presets: [Components.Schemas.ModelPresetResponse]
    let failSave: Bool
    private var saved: Saved?
    init(response: Components.Schemas.SettingsModelResponse, presets: [Components.Schemas.ModelPresetResponse], failSave: Bool = false) {
        self.response = response; self.presets = presets; self.failSave = failSave
    }
    func lastSaved() -> Saved? { saved }
    func taskModel(taskType: String) async throws -> Components.Schemas.SettingsModelResponse { response }
    func listModelPresets(presetType: String?) async throws -> [Components.Schemas.ModelPresetResponse] { presets }
    func updateTaskModel(taskType: String, assignmentMode: String, modelPresetId: String?, generationConfig: Components.Schemas.SettingsGenerationConfig) async throws -> Components.Schemas.SettingsModelResponse {
        if failSave { throw URLError(.notConnectedToInternet) }
        saved = Saved(task: taskType, mode: assignmentMode, preset: modelPresetId, config: generationConfig)
        var updated = response
        updated.taskType = taskType; updated.assignmentMode = assignmentMode
        updated.effectivePresetId = modelPresetId ?? response.adminPresetId
        updated.generationConfig = generationConfig
        return updated
    }
}
