import Foundation
import Networking
import DesignSystem

/// A4 表达模板列表数据层（我的 → 表达模板）：按 scope 过滤（默认 chat），
/// 新建 / 复制 / 删除都在这里；删除失败（默认 403 / 绑定中）按行给原因。
@Observable
@MainActor
final class PromptTemplateListStore {
    enum Phase: Equatable {
        case loading
        case loaded
        case failed
    }

    /// 内部可读：行进详情页时构造子 store 用（同模块）。
    let client: BlackBoxClient
    let onSessionExpired: () -> Void
    /// 可选关联伙伴上下文（从伙伴编辑页 → 表达模板进入时透传，支持默认模板一键「复制并应用」）。
    let characterId: String?
    let characterName: String?
    let onAppliedToCharacter: ((CharacterSummary) -> Void)?

    private(set) var scope: String
    private(set) var phase: Phase = .loading
    private(set) var items: [PromptTemplateSummary] = []
    /// 删除被拒的行内原因（默认模板不可删 / 还有伙伴在用），不弹窗。
    private(set) var rowErrors: [String: String] = [:]
    private var generation = 0
    var toast: BBToastMessage?

    init(
        client: BlackBoxClient,
        initialScope: String = "chat",
        characterId: String? = nil,
        characterName: String? = nil,
        onAppliedToCharacter: ((CharacterSummary) -> Void)? = nil,
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.scope = initialScope
        self.characterId = characterId
        self.characterName = characterName
        self.onAppliedToCharacter = onAppliedToCharacter
        self.onSessionExpired = onSessionExpired
    }

    func setScope(_ scope: String) async {
        guard scope != self.scope else { return }
        self.scope = scope
        items = []
        rowErrors = [:]
        phase = .loading
        await load()
    }

    func load() async {
        generation &+= 1
        let requestedGeneration = generation
        let requestedScope = scope
        do {
            let loaded = try await client.listPromptTemplates(scope: requestedScope).map(PromptTemplateSummary.init)
            guard requestedGeneration == generation, requestedScope == scope else { return }
            items = loaded
            phase = .loaded
        } catch APIError.unauthenticated {
            guard requestedGeneration == generation else { return }
            onSessionExpired()
        } catch {
            guard requestedGeneration == generation else { return }
            toast = BBToastMessage("模板列表刷新失败", isError: true)
            phase = items.isEmpty ? .failed : .loaded
        }
    }

    /// 新建(名字 + scope)。成功返回新模板并刷新列表。
    @discardableResult
    func create(name: String, scope: String) async -> PromptTemplateSummary? {
        do {
            let created = PromptTemplateSummary(try await client.createPromptTemplate(name: name, scope: scope))
            if created.scope == self.scope {
                await load()
            }
            return created
        } catch APIError.unauthenticated {
            onSessionExpired()
            return nil
        } catch {
            return nil
        }
    }

    /// 复制(连块一起;副本非默认,可自由编辑)。成功后刷新并提示。
    func duplicate(_ template: PromptTemplateSummary) async {
        do {
            let copy = try await client.duplicatePromptTemplate(id: template.id)
            toast = BBToastMessage("已复制为「\(copy.value1.name)」")
            await load()
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            toast = BBToastMessage("没复制成功，请稍后再试", isError: true)
        }
    }

    /// 查询正在使用此模板的伙伴名称（删除前置准确提示用）。
    func fetchBoundCharacterNames(for template: PromptTemplateSummary) async -> [String] {
        do {
            let characters = try await client.listPromptTemplateBoundCharacters(id: template.id)
            return characters.map(\.name)
        } catch APIError.unauthenticated {
            onSessionExpired()
            return []
        } catch {
            return []
        }
    }

    /// 删除（视图层已做二次确认）。默认模板 403 / 仍被绑定 → 行内原因，不弹窗。
    func delete(_ template: PromptTemplateSummary) async {
        rowErrors[template.id] = nil
        do {
            try await client.deletePromptTemplate(id: template.id)
            generation &+= 1
            items.removeAll { $0.id == template.id }
            toast = BBToastMessage("已删除")
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch let error as APIError {
            rowErrors[template.id] = Self.deleteFailureReason(error, template: template)
        } catch {
            rowErrors[template.id] = "没删掉，请稍后再试"
        }
    }

    static func deleteFailureReason(_ error: APIError, template: PromptTemplateSummary) -> String {
        guard case let .http(statusCode, _, _, _) = error else { return "没删掉，请稍后再试" }
        switch statusCode {
        case 403:
            return template.isDefault ? "默认模板不可删除" : "没删掉：模板受保护"
        case 409:
            return "正被 \(template.boundCharacterCount) 个伙伴使用，请先在伙伴编辑页更换其他模板后再删除"
        default:
            return "没删掉，请稍后再试"
        }
    }
}
