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

public enum PersistenceModelContainer {
    /// App 使用的 ModelContainer 配置(纯模型层,不含 sync 逻辑)。
    public static func makeContainer(inMemory: Bool = false) throws -> ModelContainer {
        let schema = Schema([CachedConversation.self, CachedMessage.self, CachedCharacter.self, CursorStore.self])
        let configuration = ModelConfiguration(schema: schema, isStoredInMemoryOnly: inMemory)
        return try ModelContainer(for: schema, configurations: [configuration])
    }
}
