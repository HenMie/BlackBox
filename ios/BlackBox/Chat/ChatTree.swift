import Foundation
import Networking

/// 聊天页消息视图模型(从 StoredMessageResponse / 本地乐观消息 / 缓存三路归一)。
struct ChatMessage: Identifiable, Equatable, Sendable {
    enum Role: String, Sendable {
        case user
        case assistant
    }

    enum Status: String, Sendable {
        /// 本地乐观气泡:请求在飞。
        case sending
        /// 发送失败(可重试)。
        case failed
        /// TA 回复生成中(流式)。
        case running
        case complete
        case error
        case incomplete
        case cancelled
        case unknown

        static func fromServer(_ value: String) -> Status {
            Status(rawValue: value) ?? .unknown
        }
    }

    struct ImageRef: Equatable, Sendable {
        let url: String
        let mediaId: String?
    }

    let id: String
    let parentId: String?
    let role: Role
    var text: String
    /// 思考/推理过程（来自 reasoning part 或流式 thinking_chunk；默认折叠展示）。
    var reasoning: String?
    var images: [ImageRef]
    /// 贴纸消息的媒体引用(data-sticker part;渲染小图,与图片消息区分)。
    var stickerIds: [String]
    /// 乐观气泡里的本地图片(上传完成前展示用)。
    var localImageData: Data?
    let createdAt: Date
    var status: Status
    /// metadata.prompt_inspect 摘要(历史消息自带;本次会话的流式消息由 ChatStore 另存)。
    var promptInspect: PromptInspectSummary?
    var errorMessage: String?
    var promptTokens: Int?
    var completionTokens: Int?
    var usageStatus: String?
    var recallCount: Int?
    var bookmarked: Bool = false

    var isMine: Bool { role == .user }

    init(_ response: Components.Schemas.StoredMessageResponse) {
        id = response.id
        parentId = response.parentId
        role = response.role == "user" ? .user : .assistant
        text = response.textContent
        reasoning = response.reasoningContent
        images = response.imageReferences.map { ImageRef(url: $0.url, mediaId: $0.mediaId) }
        stickerIds = response.stickerMediaIds
        localImageData = nil
        createdAt = response.createdAt
        status = Status.fromServer(response.status)
        promptInspect = response.promptInspectSummary
        let metadata = response.metadata.value as? [String: Any]
        errorMessage = status == .unknown ? "这条消息的状态暂时无法显示"
            : (metadata?["stream_error"] as? [String: Any])?["message"] as? String
        let usage = metadata?["token_usage"] as? [String: Any]
        promptTokens = (usage?["prompt_tokens"] as? NSNumber)?.intValue
        completionTokens = (usage?["completion_tokens"] as? NSNumber)?.intValue
        usageStatus = metadata?["usage_status"] as? String
        recallCount = ((metadata?["memory_recall"] as? [String: Any])?["result_count"] as? NSNumber)?.intValue
        bookmarked = response.isBookmarked
    }

    init(cached: CachedMessageLike) {
        if let response = cached.response {
            self.init(response)
            return
        }
        self.init(
            localId: cached.id, parentId: cached.parentId,
            role: cached.role == "user" ? .user : .assistant,
            text: cached.text, status: Status.fromServer(cached.status), createdAt: cached.createdAt
        )
        errorMessage = status == .unknown ? "这条消息的状态暂时无法显示" : nil
    }

    /// 本地乐观消息(发送 / 流式占位)。
    init(
        localId: String,
        parentId: String?,
        role: Role,
        text: String,
        reasoning: String? = nil,
        localImageData: Data? = nil,
        stickerIds: [String] = [],
        status: Status,
        createdAt: Date = .now,
        bookmarked: Bool = false
    ) {
        id = localId
        self.parentId = parentId
        self.role = role
        self.text = text
        self.reasoning = reasoning
        images = []
        self.stickerIds = stickerIds
        self.localImageData = localImageData
        self.createdAt = createdAt
        self.status = status
        promptInspect = nil
        self.bookmarked = bookmarked
    }

    /// 重建线格式 parts(重开分支时复制我的消息用)。
    var wireParts: [Components.Schemas.MessagePart] {
        var parts: [Components.Schemas.MessagePart] = []
        for image in images {
            guard let mediaId = image.mediaId, let url = URL(string: image.url) else { continue }
            parts.append(.image(mediaId: mediaId, displayURL: url))
        }
        for mediaId in stickerIds { parts.append(.sticker(mediaId: mediaId)) }
        if !text.isEmpty { parts.append(.text(text)) }
        return parts
    }

    /// 仅修正文本时保留图片、贴纸及助手的思考过程 part。
    func inPlaceEditParts(newText: String) -> [Components.Schemas.MessagePart] {
        var parts: [Components.Schemas.MessagePart] = []
        if !isMine, let reasoning = reasoning?.trimmingCharacters(in: .whitespacesAndNewlines), !reasoning.isEmpty {
            parts.append(.reasoning(reasoning))
        }
        for image in images {
            guard let mediaId = image.mediaId, let url = URL(string: image.url) else { continue }
            parts.append(.image(mediaId: mediaId, displayURL: url))
        }
        for mediaId in stickerIds { parts.append(.sticker(mediaId: mediaId)) }
        if !newText.isEmpty { parts.append(.text(newText)) }
        return parts
    }
}

/// 缓存消息的鸭子类型(避免 ChatTree 依赖 SwiftData 模型)。
struct CachedMessageLike: Equatable, Sendable {
    let id: String
    let parentId: String?
    let role: String
    let text: String
    let createdAt: Date
    var status = "complete"
    var response: Components.Schemas.StoredMessageResponse?
}

/// 消息树 / 分支装配(F7)。纯函数,便于核对语义:
/// - 活跃路径 = 从根到分支头的一条链;每个节点若其父下还有兄弟,即一个分支组。
/// - 分支选择按"锚点"(父消息 id,根为固定哨兵)记住,静默切换后重建整条下游路径。
enum ChatTree {
    /// 分支锚点 key:某节点的兄弟组以其 parentId 标识;根层用哨兵。
    static func anchorKey(forParentId parentId: String?) -> String {
        parentId ?? "__root__"
    }

    /// 某消息的兄弟组(含自己,按 createdAt 升序);数量 >1 时 UI 显示 ‹ i/n ›。
    static func siblings(of message: ChatMessage, in messages: [ChatMessage]) -> [ChatMessage] {
        let anchor = anchorKey(forParentId: message.parentId)
        return messages
            .filter { anchorKey(forParentId: $0.parentId) == anchor }
            .sorted { ($0.createdAt, $0.id) < ($1.createdAt, $1.id) }
    }

    /// 计算活跃路径:自顶向下,每层优先取记住的分支选择,
    /// 其次取通向 headId 的节点,最后取最新兄弟。
    static func activePath(
        messages: [ChatMessage],
        headId: String?,
        choices: [String: String]
    ) -> [ChatMessage] {
        let byId = Dictionary(messages.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        var children: [String: [ChatMessage]] = [:]
        for message in messages.sorted(by: { ($0.createdAt, $0.id) < ($1.createdAt, $1.id) }) {
            children[anchorKey(forParentId: message.parentId), default: []].append(message)
        }
        // head 及其祖先集合:初始路径沿 head 走;防环避免损坏的 parentId 死循环。
        var onHeadPath: Set<String> = []
        var cursor = headId
        while let id = cursor, let node = byId[id], onHeadPath.insert(id).inserted {
            cursor = node.parentId
        }
        var visited: Set<String> = []
        var path: [ChatMessage] = []
        // The oldest row in a desc history window can have an unloaded parent.
        // It still forms a visible root of this window.
        var candidates = messages.filter { message in
            guard let parentId = message.parentId else { return true }
            return byId[parentId] == nil
        }
            .sorted { ($0.createdAt, $0.id) < ($1.createdAt, $1.id) }
        while !candidates.isEmpty {
            let chosen = candidates.first(where: { choices[anchorKey(forParentId: $0.parentId)] == $0.id })
                ?? candidates.first(where: { onHeadPath.contains($0.id) })
                ?? candidates[candidates.count - 1]
            guard visited.insert(chosen.id).inserted else { break }
            path.append(chosen)
            candidates = (children[anchorKey(forParentId: chosen.id)] ?? [])
                .filter { !visited.contains($0.id) }
        }
        return path
    }
}


extension ChatMessage.ImageRef {
    /// 贴纸引用:URL 用相对路径(渲染层只解析出 media id;无需 base)。
    static func sticker(mediaId: String) -> ChatMessage.ImageRef {
        ChatMessage.ImageRef(url: "/api/v1/media/\(mediaId)", mediaId: mediaId)
    }
}
