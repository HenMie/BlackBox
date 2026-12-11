import Foundation
import Networking

/// A4 第 1 层(查看):聊天页"查看设定与消耗"弹层的 prompt 区数据层。
/// 解析本次对话伙伴当前生效的 chat 模板(直绑 > 默认),取模板详情(块列表,
/// 含启用状态)+ render-preview(变量代换后的总字符数 / token 启发估算)。
/// 预览失败不拖垮整块区:块列表照出,估算留空。
@Observable
@MainActor
final class ConversationPromptStore {
    enum Phase: Equatable {
        case idle
        case loading
        case loaded
        case failed
    }

    private let client: BlackBoxClient
    private let characterId: String
    private let modelPresetIdProvider: () -> String?
    private let onSessionExpired: () -> Void

    private(set) var phase: Phase = .idle
    private(set) var templateName: String = ""
    private(set) var isDefaultTemplate = false
    private(set) var blocks: [PromptBlockSummary] = []
    private(set) var totalChars: Int?
    private(set) var tokenEstimate: Int?

    init(
        client: BlackBoxClient,
        characterId: String,
        modelPresetIdProvider: @escaping () -> String? = { nil },
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.characterId = characterId
        self.modelPresetIdProvider = modelPresetIdProvider
        self.onSessionExpired = onSessionExpired
    }

    func loadIfNeeded() async {
        guard phase == .idle || phase == .failed else { return }
        await load()
    }

    func load() async {
        phase = .loading
        do {
            async let characterResult = client.getCharacter(id: characterId)
            async let templatesResult = client.listPromptTemplates(scope: "chat")
            let character = try await characterResult
            let templates = try await templatesResult.map(PromptTemplateSummary.init)
            guard let templateId = PromptTemplateLogic.currentTemplateID(
                promptTemplateID: character.promptTemplateId,
                templates: templates
            ) else {
                // 极端情况:连默认模板都没补齐。如实告知,不编造。
                templateName = ""
                blocks = []
                totalChars = nil
                tokenEstimate = nil
                phase = .loaded
                return
            }
            let activePresetId = modelPresetIdProvider()
            async let detailResult = client.getPromptTemplate(id: templateId)
            // render-preview 尽力而为(模板被删等 404 不影响块列表展示)。
            async let previewResult = client.renderPromptPreview(
                templateId: templateId,
                characterId: characterId,
                modelPresetId: activePresetId
            )
            let detail = try await detailResult
            let preview = try? await previewResult
            templateName = detail.value1.name
            isDefaultTemplate = detail.value1.isDefault
            blocks = detail.value2.blocks.map(PromptBlockSummary.init).sorted { $0.orderNo < $1.orderNo }
            totalChars = preview.map { Int($0.totalChars) }
            tokenEstimate = preview.flatMap { $0.tokenEstimateAvailable ? $0.totalTokenEstimate.map { Int($0) } : nil }
            phase = .loaded
        } catch APIError.unauthenticated {
            phase = .idle
            onSessionExpired()
        } catch {
            phase = .failed
        }
    }

    var enabledBlockCount: Int {
        blocks.filter(\.enabled).count
    }
}
