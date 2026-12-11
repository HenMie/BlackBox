import Foundation
import Networking
import DesignSystem

/// A4 表达模板详情（编辑器本体）数据层：模板 + 段落列表（按 order_no）。
/// 默认模板只读（段落增删改排序都会被 403）：视图层允许查看全文，并提供「复制」出口。
/// 段落的开关 / 排序 / 删除都做乐观更新，失败回滚 + toast。
@Observable
@MainActor
final class PromptTemplateDetailStore {
    enum Phase: Equatable {
        case loading
        case loaded
        case failed
    }

    enum PreviewPhase: Equatable {
        case idle
        case loading
        case loaded
        case failed
    }

    private let client: BlackBoxClient
    private let onSessionExpired: () -> Void
    private let onAppliedToCharacter: ((CharacterSummary) -> Void)?
    private var loadGeneration = 0
    private var loadedVariablesScope: String?
    private(set) var isMutating = false

    /// 可选关联伙伴上下文：从伙伴表达风格进入时透传，支持预览带入伙伴信息及一键「复制并应用」。
    let characterId: String?
    let characterName: String?

    private(set) var templateId: String
    private(set) var phase: Phase = .loading
    private(set) var template: PromptTemplateSummary?
    private(set) var blocks: [PromptBlockSummary] = []

    private(set) var previewPhase: PreviewPhase = .idle
    private(set) var preview: RenderedPromptPreview?

    /// 变量目录（段落编辑器「插入变量」；懒加载，失败不阻塞编辑）。
    private(set) var variableGroups: [PromptVariableGroup] = []
    private(set) var variablesLoaded = false
    private(set) var variablesFailed = false

    var toast: BBToastMessage?

    /// 默认模板只读（契约 §12：改受保护字段 / 动段落都 403）。
    var isReadOnly: Bool { template?.isDefault == true }

    /// 是否支持在复制默认模板后一键直接应用给当前伙伴（仅聊天模板可直绑 prompt_template_id）。
    var canApplyToCharacter: Bool {
        characterId != nil && template?.scope == "chat"
    }

    init(
        templateId: String,
        client: BlackBoxClient,
        characterId: String? = nil,
        characterName: String? = nil,
        onAppliedToCharacter: ((CharacterSummary) -> Void)? = nil,
        onSessionExpired: @escaping () -> Void
    ) {
        self.templateId = templateId
        self.client = client
        self.characterId = characterId
        self.characterName = characterName
        self.onAppliedToCharacter = onAppliedToCharacter
        self.onSessionExpired = onSessionExpired
    }

    func load() async {
        guard !isMutating else { return }
        loadGeneration &+= 1
        let generation = loadGeneration
        let id = templateId
        do {
            let detail = try await client.getPromptTemplate(id: id)
            guard generation == loadGeneration, id == templateId else { return }
            template = PromptTemplateSummary(detail)
            blocks = detail.value2.blocks.map(PromptBlockSummary.init).sorted { $0.orderNo < $1.orderNo }
            phase = .loaded
        } catch APIError.unauthenticated {
            guard generation == loadGeneration else { return }
            onSessionExpired()
        } catch {
            guard generation == loadGeneration else { return }
            toast = BBToastMessage("模板刷新失败", isError: true)
            phase = template == nil ? .failed : .loaded
        }
    }

    /// 开关块(即时生效):乐观更新,失败回滚。
    func setEnabled(_ block: PromptBlockSummary, _ enabled: Bool) async {
        guard !isReadOnly, !isMutating else { return }
        isMutating = true
        loadGeneration &+= 1
        defer { isMutating = false }
        guard let index = blocks.firstIndex(where: { $0.id == block.id }) else { return }
        blocks[index].enabled = enabled
        do {
            _ = try await client.updatePromptBlock(id: block.id, enabled: enabled)
        } catch APIError.unauthenticated {
            blocks[index].enabled = !enabled
            onSessionExpired()
        } catch {
            blocks[index].enabled = !enabled
            toast = BBToastMessage(
                isReadOnly ? "默认模板的段落不可修改，请先复制一份" : "没改成功，请稍后再试",
                isError: true
            )
        }
    }

    /// 排序(排序模式拖拽):乐观重排 + 全量提交,失败回滚重拉。
    func moveBlocks(from source: IndexSet, to destination: Int) async {
        guard !isReadOnly, !isMutating else { return }
        isMutating = true
        loadGeneration &+= 1
        defer { isMutating = false }
        let previous = blocks
        let newIDs = PromptTemplateLogic.movedBlockIDs(ids: blocks.map(\.id), from: source, to: destination)
        blocks = newIDs.compactMap { id in previous.first(where: { $0.id == id }) }
        do {
            let reordered = try await client.reorderPromptBlocks(templateId: templateId, blockIds: newIDs)
            blocks = reordered.map(PromptBlockSummary.init).sorted { $0.orderNo < $1.orderNo }
        } catch APIError.unauthenticated {
            blocks = previous
            onSessionExpired()
        } catch {
            blocks = previous
            toast = BBToastMessage("没排成功，请稍后再试", isError: true)
        }
    }

    /// 删除块(视图层已二次确认):乐观移除,失败回滚。
    func delete(_ block: PromptBlockSummary) async {
        guard !isReadOnly, !isMutating else { return }
        isMutating = true
        loadGeneration &+= 1
        defer { isMutating = false }
        let previous = blocks
        blocks.removeAll { $0.id == block.id }
        do {
            try await client.deletePromptBlock(id: block.id)
        } catch APIError.unauthenticated {
            blocks = previous
            onSessionExpired()
        } catch {
            blocks = previous
            toast = BBToastMessage("没删掉，请稍后再试", isError: true)
        }
    }

    /// 保存块(editing = nil 新建,否则更新 title/role/content)。
    /// 新建排到末尾(order_no = 现有最大值 + 1)。
    @discardableResult
    func saveBlock(
        editing: PromptBlockSummary?,
        title: String,
        role: String,
        content: String
    ) async -> Bool {
        guard !isReadOnly, !isMutating else { return false }
        isMutating = true
        loadGeneration &+= 1
        defer { isMutating = false }
        do {
            if let editing {
                let updated = try await client.updatePromptBlock(
                    id: editing.id, title: title, content: content, role: role
                )
                if let index = blocks.firstIndex(where: { $0.id == editing.id }) {
                    blocks[index] = PromptBlockSummary(updated)
                }
            } else {
                let nextOrderNo = (blocks.map(\.orderNo).max() ?? 0) + 1
                let created = try await client.createPromptBlock(
                    templateId: templateId,
                    title: title,
                    content: content,
                    role: role,
                    orderNo: nextOrderNo
                )
                blocks.append(PromptBlockSummary(created))
                blocks.sort { $0.orderNo < $1.orderNo }
            }
            return true
        } catch APIError.unauthenticated {
            onSessionExpired()
            return false
        } catch {
            return false
        }
    }

    /// 复制当前模板为副本（默认模板的「想改先复制」出口）。
    /// 若带有关联伙伴上下文且为聊天模板，复制后直接绑定给该伙伴，一步完成「复制并应用」。
    @discardableResult
    func duplicateAndSwitch() async -> Bool {
        guard !isMutating else { return false }
        isMutating = true
        loadGeneration &+= 1
        defer { isMutating = false }
        do {
            let copy = try await client.duplicatePromptTemplate(id: templateId)
            templateId = copy.value1.id
            template = PromptTemplateSummary(copy)
            blocks = copy.value2.blocks.map(PromptBlockSummary.init).sorted { $0.orderNo < $1.orderNo }
            preview = nil
            previewPhase = .idle
            phase = .loaded

            if let characterId, copy.value1.scope == "chat" {
                do {
                    let updated = try await client.updateCharacter(id: characterId, promptTemplateId: copy.value1.id)
                    onAppliedToCharacter?(CharacterSummary(updated))
                    let message = characterName.map { "已复制并应用给\($0)，现在可以修改了" }
                        ?? "已复制并应用，现在可以修改了"
                    toast = BBToastMessage(message)
                } catch APIError.unauthenticated {
                    onSessionExpired()
                    return false
                } catch {
                    toast = BBToastMessage("已复制为「\(copy.value1.name)」，但应用给伙伴失败，请在伙伴编辑页手动选择", isError: true)
                }
            } else {
                toast = BBToastMessage("已复制为「\(copy.value1.name)」，现在可以修改了")
            }
            return true
        } catch APIError.unauthenticated {
            onSessionExpired()
            return false
        } catch {
            toast = BBToastMessage("没复制成功，请稍后再试", isError: true)
            return false
        }
    }

    /// 重命名非默认模板。成功返回 nil，失败返回错误文案供弹层内展示。
    func renameTemplate(to newName: String) async -> String? {
        let trimmed = newName.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return "模板名称不能为空" }
        guard !isReadOnly, !isMutating else { return "当前模板不可重命名" }
        isMutating = true
        loadGeneration &+= 1
        defer { isMutating = false }
        do {
            let updated = try await client.updatePromptTemplate(id: templateId, name: trimmed)
            template = PromptTemplateSummary(updated)
            toast = BBToastMessage("模板已重命名")
            return nil
        } catch APIError.unauthenticated {
            onSessionExpired()
            return "登录已失效，请重新登录"
        } catch let apiError as APIError {
            return apiError.userFacingMessage
        } catch {
            return "没改成功，请稍后再试"
        }
    }

    /// 删除非默认模板；若仍被伙伴绑定则返回 false 并提示原因。
    @discardableResult
    func deleteTemplate() async -> Bool {
        guard !isReadOnly, !isMutating else { return false }
        isMutating = true
        loadGeneration &+= 1
        defer { isMutating = false }
        do {
            try await client.deletePromptTemplate(id: templateId)
            return true
        } catch APIError.unauthenticated {
            onSessionExpired()
            return false
        } catch let apiError as APIError {
            toast = BBToastMessage(apiError.userFacingMessage, isError: true)
            return false
        } catch {
            toast = BBToastMessage("没删掉，请稍后再试", isError: true)
            return false
        }
    }

    /// 预览效果（编辑器「预览」按钮；带入关联伙伴与对应任务的有效模型预设以输出准确 Token 估算）。
    func loadPreview() async {
        previewPhase = .loading
        do {
            let taskType: String
            switch template?.scope {
            case "diary": taskType = "diary"
            case "moment": taskType = "moment"
            default: taskType = "main_chat"
            }
            let effectivePresetId = (try? await client.taskModel(taskType: taskType))?.effectivePresetId
            preview = RenderedPromptPreview(
                try await client.renderPromptPreview(
                    templateId: templateId,
                    characterId: characterId,
                    modelPresetId: effectivePresetId
                )
            )
            previewPhase = .loaded
        } catch APIError.unauthenticated {
            previewPhase = .idle
            onSessionExpired()
        } catch {
            previewPhase = .failed
        }
    }

    /// 变量目录懒加载（进段落编辑 sheet 时按模板用途 scope 拉取并过滤；失败给行内提示，可重试）。
    func loadVariablesIfNeeded() async {
        let targetScope = template?.scope
        guard !variablesLoaded || loadedVariablesScope != targetScope else { return }
        do {
            let catalog = try await client.listPromptVariables(scope: targetScope)
            variableGroups = catalog.namespaces
                .map { PromptVariableGroup($0, scope: targetScope) }
                .filter { !$0.keys.isEmpty }
            loadedVariablesScope = targetScope
            variablesLoaded = true
            variablesFailed = false
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            variablesFailed = true
        }
    }

    /// 变量目录加载失败后的重试。
    func retryVariables() async {
        variablesLoaded = false
        variablesFailed = false
        loadedVariablesScope = nil
        await loadVariablesIfNeeded()
    }
}
