import SwiftUI
import CoreText
import UIKit
import DesignSystem
import Networking

enum MomentCardTextMetrics {
    static let baseLineSpacing: CGFloat = 3

    static func lineSpacing(for dynamicTypeSize: DynamicTypeSize) -> CGFloat {
        let traits = UITraitCollection(preferredContentSizeCategory: UIContentSizeCategory(dynamicTypeSize))
        return UIFontMetrics(forTextStyle: .body).scaledValue(for: baseLineSpacing, compatibleWith: traits)
    }

    static func paragraphStyle(for dynamicTypeSize: DynamicTypeSize) -> NSParagraphStyle {
        let style = NSMutableParagraphStyle()
        style.lineSpacing = lineSpacing(for: dynamicTypeSize)
        style.lineBreakMode = .byWordWrapping
        return style
    }

    static func exceedsLineLimit(
        _ text: String,
        maxLines: Int,
        width: CGFloat,
        dynamicTypeSize: DynamicTypeSize
    ) -> Bool {
        guard width > 0, maxLines > 0, !text.isEmpty else { return false }
        let traits = UITraitCollection(preferredContentSizeCategory: UIContentSizeCategory(dynamicTypeSize))
        let font = UIFont.preferredFont(forTextStyle: .body, compatibleWith: traits)
        let style = paragraphStyle(for: dynamicTypeSize)
        let attributed = NSAttributedString(
            string: text,
            attributes: [.font: font, .paragraphStyle: style]
        )
        let framesetter = CTFramesetterCreateWithAttributedString(attributed)
        let path = CGPath(rect: CGRect(x: 0, y: 0, width: width, height: 100_000), transform: nil)
        let frame = CTFramesetterCreateFrame(framesetter, CFRange(location: 0, length: 0), path, nil)
        let lines = CTFrameGetLines(frame) as NSArray
        return lines.count > maxLines
    }
}

/// 动态卡片(朋友圈式):伙伴头像+名字 / 正文 / 相对时间 / 点赞+评论行;
/// 点「评论」在卡片内展开评论区(用户评论 + TA 的回复)与行内输入,
/// 不做详情页、少一层导航。评论归因身份小标按 showsIdentityUI 门禁
/// (单身份用户零噪音)。
struct MomentCardView: View {
    let card: MomentCard
    /// 伙伴资料(混合流经 store 名册解析;nil 防御降级"伙伴")。
    let character: CharacterSummary?
    let showsIdentityUI: Bool
    var userDisplayName: String = "我"
    var userAvatarUrl: String? = nil
    var isLiking = false
    let onLike: () async -> Void
    var draftStore: MomentCommentDraftStore?
    var replyTasks: [String: Components.Schemas.SocialGenerationTask] = [:]
    var replyErrors: [String: String] = [:]
    var retryingReplyIds: Set<String> = []
    var onRetryReply: (String) async -> Void = { _ in }
    var onRefreshReply: () -> Void = {}
    var memoryError: String?
    var isSyncingMemory = false
    var onRetryMemory: () async -> Void = {}
    var onRefreshMemory: () -> Void = {}
    var onOpenCharacter: (() -> Void)? = nil
    var onDeleteMoment: (() async -> Void)? = nil
    var onDeleteComment: ((String) async -> Void)? = nil
    var onTapMedia: ((ChatMessage.ImageRef) -> Void)? = nil

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(AvatarImageStore.self) private var avatarImages
    @State private var showComposer = false
    @State private var showAllComments = false
    @State private var contentExpanded = false
    @State private var contentWidth: CGFloat = 0
    @State private var likeFeedbackCount = 0
    @State private var showDeleteMomentConfirm = false
    @State private var deletingCommentId: String?
    @FocusState private var draftFocused: Bool

    private var hasPendingDraftOrError: Bool {
        guard let draftStore else { return false }
        return !draftStore.pending.isEmpty || draftStore.storageError != nil
    }

    private var shouldShowCommentSection: Bool {
        !card.comments.isEmpty || showComposer || hasPendingDraftOrError
    }

    private var shouldShowComposer: Bool {
        showComposer || hasPendingDraftOrError
    }

    /// 按标准正文字号判断是否属于长动态：放大系统无障碍字号时不应把短动态强行折起裁切。
    private var isCollapsible: Bool {
        MomentCardTextMetrics.exceedsLineLimit(
            card.content,
            maxLines: 6,
            width: contentWidth,
            dynamicTypeSize: .large
        )
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            header
            if !contentExpanded && isCollapsible {
                contentText
                    .lineLimit(6)
                    .fixedSize(horizontal: false, vertical: true)
            } else {
                contentText
                    .lineLimit(nil)
                    .fixedSize(horizontal: false, vertical: true)
            }
            if contentExpanded || isCollapsible {
                Button {
                    contentExpanded.toggle()
                } label: {
                    Label(contentExpanded ? "收起全文" : "展开全文", systemImage: contentExpanded ? "chevron.up" : "chevron.down")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbAccent)
                        .fixedSize(horizontal: false, vertical: true)
                        .frame(minHeight: 44)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityValue(contentExpanded ? "已展开" : "已收起")
            }
            if !card.media.isEmpty {
                mediaGrid
            }
            Text(MomentTimeText.string(for: card.publishedAt))
                .font(.bbCaption)
                .monospacedDigit()
                .foregroundStyle(Color.bbSubtext)
                .fixedSize(horizontal: false, vertical: true)
            actionBar
            if shouldShowMemoryStatus {
                memoryStatus
            }
            if shouldShowCommentSection {
                commentSection
                    .transition(reduceMotion ? .opacity : .opacity.combined(with: .move(edge: .top)))
            }
        }
        .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { contentWidth = $0 }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .bbCardSurface(cornerRadius: 16)
        .animation(reduceMotion ? nil : .easeOut(duration: 0.18), value: shouldShowComposer)
        .animation(reduceMotion ? nil : .easeOut(duration: 0.18), value: showAllComments)
        .sensoryFeedback(.impact(flexibility: .soft), trigger: likeFeedbackCount)
        .alert("删除这条动态？", isPresented: $showDeleteMomentConfirm) {
            Button("删除", role: .destructive) {
                if let onDeleteMoment {
                    Task { await onDeleteMoment() }
                }
            }
            Button("取消", role: .cancel) {}
        } message: {
            Text("删除后，这张动态和它的评论都会一并移除")
        }
        .alert("删除这条评论？", isPresented: Binding(
            get: { deletingCommentId != nil },
            set: { if !$0 { deletingCommentId = nil } }
        )) {
            Button("删除", role: .destructive) {
                if let commentId = deletingCommentId, let onDeleteComment {
                    deletingCommentId = nil
                    Task { await onDeleteComment(commentId) }
                }
            }
            Button("取消", role: .cancel) { deletingCommentId = nil }
        }
    }

    // MARK: - 头部

    private var contentText: some View {
        Text(card.content)
            .bbMessageTextStyle()
            .foregroundStyle(Color.bbInk)
            .multilineTextAlignment(.leading)
            .frame(maxWidth: .infinity, alignment: .leading)
            .textSelection(.enabled)
    }

    @ViewBuilder
    private var header: some View {
        HStack(alignment: .center, spacing: 8) {
            if card.authorType == .user {
                userHeaderContent
                    .accessibilityElement(children: .combine)
            } else if let onOpenCharacter {
                Button(action: onOpenCharacter) {
                    headerContent
                        .frame(minHeight: 44)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityElement(children: .combine)
                .accessibilityHint("查看伙伴主页")
            } else {
                headerContent
                    .accessibilityElement(children: .combine)
            }
            Spacer(minLength: 0)
            if card.authorType == .user, onDeleteMoment != nil {
                Menu {
                    Button(role: .destructive) {
                        showDeleteMomentConfirm = true
                    } label: {
                        Label("删除动态", systemImage: "trash")
                    }
                } label: {
                    Image(systemName: "ellipsis")
                        .font(.body)
                        .foregroundStyle(Color.bbSubtext)
                        .frame(width: 44, height: 44)
                        .contentShape(Rectangle())
                }
                .accessibilityLabel("更多动态操作")
            }
        }
    }

    private var userHeaderContent: some View {
        HStack(alignment: .center, spacing: 10) {
            CharacterAvatarView(
                name: userDisplayName,
                avatarUrl: userAvatarUrl,
                size: 40
            )
            .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 2) {
                Text(userDisplayName)
                    .font(.bbListTitle)
                    .foregroundStyle(Color.bbInk)
                    .fixedSize(horizontal: false, vertical: true)
                Text("分享给 \(character?.name ?? "伙伴")")
                    .font(.caption2)
                    .foregroundStyle(Color.bbSubtext)
                    .padding(.horizontal, 6)
                    .padding(.vertical, 2)
                    .background(Color.bbSeparator.opacity(0.45), in: Capsule())
            }
        }
    }

    private var headerContent: some View {
        HStack(alignment: .center, spacing: 10) {
            CharacterAvatarView(
                name: character?.name ?? "伙伴",
                avatarUrl: character?.avatarUrl,
                size: 40
            )
            .accessibilityHidden(true)
            Text(character?.name ?? "伙伴")
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    // MARK: - 附图网格

    @ViewBuilder
    private var mediaGrid: some View {
        if card.media.count == 1, let single = card.media.first {
            momentImageTile(single, isSingle: true)
                .frame(maxWidth: 260, alignment: .leading)
        } else {
            let columnCount = (card.media.count == 2 || card.media.count == 4) ? 2 : 3
            let columns = Array(repeating: GridItem(.flexible(), spacing: 6), count: columnCount)
            LazyVGrid(columns: columns, spacing: 6) {
                ForEach(card.media) { item in
                    momentImageTile(item, isSingle: false)
                }
            }
        }
    }

    private func momentImageTile(_ item: MomentMediaItem, isSingle: Bool) -> some View {
        let loaded = avatarImages.image(forMediaId: item.mediaAssetId)
        let failed = avatarImages.failure(forMediaId: item.mediaAssetId) != nil
        let ref = ChatMessage.ImageRef(url: "/api/v1/media/\(item.mediaAssetId)", mediaId: item.mediaAssetId)
        return Button {
            if failed {
                avatarImages.retry(mediaId: item.mediaAssetId)
            } else {
                onTapMedia?(ref)
            }
        } label: {
            Group {
                if let loaded {
                    if isSingle {
                        Image(uiImage: loaded)
                            .resizable()
                            .scaledToFit()
                            .frame(maxWidth: 260, maxHeight: 280)
                    } else {
                        Image(uiImage: loaded)
                            .resizable()
                            .scaledToFill()
                            .frame(minWidth: 0, maxWidth: .infinity)
                            .aspectRatio(1, contentMode: .fill)
                    }
                } else if failed {
                    VStack(spacing: 4) {
                        Image(systemName: "photo.badge.exclamationmark")
                            .foregroundStyle(Color.bbSubtext)
                        Text("点击重试")
                            .font(.caption2)
                            .foregroundStyle(Color.bbSubtext)
                    }
                    .frame(maxWidth: .infinity)
                    .frame(minHeight: isSingle ? 160 : 88)
                    .aspectRatio(isSingle ? 4 / 3 : 1, contentMode: .fit)
                    .background(Color.bbSeparator.opacity(0.28))
                } else {
                    ZStack {
                        Color.bbSeparator.opacity(0.25)
                        ProgressView()
                            .controlSize(.small)
                    }
                    .frame(maxWidth: .infinity)
                    .frame(minHeight: isSingle ? 160 : 88)
                    .aspectRatio(isSingle ? 4 / 3 : 1, contentMode: .fit)
                }
            }
            .clipShape(ConcentricRectangle(corners: .concentric(minimum: 8), isUniform: true))
            .overlay {
                ConcentricRectangle(corners: .concentric(minimum: 8), isUniform: true)
                    .stroke(Color.bbSeparator, lineWidth: 0.5)
            }
        }
        .buttonStyle(.plain)
        .accessibilityLabel(failed ? "照片加载失败，点按重试" : "查看动态照片")
    }

    // MARK: - 互动行

    /// 正常已完成同步属于安静成功的后台管线，不在关系卡片上制造额外技术噪音；
    /// 进行中、已关闭、失败、待确认及重试路径保持显式可见。
    private var shouldShowMemoryStatus: Bool {
        if memoryError != nil || card.memorySyncError != nil { return true }
        if card.authorType == .user {
            return card.memorySyncStatus == "failed"
        }
        return card.memorySyncStatus != "completed"
    }

    private var memoryStatus: some View {
        HStack(alignment: .top, spacing: 8) {
            Label(memoryError ?? memoryLabel, systemImage: memorySymbol)
                .font(.bbCaption)
                .foregroundStyle(card.memorySyncStatus == "disabled" ? Color.bbInk : Color.bbSubtext)
                .fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: 0)
            if memoryError != nil {
                Button(action: onRefreshMemory) {
                    Image(systemName: "arrow.clockwise").frame(width: 44, height: 44)
                }
                .accessibilityLabel("刷新动态记忆状态")
            } else if character?.memoryEnabled == true && ["failed", "unconfirmed", "disabled"].contains(card.memorySyncStatus) {
                Button {
                    Task { await onRetryMemory() }
                } label: {
                    ZStack {
                        if isSyncingMemory { ProgressView() }
                        else { Image(systemName: "arrow.triangle.2.circlepath") }
                    }
                    .frame(width: 44, height: 44)
                }
                .disabled(isSyncingMemory)
                .accessibilityLabel("同步动态到记忆")
            }
        }
    }

    private var memoryLabel: String {
        if card.memorySyncStatus == "processing", card.memorySyncError != nil { return "记忆状态暂时无法确认" }
        switch card.memorySyncStatus {
        case "pending": return "等待同步到记忆"
        case "processing": return "记忆同步中"
        case "completed": return "已同步到记忆"
        case "failed": return "记忆同步失败"
        case "disabled": return character?.memoryEnabled == true ? "尚未同步到记忆" : "记忆已关闭"
        case "unconfirmed": return "历史记忆状态待确认"
        default: return "记忆状态无法识别"
        }
    }

    private var memorySymbol: String {
        if memoryError != nil || card.memorySyncError != nil { return "exclamationmark.circle" }
        switch card.memorySyncStatus {
        case "completed": return "checkmark.circle"
        case "pending", "processing": return "arrow.triangle.2.circlepath"
        case "disabled": return "pause.circle"
        default: return "exclamationmark.circle"
        }
    }

    private var actionBar: some View {
        HStack(spacing: 20) {
            Button {
                likeFeedbackCount += 1
                Task { await onLike() }
            } label: {
                HStack(spacing: 4) {
                    Image(systemName: card.userLiked ? "heart.fill" : "heart")
                    Text("\(card.likeCount)")
                        .monospacedDigit()
                }
                .font(.bbCaption)
                .foregroundStyle(card.userLiked ? Color.bbAccent : Color.bbSubtext)
                .frame(minWidth: 44, minHeight: 44)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .disabled(isLiking)
            .accessibilityValue(isLiking ? "正在更新" : "")
            .accessibilityLabel(card.userLiked ? "取消点赞，当前 \(card.likeCount) 个赞" : "点赞，当前 \(card.likeCount) 个赞")

            Button {
                showComposer.toggle()
                if showComposer {
                    draftFocused = true
                }
            } label: {
                HStack(spacing: 4) {
                    Image(systemName: showComposer ? "bubble.left.fill" : "bubble.left")
                    Text("\(card.commentCount)")
                        .monospacedDigit()
                }
                .font(.bbCaption)
                .foregroundStyle(showComposer ? Color.bbAccent : Color.bbSubtext)
                .frame(minWidth: 44, minHeight: 44)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel("评论，当前 \(card.commentCount) 条评论")
            .accessibilityValue(showComposer ? "评论输入框已展开" : "")

            Spacer()
        }
    }

    // MARK: - 评论区

    private var commentSection: some View {
        VStack(alignment: .leading, spacing: 10) {
            if card.comments.isEmpty {
                Text("还没有评论，说点什么吧")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .fixedSize(horizontal: false, vertical: true)
            } else {
                let hiddenCount = showAllComments ? 0 : max(0, card.comments.count - 2)
                let visibleComments = hiddenCount > 0 ? Array(card.comments.suffix(2)) : card.comments
                VStack(alignment: .leading, spacing: 8) {
                    if hiddenCount > 0 {
                        Button {
                            showAllComments = true
                        } label: {
                            Text("展开全部 \(card.comments.count) 条评论")
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbAccent)
                                .fixedSize(horizontal: false, vertical: true)
                                .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                                .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                    }
                    ForEach(visibleComments) { comment in
                        commentRow(comment)
                    }
                }
            }
            if shouldShowComposer {
                composer
            }
        }
        .padding(.vertical, 6)
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func commentRow(_ comment: MomentComment) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            HStack(spacing: 6) {
                if comment.isFromCharacter {
                    Text(character?.name ?? "TA")
                        .font(.bbCaption.weight(.semibold))
                        .foregroundStyle(Color.bbAccent)
                        .fixedSize(horizontal: false, vertical: true)
                } else {
                    Text("我")
                        .font(.bbCaption.weight(.semibold))
                        .foregroundStyle(Color.bbInk)
                        .fixedSize(horizontal: false, vertical: true)
                    // 身份归因小标:仅多身份用户可见,TA 回复时叫得对名字的语义来源。
                    if showsIdentityUI, let profile = comment.profileUsername {
                        Text(profile)
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                            .fixedSize(horizontal: false, vertical: true)
                            .padding(.horizontal, 5)
                            .padding(.vertical, 1)
                            .background(Color.bbSeparator.opacity(0.6), in: Capsule())
                    }
                }
                Spacer(minLength: 0)
            }
            Text(comment.content)
                .font(.bbMessage)
                .foregroundStyle(Color.bbInk)
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, alignment: .leading)
                .textSelection(.enabled)
            if let taskId = comment.replyTaskId {
                if replyErrors[taskId] != nil || replyTasks[taskId]?.status != .completed {
                    replyStatus(taskId)
                }
            }
        }
        .accessibilityElement(children: .contain)
        .contextMenu {
            if !comment.isFromCharacter, onDeleteComment != nil {
                Button(role: .destructive) {
                    deletingCommentId = comment.id
                } label: {
                    Label("删除评论", systemImage: "trash")
                }
            }
        }
    }

    private func replyStatus(_ id: String) -> some View {
        HStack(alignment: .top, spacing: 8) {
            Label(replyErrors[id] ?? replyLabel(id), systemImage: replyErrors[id] == nil ? "bubble.left" : "exclamationmark.triangle")
                .font(.bbCaption)
                .foregroundStyle(Color.bbSubtext)
                .fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: 0)
            if replyErrors[id] != nil {
                Button(action: onRefreshReply) {
                    Image(systemName: "arrow.clockwise").frame(width: 44, height: 44)
                }
                .accessibilityLabel("刷新回复状态")
            } else if replyTasks[id]?.status == .failed, replyTasks[id]?.retryable == true {
                Button {
                    Task { await onRetryReply(id) }
                } label: {
                    ZStack {
                        if retryingReplyIds.contains(id) { ProgressView() }
                        else { Image(systemName: "arrow.clockwise") }
                    }
                    .frame(width: 44, height: 44)
                }
                .disabled(retryingReplyIds.contains(id))
                .accessibilityLabel("重试 TA 的回复")
            }
        }
    }

    private func replyLabel(_ id: String) -> String {
        guard let task = replyTasks[id] else { return "正在查询回复状态" }
        switch task.status {
        case .queued: return "回复已排队"
        case .running: return "TA 正在回复"
        case .completed: return "TA 已回复"
        case .failed: return "回复失败"
        case .skipped: return "TA 这次没有回复"
        case .uncertain: return "回复状态暂未确认"
        }
    }

    @ViewBuilder
    private var composer: some View {
        if let draftStore {
            if let error = draftStore.storageError {
                HStack {
                    Label(error, systemImage: "exclamationmark.triangle").font(.bbCaption)
                    Button {
                        if draftStore.isLoaded { draftStore.persist() }
                        else { draftStore.load() }
                    } label: {
                        Image(systemName: "arrow.clockwise").frame(width: 44, height: 44)
                    }
                    .accessibilityLabel(draftStore.isLoaded ? "保存评论草稿" : "读取评论草稿")
                }
                .foregroundStyle(Color.bbDanger)
            }
            ForEach(draftStore.pending) { request in
                VStack(alignment: .leading, spacing: 4) {
                    Text(request.content)
                        .font(.bbMessage)
                        .fixedSize(horizontal: false, vertical: true)
                        .textSelection(.enabled)
                    HStack(alignment: .top) {
                        Text(draftStore.sendErrors[request.id] ?? "发送状态未确认")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                            .fixedSize(horizontal: false, vertical: true)
                        Spacer(minLength: 0)
                        Button {
                            Task { await draftStore.retry(request) }
                        } label: {
                            ZStack {
                                if draftStore.sendingIds.contains(request.id) { ProgressView() }
                                else { Image(systemName: "arrow.clockwise") }
                            }
                            .frame(width: 44, height: 44)
                        }
                        .disabled(draftStore.sendingIds.contains(request.id))
                        .accessibilityLabel("再试一次发送评论")
                    }
                }
            }
            draftComposer(draftStore)
        } else {
            Label("暂时无法发表评论，请稍后再试", systemImage: "exclamationmark.circle")
                .font(.bbCaption).foregroundStyle(Color.bbSubtext)
        }
    }

    private func draftComposer(_ draftStore: MomentCommentDraftStore) -> some View {
        let trimmedCount = draftStore.text.trimmingCharacters(in: .whitespacesAndNewlines).count
        let maxLength = MomentCommentValidation.maxLength
        return VStack(alignment: .leading, spacing: 4) {
            HStack(alignment: .bottom, spacing: 8) {
                TextField("说点什么…", text: Binding(get: { draftStore.text }, set: { draftStore.edit($0) }), axis: .vertical)
                    .accessibilityLabel("评论内容")
                    .font(.bbMessage)
                    .disabled(!draftStore.isLoaded)
                    .focused($draftFocused)
                    .lineLimit(1 ... 4)
                    .padding(.horizontal, 12)
                    .padding(.vertical, 8)
                    .background(
                        Color.bbBackground,
                        in: ConcentricRectangle(corners: .concentric(minimum: 10), isUniform: true)
                    )
                    .overlay {
                        ConcentricRectangle(corners: .concentric(minimum: 10), isUniform: true)
                            .stroke(trimmedCount > maxLength ? Color.bbDanger : Color.bbSeparator, lineWidth: 0.5)
                    }
                Button {
                    Task { await draftStore.send() }
                } label: {
                    ZStack {
                        if !draftStore.sendingIds.isEmpty { ProgressView().controlSize(.small) }
                        else { Image(systemName: "arrow.up.circle.fill").font(.title2) }
                    }
                    .frame(width: 44, height: 44)
                    .foregroundStyle(MomentCommentValidation.isSubmittable(draftStore.text) ? Color.bbAccent : Color.bbSubtext)
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .disabled(!draftStore.isLoaded || !draftStore.sendingIds.isEmpty || !MomentCommentValidation.isSubmittable(draftStore.text))
                .accessibilityLabel("发送评论")
            }
            if trimmedCount > 1800 {
                Text(
                    trimmedCount > maxLength
                        ? "评论字数已超出上限（\(trimmedCount)/\(maxLength)）"
                        : "还可以写 \(maxLength - trimmedCount) 字（\(trimmedCount)/\(maxLength)）"
                )
                .font(.bbCaption)
                .monospacedDigit()
                .foregroundStyle(trimmedCount > maxLength ? Color.bbDanger : Color.bbSubtext)
                .fixedSize(horizontal: false, vertical: true)
                .padding(.leading, 4)
            }
        }
    }

}

#Preview("浅色") {
    MomentCardView(
        card: MomentCard(
            id: "m1",
            characterId: "c1",
            content: "今天路过我们上次说到的那家小店，门口的猫还是蹲在老位置。",
            likeCount: 2,
            commentCount: 1,
            userLiked: true,
            comments: []
        ),
        character: CharacterSummary(
            id: "c1", name: "小满", avatarUrl: nil, memoryEnabled: true, diaryEnabled: true, createdAt: .now
        ),
        showsIdentityUI: true,
        onLike: {}
    )
    .padding(16)
    .background(Color.bbBackground)
    .preferredColorScheme(.light)
}
