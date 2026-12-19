import Foundation
import SwiftData

/// 会话本地缓存。字段对齐 openapi.json `ConversationResponse`(保持精简)。
@Model
public final class CachedConversation {
    @Attribute(.unique) public var id: String
    public var characterId: String
    public var userProfileId: String
    public var userProfileName: String
    public var title: String?
    public var status: String
    public var messageCount: Int
    public var lastMessageContent: String?
    public var modelPresetId: String?
    public var presetName: String?
    public var model: String?
    public var provider: String?
    public var modelAvailable: Bool
    public var createdAt: Date
    public var updatedAt: Date

    public init(
        id: String,
        characterId: String,
        userProfileId: String,
        userProfileName: String,
        title: String? = nil,
        status: String,
        messageCount: Int,
        lastMessageContent: String? = nil,
        modelPresetId: String? = nil,
        presetName: String? = nil,
        model: String? = nil,
        provider: String? = nil,
        modelAvailable: Bool,
        createdAt: Date,
        updatedAt: Date
    ) {
        self.id = id
        self.characterId = characterId
        self.userProfileId = userProfileId
        self.userProfileName = userProfileName
        self.title = title
        self.status = status
        self.messageCount = messageCount
        self.lastMessageContent = lastMessageContent
        self.modelPresetId = modelPresetId
        self.presetName = presetName
        self.model = model
        self.provider = provider
        self.modelAvailable = modelAvailable
        self.createdAt = createdAt
        self.updatedAt = updatedAt
    }
}

/// 消息本地缓存。字段对齐 openapi.json `StoredMessageResponse`;
/// `parts` 拍平为 textContent(文本拼接),原始 metadata 以 JSON 字符串保存。
@Model
public final class CachedMessage {
    @Attribute(.unique) public var id: String
    public var conversationId: String
    public var parentId: String?
    public var role: String
    public var status: String
    public var formatVersion: Int
    public var textContent: String
    public var metadataJSON: String?
    public var responseJSON: String? = nil
    public var createdAt: Date
    public var updatedAt: Date

    public init(
        id: String,
        conversationId: String,
        parentId: String? = nil,
        role: String,
        status: String,
        formatVersion: Int,
        textContent: String,
        metadataJSON: String? = nil,
        createdAt: Date,
        updatedAt: Date
    ) {
        self.id = id
        self.conversationId = conversationId
        self.parentId = parentId
        self.role = role
        self.status = status
        self.formatVersion = formatVersion
        self.textContent = textContent
        self.metadataJSON = metadataJSON
        self.createdAt = createdAt
        self.updatedAt = updatedAt
    }
}

/// 分页游标存储:按列表类型(如 "conversations"、"messages:<conversationId>")
/// 存 next_cursor。同步逻辑留给后续迭代,这里只是纯模型层。
@Model
public final class CursorStore {
    @Attribute(.unique) public var listKey: String
    public var nextCursor: String?
    public var updatedAt: Date

    public init(listKey: String, nextCursor: String? = nil, updatedAt: Date = .now) {
        self.listKey = listKey
        self.nextCursor = nextCursor
        self.updatedAt = updatedAt
    }
}

/// 角色本地缓存。字段对齐 openapi.json `CharacterResponse`(保持精简:
/// 只留列表/会话页渲染所需,name / avatar / 记忆开关 / 日记开关 / 相识日期)。
@Model
public final class CachedCharacter {
    @Attribute(.unique) public var id: String
    public var name: String
    public var avatarUrl: String?
    public var isDefault: Bool
    public var memoryEnabled: Bool
    /// 二期 A1 新增;带默认值,走 SwiftData 轻量迁移。
    public var diaryEnabled: Bool = true
    public var createdAt: Date
    public var updatedAt: Date

    public init(
        id: String,
        name: String,
        avatarUrl: String? = nil,
        isDefault: Bool,
        memoryEnabled: Bool,
        diaryEnabled: Bool = true,
        createdAt: Date,
        updatedAt: Date
    ) {
        self.id = id
        self.name = name
        self.avatarUrl = avatarUrl
        self.isDefault = isDefault
        self.memoryEnabled = memoryEnabled
        self.diaryEnabled = diaryEnabled
        self.createdAt = createdAt
        self.updatedAt = updatedAt
    }
}

/// 未完成聊天 run 的可恢复请求意图。
///
/// 图片仅以已上传后的 `partsJSON` 中媒体资产 ID 形式保存，绝不写入相册原始字节。
/// 记录按账号、会话和用户消息归属查询；`id` 使用三者复合键，便于同一请求更新状态。
@Model
public final class PendingRun {
    /// owner + conversation + user message 的复合稳定键；幂等键单独保存，
    /// 避免不同账号恰好生成相同 key 时互相覆盖。
    @Attribute(.unique) public var id: String
    public var ownerUserId: String
    public var conversationId: String
    public var userMessageId: String
    public var assistantMessageId: String
    public var idempotencyKey: String
    public var parentId: String?
    public var partsJSON: String
    public var state: String
    public var failureReason: String?
    public var progressJSON: String? = nil
    public var createdAt: Date
    public var updatedAt: Date

    public init(
        id: String,
        ownerUserId: String,
        conversationId: String,
        userMessageId: String,
        assistantMessageId: String,
        idempotencyKey: String,
        parentId: String? = nil,
        partsJSON: String,
        state: String,
        failureReason: String? = nil,
        createdAt: Date,
        updatedAt: Date
    ) {
        self.id = id
        self.ownerUserId = ownerUserId
        self.conversationId = conversationId
        self.userMessageId = userMessageId
        self.assistantMessageId = assistantMessageId
        self.idempotencyKey = idempotencyKey
        self.parentId = parentId
        self.partsJSON = partsJSON
        self.state = state
        self.failureReason = failureReason
        self.createdAt = createdAt
        self.updatedAt = updatedAt
    }
}

/// 每个服务器、账号、动态和身份的评论草稿及未确认请求。
@Model
public final class CachedMomentCommentDraft {
    @Attribute(.unique) public var id: String
    public var payload: Data

    public init(id: String, payload: Data) {
        self.id = id
        self.payload = payload
    }
}

/// Manual social generation intent, saved before submitting a paid task.
@Model
public final class CachedSocialGenerationIntent {
    @Attribute(.unique) public var id: String
    public var scopeKey: String
    public var payload: Data

    public init(id: String, scopeKey: String, payload: Data) {
        self.id = id
        self.scopeKey = scopeKey
        self.payload = payload
    }
}

/// 每个服务器、账号与会话的聊天输入草稿。
@Model
public final class CachedChatDraft {
    @Attribute(.unique) public var id: String
    public var serverKey: String
    public var ownerUserId: String
    public var conversationId: String
    public var text: String
    public var updatedAt: Date

    public init(
        id: String,
        serverKey: String,
        ownerUserId: String,
        conversationId: String,
        text: String,
        updatedAt: Date = .now
    ) {
        self.id = id
        self.serverKey = serverKey
        self.ownerUserId = ownerUserId
        self.conversationId = conversationId
        self.text = text
        self.updatedAt = updatedAt
    }
}

public enum PersistenceModelContainer {
    /// App 使用的 ModelContainer 配置(纯模型层,不含 sync 逻辑)。
    public static func makeContainer(inMemory: Bool = false, namespace: String? = nil) throws -> ModelContainer {
        let schema = Schema([
            CachedConversation.self,
            CachedMessage.self,
            CachedCharacter.self,
            CursorStore.self,
            PendingRun.self,
            CachedMomentCommentDraft.self,
            CachedSocialGenerationIntent.self,
            CachedChatDraft.self,
        ])
        let configuration = ModelConfiguration(namespace, schema: schema, isStoredInMemoryOnly: inMemory)
        return try ModelContainer(for: schema, configurations: [configuration])
    }
}
