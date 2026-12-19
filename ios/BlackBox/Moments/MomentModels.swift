import Foundation
import Networking

/// 一条评论(interaction_type = "comment"):用户评论(带身份归因)或 TA 的回复。
struct MomentComment: Identifiable, Equatable {
    let id: String
    /// TA 的回复(actor_type = "ai");用户评论为 false。
    let isFromCharacter: Bool
    let content: String
    let createdAt: Date
    /// 评论者身份名(后端归因;仅多身份 UI 显示)。
    let profileUsername: String?
    let replyTaskId: String?

    init(_ interaction: Components.Schemas.MomentInteractionResponse) {
        id = interaction.id
        isFromCharacter = interaction.actorType == "ai"
        content = interaction.content ?? ""
        createdAt = interaction.createdAt
        profileUsername = interaction.userProfileUsername
        replyTaskId = interaction.replyTaskId
    }
}

/// 动态作者类型（由后端 trigger_type 派生，零迁移双向动态）。
enum MomentAuthorType: String, Equatable {
    case user
    case character
}

/// 动态附图项（保留 display_order 顺序）。
struct MomentMediaItem: Identifiable, Equatable {
    let id: String
    let mediaAssetId: String
    let displayOrder: Int

    init(_ response: Components.Schemas.MomentMediaResponse) {
        id = response.id
        mediaAssetId = response.mediaAssetId
        displayOrder = Int(response.displayOrder)
    }

    init(id: String, mediaAssetId: String, displayOrder: Int) {
        self.id = id
        self.mediaAssetId = mediaAssetId
        self.displayOrder = displayOrder
    }
}

/// 动态附图上传数量校验。
enum MomentMediaValidation {
    static let maxCount = 9
}

/// 动态卡片(feed 渲染单元):评论区只留 comment 类互动,点赞计数走
/// like_count / user_liked 汇总字段(内嵌 interactions 里的 like 记录不渲染)。
struct MomentCard: Identifiable, Equatable {
    let id: String
    let characterId: String
    let authorType: MomentAuthorType
    let content: String
    let publishedAt: Date
    let media: [MomentMediaItem]
    var likeCount: Int
    var commentCount: Int
    var userLiked: Bool
    var comments: [MomentComment]
    var memorySyncStatus: String
    var memorySyncError: String?

    init(_ response: Components.Schemas.MomentResponse) {
        id = response.id
        characterId = response.characterId
        authorType = response.authorType == "user" ? .user : .character
        content = response.content
        publishedAt = response.publishedAt
        media = response.media
            .sorted { $0.displayOrder < $1.displayOrder }
            .map(MomentMediaItem.init)
        likeCount = Int(response.likeCount)
        commentCount = Int(response.commentCount)
        userLiked = response.userLiked
        memorySyncStatus = response.memorySyncStatus
        memorySyncError = response.memorySyncError
        comments = response.interactions
            .filter { $0.interactionType == "comment" }
            .sorted { $0.createdAt < $1.createdAt }
            .map(MomentComment.init)
    }

    /// Preview / 测试用。
    init(
        id: String,
        characterId: String,
        authorType: MomentAuthorType = .character,
        content: String,
        publishedAt: Date = .now,
        media: [MomentMediaItem] = [],
        likeCount: Int = 0,
        commentCount: Int = 0,
        userLiked: Bool = false,
        comments: [MomentComment] = [],
        memorySyncStatus: String = "unconfirmed",
        memorySyncError: String? = nil
    ) {
        self.id = id
        self.characterId = characterId
        self.authorType = authorType
        self.content = content
        self.publishedAt = publishedAt
        self.media = media
        self.likeCount = likeCount
        self.commentCount = commentCount
        self.userLiked = userLiked
        self.comments = comments
        self.memorySyncStatus = memorySyncStatus
        self.memorySyncError = memorySyncError
    }
}

/// 朋友圈式相对时间:刚刚 / N分钟前 / N小时前 / 昨天 / M月d日 / yyyy年M月d日。
/// 未来时间(服务端/本地时钟漂移)宽容显示"刚刚"。
enum MomentTimeText {
    static func string(for date: Date, now: Date = .now, calendar: Calendar = .current) -> String {
        let seconds = now.timeIntervalSince(date)
        if seconds < 60 { return "刚刚" }
        if seconds < 3600 { return "\(Int(seconds / 60))分钟前" }
        if calendar.isDate(date, equalTo: now, toGranularity: .day) {
            return "\(Int(seconds / 3600))小时前"
        }
        if let yesterday = calendar.date(byAdding: .day, value: -1, to: now),
           calendar.isDate(date, inSameDayAs: yesterday) {
            return "昨天"
        }
        let year = calendar.component(.year, from: date)
        let month = calendar.component(.month, from: date)
        let day = calendar.component(.day, from: date)
        if year == calendar.component(.year, from: now) {
            return "\(month)月\(day)日"
        }
        return "\(year)年\(month)月\(day)日"
    }
}

/// 评论输入校验(与后端 validate_comment_content 对齐的前端闸门:
/// 非空白 + 长度上限,超限直接禁发,不浪费一次 422)。
enum MomentCommentValidation {
    static let maxLength = 2000

    static func isSubmittable(_ text: String) -> Bool {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        return !trimmed.isEmpty && trimmed.count <= maxLength
    }
}

/// 动态 Tab 红点(轻量已读标记):本地记「上次看过动态的时间」,
/// 与 feed 最新一条的 published_at 比较;按 user id 隔离,换账号不串。
enum MomentsReadMarker {
    static func storageKey(userId: String) -> String {
        "bb.moments.lastSeen.\(userId)"
    }

    /// 有没有新动态:从未看过(首次)且有动态 → 有新;最新发布时间晚于
    /// 上次已读 → 有新;没有动态 → 无。
    static func hasNew(lastSeen: Date?, newestPublished: Date?) -> Bool {
        guard let newestPublished else { return false }
        guard let lastSeen else { return true }
        return newestPublished > lastSeen
    }

    static func lastSeen(userId: String, defaults: UserDefaults = .standard) -> Date? {
        defaults.object(forKey: storageKey(userId: userId)) as? Date
    }

    static func markSeen(userId: String, at date: Date = .now, defaults: UserDefaults = .standard) {
        defaults.set(date, forKey: storageKey(userId: userId))
    }
}
