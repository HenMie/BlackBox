import Foundation
import Networking
import DesignSystem

/// A4 伙伴人格模板切换器(编辑页"人格模板"行 → 弹层)数据层。
/// 列出 chat scope 模板,选中即 PATCH 角色的 `prompt_template_id`(直绑)。
/// 三态字段说明:契约里 null = 清除绑定回落默认,但生成客户端对可空字段用
/// encodeIfPresent(发不出显式 null),因此"恢复默认"= 选择列表里的默认模板
/// (显式绑定回默认 id),语义等价。见 BlackBoxClient.updateCharacter 注释。
@Observable
@MainActor
final class PromptTemplatePickerStore {
    enum Phase: Equatable {
        case loading
        case loaded
        case failed
    }

    /// 内部可读：弹层内「管理模板」构造列表 store 用（同模块）。
    let client: BlackBoxClient
    let onSessionExpired: () -> Void
    let characterId: String
    let characterName: String

    private(set) var phase: Phase = .loading
    private(set) var templates: [PromptTemplateSummary] = []
    private(set) var currentTemplateID: String?
    private(set) var switchingTemplateID: String?
    var toast: BBToastMessage?

    /// 角色经旧版方案（chat_scheme_id）绑定：切换会改为直绑，先如实告知。
    private(set) var hasSchemeBinding: Bool

    init(
        character: CharacterSummary,
        client: BlackBoxClient,
        onSessionExpired: @escaping () -> Void
    ) {
        self.characterId = character.id
        self.characterName = character.name
        self.client = client
        self.onSessionExpired = onSessionExpired
        self.hasSchemeBinding = character.chatSchemeId != nil
        self.currentTemplateID = character.promptTemplateId
    }

    func noteExternalSwitch(to character: CharacterSummary) {
        currentTemplateID = character.promptTemplateId
        hasSchemeBinding = character.chatSchemeId != nil
    }

    func load() async {
        do {
            templates = try await client.listPromptTemplates(scope: "chat").map(PromptTemplateSummary.init)
            currentTemplateID = PromptTemplateLogic.currentTemplateID(
                promptTemplateID: currentTemplateID,
                templates: templates
            )
            phase = .loaded
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            phase = templates.isEmpty ? .failed : .loaded
        }
    }

    /// 切换:PATCH `prompt_template_id`;成功返回更新后的角色(调用方同步上层)。
    @discardableResult
    func select(_ template: PromptTemplateSummary) async -> CharacterSummary? {
        guard template.id != currentTemplateID, switchingTemplateID == nil else { return nil }
        switchingTemplateID = template.id
        defer { switchingTemplateID = nil }
        do {
            let updated = try await client.updateCharacter(id: characterId, promptTemplateId: template.id)
            currentTemplateID = template.id
            hasSchemeBinding = updated.chatSchemeId != nil
            toast = BBToastMessage("已切换到「\(template.name)」")
            return CharacterSummary(updated)
        } catch APIError.unauthenticated {
            onSessionExpired()
            return nil
        } catch {
            toast = BBToastMessage("没切换成功，请稍后再试", isError: true)
            return nil
        }
    }
}
