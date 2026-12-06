import Foundation
import Networking

/// A4 模板摘要(列表行 / 切换器行 / 伙伴页"人格模板"行共用)。
struct PromptTemplateSummary: Identifiable, Equatable, Hashable {
    let id: String
    let name: String
    let scope: String
    let isDefault: Bool
    /// 绑定伙伴数(直绑 + 经方案);列表行"X 个伙伴在用"与删除前置提示用。
    let boundCharacterCount: Int

    init(_ response: Components.Schemas.PromptTemplateResponse) {
        id = response.id
        name = response.name
        scope = response.scope
        isDefault = response.isDefault
        boundCharacterCount = Int(response.boundCharacterCount)
    }

    /// 详情响应(契约 allOf = 模板字段 + blocks;生成代码拆成 value1/value2)。
    init(_ detail: Components.Schemas.PromptTemplateDetailResponse) {
        self.init(detail.value1)
    }

    /// Preview / 测试用。
    init(
        id: String,
        name: String,
        scope: String = "chat",
        isDefault: Bool = false,
        boundCharacterCount: Int = 0
    ) {
        self.id = id
        self.name = name
        self.scope = scope
        self.isDefault = isDefault
        self.boundCharacterCount = boundCharacterCount
    }
}

/// A4 块摘要(编辑器行 + 聊天页 prompt 查看区共用)。
struct PromptBlockSummary: Identifiable, Equatable {
    let id: String
    var title: String
    var content: String
    var role: String
    var enabled: Bool
    var orderNo: Int

    init(_ response: Components.Schemas.PromptBlockResponse) {
        id = response.id
        title = response.title
        content = response.content
        role = response.role
        enabled = response.enabled
        orderNo = Int(response.orderNo)
    }

    /// Preview / 测试用。
    init(
        id: String,
        title: String,
        content: String,
        role: String = "system",
        enabled: Bool = true,
        orderNo: Int = 0
    ) {
        self.id = id
        self.title = title
        self.content = content
        self.role = role
        self.enabled = enabled
        self.orderNo = orderNo
    }

    /// 行内摘要:换行压成空格后截断(列表只给一眼概览,全文进编辑/预览)。
    var contentExcerpt: String {
        let singleLine = content
            .components(separatedBy: .newlines)
            .map { $0.trimmingCharacters(in: .whitespaces) }
            .filter { !$0.isEmpty }
            .joined(separator: " ")
        return String(singleLine.prefix(80))
    }
}

/// render-preview 的单个渲染块(只读预览用;变量已代换)。
struct RenderedPreviewBlock: Identifiable, Equatable {
    let id: String
    let title: String
    let role: String
    let content: String

    init(_ block: Components.Schemas.RenderPreviewBlock) {
        id = block.blockId
        title = block.title
        role = block.role
        content = block.content
    }

    /// Preview / 测试用。
    init(id: String, title: String, role: String, content: String) {
        self.id = id
        self.title = title
        self.role = role
        self.content = content
    }
}

/// render-preview 结果:渲染块 + 总字符数 + token 启发估算(可能不可用)。
struct RenderedPromptPreview: Equatable {
    let blocks: [RenderedPreviewBlock]
    let totalChars: Int
    /// chars/4 确定性启发估算,仅在有可用 model preset 上下文时非 nil(契约 §12)。
    let tokenEstimate: Int?

    init(_ response: Components.Schemas.RenderPreviewResponse) {
        blocks = response.renderedBlocks.map(RenderedPreviewBlock.init)
        totalChars = Int(response.totalChars)
        tokenEstimate = response.tokenEstimateAvailable ? response.totalTokenEstimate.map { Int($0) } : nil
    }
}

/// 变量目录中的一组（按命名空间分组，段落编辑器「插入变量」用）。
struct PromptVariableGroup: Identifiable, Equatable {
    let namespace: String
    let keys: [String]

    var id: String { namespace }

    init(_ namespace: Components.Schemas.PromptVariableNamespaceContract, scope: String? = nil) {
        self.namespace = namespace.namespace
        let filtered = namespace.variables.filter { variable in
            guard let scope, !scope.isEmpty, !variable.scopes.isEmpty else { return true }
            return variable.scopes.contains(scope)
        }
        keys = filtered.map(\.fullKey).sorted()
    }

    /// Preview / 测试用。
    init(namespace: String, keys: [String]) {
        self.namespace = namespace
        self.keys = keys
    }
}

/// A4 纯逻辑（单测覆盖，见 BlackBoxTests/PromptTemplateLogicTests）。
enum PromptTemplateLogic {
    /// scope 展示名（契约取值 chat / diary / moment）。
    static func scopeDisplayName(_ scope: String) -> String {
        switch scope {
        case "chat": "聊天"
        case "diary": "日记"
        case "moment": "动态"
        default: scope
        }
    }

    /// 段落生效方式展示名（替换原 Prompt Engineering 术语「系统 / 用户 / 助手」）。
    static func roleDisplayName(_ role: String) -> String {
        switch role {
        case "system": "背景设定"
        case "user": "模拟我说"
        case "assistant": "模拟 TA 说"
        default: role
        }
    }

    /// 变量命名空间中文展示名（未知命名空间保留原值）。
    static func namespaceDisplayName(_ namespace: String) -> String {
        switch namespace {
        case "system": "基础信息"
        case "character": "伙伴信息"
        case "user": "我的信息"
        case "time": "时间"
        case "memory": "记忆"
        case "chat": "对话内容"
        case "social": "动态与日记"
        case "diary": "日记"
        case "moment": "动态"
        case "calendar": "日历与纪念日"
        case "api": "模型信息"
        default: namespace
        }
    }

    /// 常见变量中文展示名（插入时仍写入真实 `{{fullKey}}` 占位符，未知 key 优雅回退原文）。
    static func variableDisplayName(_ fullKey: String) -> String {
        switch fullKey {
        case "system.date": "当前日期"
        case "system.time": "当前时间"
        case "system.timezone": "当前时区"
        case "system.character_name", "character.name": "伙伴名字"
        case "character.persona": "伙伴设定"
        case "user.username": "我的称呼"
        case "user.persona": "我的自我介绍"
        case "user.signature": "我的个性签名"
        case "user.birthday": "我的生日"
        case "memory.structured_hits": "相关记忆"
        case "memory.chat_hits": "对话记忆"
        case "chat.recent_messages": "最近对话"
        case "chat.current_input": "最新消息"
        case "chat.recent_summary": "近期对话摘要"
        case "calendar.today_anniversaries": "今天的纪念日"
        case "calendar.upcoming_anniversaries": "即将到来的纪念日"
        case "api.model": "当前模型"
        case "api.provider": "模型服务商"
        default: fullKey
        }
    }

    /// 角色当前生效的 chat 模板 id:直绑 `prompt_template_id` 优先;
    /// 未直绑 = 跟随默认模板(一期创建的角色两字段都为空,服务端回落默认)。
    /// 模板已被删(列表里找不到直绑 id)时同样回落默认,都不存在则 nil。
    static func currentTemplateID(
        promptTemplateID: String?,
        templates: [PromptTemplateSummary]
    ) -> String? {
        if let promptTemplateID, templates.contains(where: { $0.id == promptTemplateID }) {
            return promptTemplateID
        }
        return templates.first(where: \.isDefault)?.id
    }

    /// 排序 onMove 后的新 id 顺序(reorder 提交体 = 全量按新顺序,契约 §12)。
    static func movedBlockIDs(ids: [String], from source: IndexSet, to destination: Int) -> [String] {
        var copy = ids
        copy.move(fromOffsets: source, toOffset: destination)
        return copy
    }

    /// 变量占位文本(契约渲染语法 `{{namespace.key}}`,可带参数)。
    static func variablePlaceholder(fullKey: String) -> String {
        "{{\(fullKey)}}"
    }
}
