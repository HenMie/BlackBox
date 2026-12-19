import Foundation
import Networking
import DesignSystem

/// 聊天页模型选择器实际需要的网络面(便于单测注入测试替身)。
protocol ConversationModelTransporting: Sendable {
    func getConversation(id: String) async throws -> Components.Schemas.ConversationResponse
    func listModelPresets(presetType: String?) async throws -> [Components.Schemas.ModelPresetResponse]
    func updateConversationModel(
        id: String,
        modelPresetId: String,
        generationConfig: Components.Schemas.GenerationConfigRequest
    ) async throws -> Components.Schemas.ConversationResponse
    func updateConversationGenerationConfig(
        id: String,
        generationConfig: Components.Schemas.GenerationConfigRequest
    ) async throws -> Components.Schemas.ConversationResponse
}

extension BlackBoxClient: ConversationModelTransporting {}

@Observable
@MainActor
final class ModelSelectorStore {
    enum Phase: Equatable {
        case idle
        case loading
        case loaded
        case failed
    }

    private let client: any ConversationModelTransporting
    private let conversationId: String
    private let onSessionExpired: () -> Void
    private let onToast: (BBToastMessage) -> Void

    private(set) var phase: Phase = .idle
    private(set) var presets: [Components.Schemas.ModelPresetResponse] = []
    private(set) var currentPresetId: String?
    private(set) var currentPresetName: String?
    private(set) var currentGenerationConfig: Components.Schemas.GenerationConfigRequest?
    private(set) var conversationTitle: String?
    private var titleRevision = 0
    private(set) var switchingPresetId: String?
    private(set) var selectionError: String?

    var isSwitching: Bool { switchingPresetId != nil }

    init(
        client: any ConversationModelTransporting,
        conversationId: String,
        initialTitle: String? = nil,
        onSessionExpired: @escaping () -> Void,
        onToast: @escaping (BBToastMessage) -> Void
    ) {
        self.client = client
        self.conversationId = conversationId
        self.conversationTitle = initialTitle
        self.onSessionExpired = onSessionExpired
        self.onToast = onToast
    }

    var pillTitle: String {
        if let currentPresetName { return currentPresetName }
        if phase == .loaded, presets.isEmpty { return "未配置" }
        return "默认"
    }

    var isSelectionDisabled: Bool {
        phase == .loaded && presets.isEmpty
    }

    var currentPreset: Components.Schemas.ModelPresetResponse? {
        guard let currentPresetId else { return nil }
        return presets.first { $0.id == currentPresetId }
    }

    func noteConversationTitle(_ title: String?) {
        titleRevision &+= 1
        conversationTitle = title
    }

    func loadIfNeeded() async {
        guard phase == .idle else { return }
        await load()
    }

    func load() async {
        phase = .loading
        let expectedTitleRevision = titleRevision
        do {
            async let conversationResult = client.getConversation(id: conversationId)
            async let presetsResult = client.listModelPresets(presetType: "text")
            let (conversation, presets) = try await (conversationResult, presetsResult)
            self.presets = presets.filter(\.isEnabled)
            currentPresetId = conversation.modelPresetId
            currentPresetName = conversation.presetName
            currentGenerationConfig = conversation.generationConfig
            if titleRevision == expectedTitleRevision {
                conversationTitle = conversation.title
            }
            phase = .loaded
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            phase = .failed
        }
    }

    @discardableResult
    func select(_ preset: Components.Schemas.ModelPresetResponse) async -> Bool {
        guard preset.id != currentPresetId else { return true }
        guard switchingPresetId == nil else { return false }
        selectionError = nil
        switchingPresetId = preset.id
        defer { switchingPresetId = nil }
        do {
            let adaptedConfig = Self.adaptedGenerationConfig(
                from: currentGenerationConfig,
                for: preset
            )
            let updated = try await client.updateConversationModel(
                id: conversationId,
                modelPresetId: preset.id,
                generationConfig: adaptedConfig
            )
            currentPresetId = updated.modelPresetId
            currentPresetName = updated.presetName
            currentGenerationConfig = updated.generationConfig
            onToast(BBToastMessage("已切换到 \(preset.name)"))
            return true
        } catch APIError.unauthenticated {
            onSessionExpired()
            return false
        } catch {
            selectionError = "没切换成功，稍后再试"
            return false
        }
    }

    /// 仅更新当前会话的生成参数（不切换模型预设），成功后立即刷新 `currentGenerationConfig`。
    func updateGenerationConfig(
        _ config: Components.Schemas.GenerationConfigRequest
    ) async -> String? {
        guard switchingPresetId == nil else {
            return "正在切换模型，请稍后再试"
        }
        do {
            let updated = try await client.updateConversationGenerationConfig(
                id: conversationId,
                generationConfig: config
            )
            currentGenerationConfig = updated.generationConfig
            currentPresetId = updated.modelPresetId
            currentPresetName = updated.presetName
            onToast(BBToastMessage("已更新对话参数"))
            return nil
        } catch APIError.unauthenticated {
            onSessionExpired()
            return "登录已失效，请重新登录"
        } catch let apiError as APIError {
            return apiError.userFacingMessage
        } catch {
            return "没保存成功，稍后再试"
        }
    }

    static func defaultGenerationConfig(
        for preset: Components.Schemas.ModelPresetResponse
    ) -> Components.Schemas.GenerationConfigRequest {
        adaptedGenerationConfig(from: nil, for: preset)
    }

    /// 切换会话模型时保留已有生成参数，仅丢弃或钳制与目标模型能力/输出上限不兼容的字段。
    /// 当会话尚未设置有效 `maxTokens` 时，使用 `TaskModelStore.defaultMaxTokens(for:)`（上限 4096）而非 65535。
    static func adaptedGenerationConfig(
        from existing: Components.Schemas.GenerationConfigRequest?,
        for preset: Components.Schemas.ModelPresetResponse
    ) -> Components.Schemas.GenerationConfigRequest {
        let capabilities = decodeCapabilities(for: preset)
        let presetMax = max(1, min(preset.maxOutputTokens, 65_535))
        let maxTokens: Int32
        if let existingMax = existing?.maxTokens, existingMax > 0 {
            maxTokens = min(existingMax, presetMax)
        } else {
            maxTokens = min(TaskModelStore.defaultMaxTokens(for: preset), presetMax)
        }

        let temperature = capabilities?.temperature == true ? existing?.temperature : nil
        let topP = capabilities?.top_p == true ? existing?.topP : nil
        let topK = capabilities?.top_k == true ? existing?.topK : nil

        let thinkingMode: String
        if let mode = existing?.thinkingMode, ["auto", "enabled", "disabled"].contains(mode) {
            thinkingMode = (mode == "auto" || capabilities?.thinking == true) ? mode : "auto"
        } else {
            thinkingMode = "auto"
        }

        let reasoningEffort: String?
        if capabilities?.reasoning == true,
           let effort = existing?.reasoningEffort?.trimmingCharacters(in: .whitespacesAndNewlines),
           !effort.isEmpty {
            if let allowed = capabilities?.reasoning_efforts, !allowed.isEmpty {
                reasoningEffort = allowed.contains(effort) ? effort : nil
            } else {
                reasoningEffort = effort
            }
        } else {
            reasoningEffort = nil
        }

        let reasoningBudget = capabilities?.reasoning == true ? existing?.reasoningBudget : nil
        let reasoningEnabled = capabilities?.reasoning == true ? existing?.reasoningEnabled : nil

        return Components.Schemas.GenerationConfigRequest(
            frequencyPenalty: existing?.frequencyPenalty,
            maxTokens: maxTokens,
            presencePenalty: existing?.presencePenalty,
            reasoningBudget: reasoningBudget,
            reasoningEffort: reasoningEffort,
            reasoningEnabled: reasoningEnabled,
            seed: existing?.seed,
            temperature: temperature,
            thinkingMode: thinkingMode,
            topK: topK,
            topP: topP
        )
    }

    private static func decodeCapabilities(
        for preset: Components.Schemas.ModelPresetResponse
    ) -> TaskModelCapabilities? {
        guard let data = try? JSONEncoder().encode(preset.capabilities) else { return nil }
        return try? JSONDecoder().decode(TaskModelCapabilities.self, from: data)
    }
}
