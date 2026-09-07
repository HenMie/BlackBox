import SwiftUI
import Networking
import DesignSystem

/// P4 消息行:气泡(我=杏茶淡染 / TA=暖白)+ TA 侧头像 + 分支 ‹ i/n ›
/// + 真实增量正文 + ✦ 记忆提示 / 消耗小字 + 失败红点 + 长按菜单(F7/P10)。
struct MessageRowView: View {
    let message: ChatMessage
    let characterName: String
    let characterAvatarUrl: String?
    /// 分支信息(同组兄弟 >1 时非空)。
    let branch: (index: Int, count: Int)?
    /// 正文直接使用消息中的最新文本；仅空正文时展示生成指示。
    let isStreaming: Bool
    /// 本次 run 的记忆召回条数(>0 显示 ✦)。
    let recallCount: Int?
    /// 消耗文案(设置开关开 + 本次有 token_usage 时非 nil)。
    let tokenUsageText: String?
    /// 此条是模型错误卡(TA 位错误说明 + [重试])。
    let modelError: String?
    /// TA 侧头像是否显示(同一段连续 TA 消息只在末尾一条显示,头像位留空保持对齐)。
    var showsAvatar: Bool = true

    var onSwitchBranch: (Int) -> Void = { _ in }
    var onRetry: () -> Void = {}
    var onEdit: () -> Void = {}
    var onDelete: () -> Void = {}
    var onReopenBranch: () -> Void = {}
    var onShowDetail: () -> Void = {}
    var onShowRecall: () -> Void = {}
    var onTapImage: (ChatMessage.ImageRef) -> Void = { _ in }

    @Environment(\.colorScheme) private var colorScheme
    @Environment(AvatarImageStore.self) private var avatarImages

    var body: some View {
        VStack(alignment: message.isMine ? .trailing : .leading, spacing: 4) {
            HStack(alignment: .bottom, spacing: 8) {
                if !message.isMine {
                    if showsAvatar {
                        CharacterAvatarView(name: characterName, avatarUrl: characterAvatarUrl, size: 30)
                    } else {
                        // 连续 TA 消息的中间条:头像位留空,气泡列保持对齐。
                        Color.clear.frame(width: 30, height: 30)
                    }
                }
                if message.isMine { Spacer(minLength: 48) }
                bubbleColumn
                if !message.isMine { Spacer(minLength: 48) }
            }
            metadataLine
        }
        .padding(.horizontal, 12)
    }

    // MARK: - 气泡

    @ViewBuilder
    private var bubbleColumn: some View {
        VStack(alignment: message.isMine ? .trailing : .leading, spacing: 4) {
            // 只有已落账的消息开放长按菜单(发送中 / 流式中 / 错误卡不提供)。
            if message.status == .complete, modelError == nil {
                bubble
                    .contextMenu { contextMenu }
                    .gesture(branchSwipe)
            } else {
                bubble
                    .gesture(branchSwipe)
            }
            if let branch {
                branchPager(branch)
            }
            if message.isMine, message.status == .failed {
                Button(action: onRetry) {
                    HStack(spacing: 4) {
                        Circle().fill(Color.bbDanger).frame(width: 6, height: 6)
                        Text("没发出去,点这里重试")
                            .font(.bbCaption)
                    }
                    .foregroundStyle(Color.bbDanger)
                }
                .accessibilityLabel("发送失败,点这里重试")
            }
        }
    }

    @ViewBuilder
    private var bubble: some View {
        VStack(alignment: .leading, spacing: 8) {
            ForEach(Array(message.images.enumerated()), id: \.offset) { _, image in imageThumbnail(image) }
            ForEach(message.stickerIds, id: \.self) { mediaId in stickerBubble(mediaId) }
            if let localImageData = message.localImageData, let uiImage = UIImage(data: localImageData) {
                Image(uiImage: uiImage)
                    .resizable()
                    .scaledToFit()
                    .frame(maxWidth: 220, maxHeight: 220)
                    .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
            }
            if !message.text.isEmpty {
                BBBubble(message.text, style: message.isMine ? .outgoing : .incoming)
            } else if isStreaming {
                BBBubble("…", style: .incoming)
                    .overlay { BreathingDot().padding(6) }
                    .accessibilityLabel("正在生成回复")
            }
            if !message.isMine, let failureDescription {
                VStack(alignment: .leading, spacing: 8) {
                    BBInlineError(failureDescription)
                    if message.status != .unknown {
                        Button("重试", action: onRetry)
                            .font(.bbCaption.weight(.medium))
                            .foregroundStyle(Color.bbAccent)
                    }
                }
                .padding(4)
            }
        }
    }

    private var failureDescription: String? {
        if let modelError { return modelError }
        switch message.status {
        case .error: return message.errorMessage ?? "生成失败，已保留收到的内容"
        case .incomplete: return message.errorMessage ?? "回复未完成，已保留收到的内容"
        case .cancelled: return "生成已取消"
        case .unknown: return message.errorMessage ?? "无法识别消息状态"
        default: return nil
        }
    }

    /// 气泡内图片缩略,点击全屏(P4)。
    private func imageThumbnail(_ image: ChatMessage.ImageRef) -> some View {
        Button {
            if avatarImages.failure(forAvatarUrl: image.url) != nil, let id = image.mediaId {
                avatarImages.retry(mediaId: id)
            } else { onTapImage(image) }
        } label: {
            Group {
                if let uiImage = avatarImages.image(forAvatarUrl: image.url) {
                    Image(uiImage: uiImage)
                        .resizable()
                        .scaledToFit()
                } else if avatarImages.failure(forAvatarUrl: image.url) != nil {
                    Label("图片加载失败，点按重试", systemImage: "arrow.clockwise")
                        .font(.bbCaption)
                } else {
                    RoundedRectangle(cornerRadius: 12, style: .continuous)
                        .fill(Color.bbSeparator)
                        .overlay { ProgressView() }
                }
            }
            .frame(maxWidth: 220, maxHeight: 220)
            .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
        }
        .buttonStyle(.plain)
        .accessibilityLabel("查看图片")
    }

    /// 贴纸气泡(三期):小图无气泡框(与图片消息的视觉区分),
    /// 点击复用全屏查看通道。
    private func stickerBubble(_ mediaId: String) -> some View {
        Button {
            if avatarImages.failure(forMediaId: mediaId) != nil { avatarImages.retry(mediaId: mediaId) }
            else { onTapImage(.sticker(mediaId: mediaId)) }
        } label: {
            Group {
                if let uiImage = avatarImages.image(forMediaId: mediaId) {
                    Image(uiImage: uiImage)
                        .resizable()
                        .scaledToFit()
                } else if avatarImages.failure(forMediaId: mediaId) != nil {
                    Label("加载失败，点按重试", systemImage: "arrow.clockwise").font(.bbCaption)
                } else {
                    RoundedRectangle(cornerRadius: 14, style: .continuous)
                        .fill(Color.bbSeparator.opacity(0.4))
                        .overlay { ProgressView().controlSize(.small) }
                }
            }
            .frame(width: 120, height: 120)
            .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
        }
        .buttonStyle(.plain)
        .accessibilityLabel("查看贴纸")
    }

    // MARK: - 分支

    /// ‹ i/n › 指示(F7):左右点按 / 滑动静默切换。
    private func branchPager(_ branch: (index: Int, count: Int)) -> some View {
        HStack(spacing: 4) {
            Button { onSwitchBranch(-1) } label: {
                Image(systemName: "chevron.left")
                    .font(.caption2.weight(.semibold))
            }
            .disabled(branch.index <= 1)
            Text("\(branch.index)/\(branch.count)")
                .font(.bbCaption)
                .monospacedDigit()
            Button { onSwitchBranch(1) } label: {
                Image(systemName: "chevron.right")
                    .font(.caption2.weight(.semibold))
            }
            .disabled(branch.index >= branch.count)
        }
        .foregroundStyle(Color.bbSubtext)
        .accessibilityElement(children: .combine)
        .accessibilityLabel("第 \(branch.index) 个版本,共 \(branch.count) 个,左右滑动切换")
    }

    private var branchSwipe: some Gesture {
        DragGesture(minimumDistance: 32)
            .onEnded { value in
                guard branch != nil else { return }
                // 只响应明显横向滑动,不与竖向滚动争抢。
                guard abs(value.translation.width) > abs(value.translation.height) * 2 else { return }
                onSwitchBranch(value.translation.width < 0 ? 1 : -1)
            }
    }

    // MARK: - 元信息行

    /// TA 气泡下方:✦ 记忆召回提示 + 消耗小字(灰褐次要色,设计基调 §0)。
    @ViewBuilder
    private var metadataLine: some View {
        if !message.isMine, recallCount != nil || tokenUsageText != nil {
            HStack(spacing: 10) {
                if let recallCount, recallCount > 0 {
                    Button(action: onShowRecall) {
                        HStack(spacing: 3) {
                            Text("✦")
                            Text("TA 想起了 \(recallCount) 条记忆")
                        }
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel("记忆召回:\(recallCount) 条,点开看明细")
                }
                if let tokenUsageText {
                    Text(tokenUsageText)
                        .font(.bbCaption)
                        .monospacedDigit()
                        .foregroundStyle(Color.bbSubtext)
                }
            }
            .padding(.leading, 38)
        }
    }

    // MARK: - 长按菜单(P10:危险操作红色置底)

    @ViewBuilder
    private var contextMenu: some View {
        if message.isMine {
            if !message.text.isEmpty {
                Button(action: onEdit) {
                    Label("编辑并重新生成", systemImage: "pencil")
                }
            }
            Button(action: onReopenBranch) {
                Label("从此处重开分支", systemImage: "arrow.branch")
            }
            Button(action: onShowDetail) {
                Label("查看设定与消耗", systemImage: "info.circle")
            }
            Button(role: .destructive, action: onDelete) {
                Label("删除", systemImage: "trash")
            }
        } else {
            Button(action: onShowDetail) {
                Label("查看设定与消耗", systemImage: "info.circle")
            }
            Button(role: .destructive, action: onDelete) {
                Label("删除", systemImage: "trash")
            }
        }
    }
}

/// 排队中的消息气泡(P4:半透明 + 小字"等 TA 说完",点按取消)。
struct QueuedMessageRow: View {
    let queued: ChatStore.QueuedMessage
    var onCancel: () -> Void

    var body: some View {
        VStack(alignment: .trailing, spacing: 4) {
            HStack {
                Spacer(minLength: 48)
                VStack(alignment: .trailing, spacing: 6) {
                    if let image = queued.image, let uiImage = UIImage(data: image.data) {
                        Image(uiImage: uiImage)
                            .resizable()
                            .scaledToFit()
                            .frame(maxWidth: 220, maxHeight: 220)
                            .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                    }
                    if !queued.text.isEmpty {
                        BBBubble(queued.text, style: .outgoing)
                    }
                }
                .opacity(0.5)
            }
            Button(action: onCancel) {
                Text("等 TA 说完 · 点这里取消")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }
            .buttonStyle(.plain)
        }
        .padding(.horizontal, 12)
        .accessibilityElement(children: .contain)
        .accessibilityLabel("排队中的消息")
    }
}

#Preview("浅色") {
    ScrollView {
        VStack(spacing: 12) {
            MessageRowView(
                message: ChatMessage(localId: "1", parentId: nil, role: .assistant, text: "今天过得怎么样?和我说说吧。", status: .complete),
                characterName: "小满", characterAvatarUrl: nil,
                branch: (1, 2), isStreaming: false,
                recallCount: 2, tokenUsageText: "消耗 128 tokens", modelError: nil
            )
            MessageRowView(
                message: ChatMessage(localId: "2", parentId: "1", role: .user, text: "还不错,下午喝了杏茶。", status: .complete),
                characterName: "小满", characterAvatarUrl: nil,
                branch: nil, isStreaming: false,
                recallCount: nil, tokenUsageText: nil, modelError: nil
            )
            MessageRowView(
                message: ChatMessage(localId: "3", parentId: "2", role: .assistant, text: "听起来是个不错的下午,茶温得刚刚好。", status: .running),
                characterName: "小满", characterAvatarUrl: nil,
                branch: nil, isStreaming: true,
                recallCount: nil, tokenUsageText: nil, modelError: nil
            )
            QueuedMessageRow(queued: .init(id: "q1", text: "等下跟你说个事", image: nil)) {}
        }
        .padding(.vertical)
    }
    .background(Color.bbBackground)
    .environment(AppState().avatarImages)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    ScrollView {
        VStack(spacing: 12) {
            MessageRowView(
                message: ChatMessage(localId: "1", parentId: nil, role: .assistant, text: "今天过得怎么样?和我说说吧。", status: .complete),
                characterName: "小满", characterAvatarUrl: nil,
                branch: (2, 3), isStreaming: false,
                recallCount: 1, tokenUsageText: nil, modelError: nil
            )
            MessageRowView(
                message: ChatMessage(localId: "2", parentId: "1", role: .user, text: "发送失败的样子", status: .failed),
                characterName: "小满", characterAvatarUrl: nil,
                branch: nil, isStreaming: false,
                recallCount: nil, tokenUsageText: nil, modelError: nil
            )
            MessageRowView(
                message: ChatMessage(localId: "3", parentId: "2", role: .assistant, text: "", status: .complete),
                characterName: "小满", characterAvatarUrl: nil,
                branch: nil, isStreaming: false,
                recallCount: nil, tokenUsageText: nil, modelError: "模型暂时不可用,稍后再试"
            )
        }
        .padding(.vertical)
    }
    .background(Color.bbBackground)
    .environment(AppState().avatarImages)
    .preferredColorScheme(.dark)
}
