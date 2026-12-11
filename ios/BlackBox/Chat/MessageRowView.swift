import SwiftUI
import Networking
import DesignSystem

/// P4 消息行:气泡(我=杏茶淡染 / TA=暖白纯色纸面)+ TA 侧头像 + 分支 ‹ i/n ›
/// (44pt 触控位 + VoiceOver 可调节动作 + 边缘保护手势)+ ✦ 记忆提示 / 消耗小字 + 长按菜单。
struct MessageRowView: View {
    let message: ChatMessage
    let characterName: String
    let characterAvatarUrl: String?
    let branch: (index: Int, count: Int)?
    let isStreaming: Bool
    let recallCount: Int?
    let tokenUsageText: String?
    let modelError: String?
    var showsAvatar: Bool = true

    var onSwitchBranch: (Int) -> Void = { _ in }
    var onCopy: () -> Void = {}
    var onRetry: () -> Void = {}
    var onRegenerate: () -> Void = {}
    var onEdit: () -> Void = {}
    var onDelete: () -> Void = {}
    var onDeleteFrom: () -> Void = {}
    var onReopenBranch: () -> Void = {}
    var onShowDetail: () -> Void = {}
    var onShowRecall: () -> Void = {}
    var onTapImage: (ChatMessage.ImageRef) -> Void = { _ in }

    @Environment(\.colorScheme) private var colorScheme
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(AvatarImageStore.self) private var avatarImages
    @State private var showReasoning = false

    var body: some View {
        VStack(alignment: message.isMine ? .trailing : .leading, spacing: 4) {
            HStack(alignment: .bottom, spacing: 8) {
                if !message.isMine {
                    if showsAvatar {
                        CharacterAvatarView(name: characterName, avatarUrl: characterAvatarUrl, size: 30)
                            .accessibilityHidden(true)
                    } else {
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
            interactiveBubble
            if let branch {
                branchPager(branch)
            }
            if message.isMine, message.status == .failed {
                Button(action: onRetry) {
                    HStack(spacing: 6) {
                        Image(systemName: "exclamationmark.circle.fill")
                            .font(.caption)
                        Text("没发出去，点这里重试")
                            .font(.bbCaption)
                    }
                    .foregroundStyle(Color.bbDanger)
                    .padding(.horizontal, 6)
                    .frame(minHeight: 44)
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel("发送失败，点这里重试")
            }
        }
    }

    private var isCompleteNormal: Bool {
        message.status == .complete && modelError == nil
    }

    private var showsContextMenu: Bool {
        switch message.status {
        case .sending, .running:
            return false
        case .complete, .failed, .error, .incomplete, .cancelled, .unknown:
            return !isStreaming
        }
    }

    /// 除发送中 / 生成中外均支持长按菜单，仅存在多条回复时才同步挂横向滑动切换（避开左侧返回边缘）。
    @ViewBuilder
    private var interactiveBubble: some View {
        let base = Group {
            if showsContextMenu {
                bubble.contextMenu { contextMenu }
            } else {
                bubble
            }
        }
        if branch != nil {
            base.simultaneousGesture(branchSwipe)
        } else {
            base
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
            if !message.isMine, let reasoning = trimmedReasoning {
                reasoningDisclosure(reasoning)
            }
            if !message.text.isEmpty {
                BBBubble(message.text, style: message.isMine ? .outgoing : .incoming)
            } else if isStreaming {
                HStack {
                    BreathingDot()
                }
                .frame(minWidth: 36, minHeight: 22)
                .padding(.horizontal, 14)
                .padding(.vertical, 10)
                .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 18, style: .continuous))
                .overlay {
                    RoundedRectangle(cornerRadius: 18, style: .continuous)
                        .strokeBorder(Color.bbSeparator, lineWidth: 0.5)
                }
                .accessibilityElement(children: .ignore)
                .accessibilityLabel("正在回复")
            }
            if !message.isMine, message.status == .cancelled, modelError == nil {
                HStack(spacing: 8) {
                    Label("已停止回复", systemImage: "stop.circle")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                    Button(action: onRegenerate) {
                        Label("重新生成", systemImage: "arrow.clockwise")
                            .font(.bbCaption.weight(.medium))
                            .foregroundStyle(Color.bbAccent)
                            .padding(.horizontal, 6)
                            .frame(minHeight: 44)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .disabled(isStreaming)
                }
                .padding(.horizontal, 4)
            } else if !message.isMine, let failureDescription {
                VStack(alignment: .leading, spacing: 4) {
                    BBInlineError(failureDescription)
                    if message.status != .unknown {
                        Button(action: onRetry) {
                            Label("重试", systemImage: "arrow.clockwise")
                                .font(.bbCaption.weight(.medium))
                                .foregroundStyle(Color.bbAccent)
                                .padding(.horizontal, 8)
                                .frame(minHeight: 44)
                                .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                    }
                }
                .padding(4)
            }
        }
    }

    private var trimmedReasoning: String? {
        guard let value = message.reasoning?.trimmingCharacters(in: .whitespacesAndNewlines),
              !value.isEmpty else { return nil }
        return value
    }

    private func reasoningDisclosure(_ reasoning: String) -> some View {
        let isThinkingLive = isStreaming && message.text.isEmpty
        return VStack(alignment: .leading, spacing: 6) {
            Button {
                if reduceMotion {
                    showReasoning.toggle()
                } else {
                    withAnimation(.easeInOut(duration: 0.2)) {
                        showReasoning.toggle()
                    }
                }
            } label: {
                HStack(spacing: 6) {
                    Image(systemName: showReasoning ? "chevron.down" : "chevron.right")
                        .font(.caption2.weight(.semibold))
                        .accessibilityHidden(true)
                    Text(isThinkingLive ? "正在思考…" : "思考过程")
                        .font(.bbCaption.weight(.medium))
                }
                .foregroundStyle(Color.bbSubtext)
                .padding(.horizontal, 12)
                .frame(minHeight: 44)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel(isThinkingLive ? "正在思考" : "思考过程")
            .accessibilityValue(showReasoning ? "已展开" : "已折叠")
            .accessibilityHint(showReasoning ? "点按收起思考过程" : "点按展开查看思考过程")

            if showReasoning {
                Text(reasoning)
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .textSelection(.enabled)
                    .fixedSize(horizontal: false, vertical: true)
                    .padding(.horizontal, 12)
                    .padding(.bottom, 12)
            }
        }
        .background(Color.bbCard.opacity(0.72), in: RoundedRectangle(cornerRadius: 14, style: .continuous))
        .overlay {
            RoundedRectangle(cornerRadius: 14, style: .continuous)
                .strokeBorder(Color.bbSeparator, lineWidth: 0.5)
        }
    }

    private var failureDescription: String? {
        if let modelError { return modelError }
        switch message.status {
        case .error: return message.errorMessage ?? "回复失败，已保留已收到的内容"
        case .incomplete: return message.errorMessage ?? "回复未完成，已保留已收到的内容"
        case .unknown: return message.errorMessage ?? "这条消息的状态暂时无法显示"
        default: return nil
        }
    }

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
                        .padding(12)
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
                    Label("加载失败，点按重试", systemImage: "arrow.clockwise")
                        .font(.bbCaption)
                        .padding(8)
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

    private func branchPager(_ branch: (index: Int, count: Int)) -> some View {
        HStack(spacing: 0) {
            Button { onSwitchBranch(-1) } label: {
                Image(systemName: "chevron.left")
                    .font(.caption2.weight(.semibold))
                    .frame(minWidth: 44, minHeight: 44)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .disabled(branch.index <= 1)
            .accessibilityLabel("上一个版本")

            Text("\(branch.index)/\(branch.count)")
                .font(.bbCaption)
                .monospacedDigit()
                .padding(.horizontal, 2)

            Button { onSwitchBranch(1) } label: {
                Image(systemName: "chevron.right")
                    .font(.caption2.weight(.semibold))
                    .frame(minWidth: 44, minHeight: 44)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .disabled(branch.index >= branch.count)
            .accessibilityLabel("下一个版本")
        }
        .foregroundStyle(Color.bbSubtext)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("多条回复")
        .accessibilityValue("第 \(branch.index) 个版本，共 \(branch.count) 个")
        .accessibilityAdjustableAction { direction in
            switch direction {
            case .increment:
                if branch.index < branch.count { onSwitchBranch(1) }
            case .decrement:
                if branch.index > 1 { onSwitchBranch(-1) }
            @unknown default:
                break
            }
        }
    }

    private var branchSwipe: some Gesture {
        DragGesture(minimumDistance: 36)
            .onEnded { value in
                guard branch != nil else { return }
                // 避开屏幕左边缘，不干扰系统边缘右滑返回手势。
                guard value.startLocation.x > 24 else { return }
                guard abs(value.translation.width) > abs(value.translation.height) * 2 else { return }
                onSwitchBranch(value.translation.width < 0 ? 1 : -1)
            }
    }

    // MARK: - 元信息行

    @ViewBuilder
    private var metadataLine: some View {
        if !message.isMine, recallCount != nil || tokenUsageText != nil {
            HStack(spacing: 10) {
                if let recallCount, recallCount > 0 {
                    Button(action: onShowRecall) {
                        HStack(spacing: 3) {
                            Text("✦")
                                .accessibilityHidden(true)
                            Text("TA 想起了 \(recallCount) 条记忆")
                        }
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .frame(minHeight: 44)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel("TA 想起了 \(recallCount) 条记忆")
                    .accessibilityHint("点按查看记忆")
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

    // MARK: - 长按菜单

    @ViewBuilder
    private var contextMenu: some View {
        if !message.text.isEmpty {
            Button(action: onCopy) {
                Label("复制", systemImage: "doc.on.doc")
            }
        }
        if message.isMine {
            if isCompleteNormal {
                if !message.text.isEmpty {
                    Button(action: onEdit) {
                        Label("编辑重发", systemImage: "pencil")
                    }
                }
                Button(action: onReopenBranch) {
                    Label("从这里重新聊", systemImage: "arrow.branch")
                }
            }
        } else {
            if isCompleteNormal {
                Button(action: onRegenerate) {
                    Label("重新生成", systemImage: "arrow.clockwise")
                }
                Button(action: onShowDetail) {
                    Label("查看详情", systemImage: "info.circle")
                }
            }
        }
        Button(role: .destructive, action: onDelete) {
            Label("删除", systemImage: "trash")
        }
        if message.status != .sending && message.status != .failed {
            Button(role: .destructive, action: onDeleteFrom) {
                Label("删除此条及之后", systemImage: "trash.slash")
            }
        }
    }
}

/// 排队中的消息气泡(半透明 + "等 TA 说完"，≥44pt 取消触控位)。
struct QueuedMessageRow: View {
    let queued: ChatStore.QueuedMessage
    var onCancel: () -> Void

    @Environment(AvatarImageStore.self) private var avatarImages

    var body: some View {
        VStack(alignment: .trailing, spacing: 2) {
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
                    if let stickerMediaId = queued.stickerMediaId {
                        queuedStickerThumbnail(stickerMediaId)
                    }
                    if !queued.text.isEmpty {
                        BBBubble(queued.text, style: .outgoing)
                    }
                }
                .opacity(0.55)
            }
            Button(action: onCancel) {
                Text("等 TA 说完 · 点这里取消")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .padding(.horizontal, 6)
                    .frame(minHeight: 44)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
        }
        .padding(.horizontal, 12)
        .accessibilityElement(children: .contain)
        .accessibilityLabel("排队中的消息")
    }

    private func queuedStickerThumbnail(_ mediaId: String) -> some View {
        Group {
            if let uiImage = avatarImages.image(forMediaId: mediaId) {
                Image(uiImage: uiImage)
                    .resizable()
                    .scaledToFit()
            } else if avatarImages.failure(forMediaId: mediaId) != nil {
                Image(systemName: "face.smiling")
                    .font(.title2)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .background(Color.bbSeparator.opacity(0.4))
            } else {
                RoundedRectangle(cornerRadius: 14, style: .continuous)
                    .fill(Color.bbSeparator.opacity(0.4))
                    .overlay { ProgressView().controlSize(.small) }
            }
        }
        .frame(width: 120, height: 120)
        .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
        .accessibilityLabel("排队中的贴纸")
    }
}

#Preview("浅色") {
    ScrollView {
        VStack(spacing: 12) {
            MessageRowView(
                message: ChatMessage(localId: "1", parentId: nil, role: .assistant, text: "今天过得怎么样？和我说说吧。", status: .complete),
                characterName: "小满", characterAvatarUrl: nil,
                branch: (1, 2), isStreaming: false,
                recallCount: 2, tokenUsageText: "本次消耗 128 Token", modelError: nil
            )
            MessageRowView(
                message: ChatMessage(localId: "2", parentId: "1", role: .user, text: "还不错，下午喝了杏茶。", status: .complete),
                characterName: "小满", characterAvatarUrl: nil,
                branch: nil, isStreaming: false,
                recallCount: nil, tokenUsageText: nil, modelError: nil
            )
            MessageRowView(
                message: ChatMessage(localId: "3", parentId: "2", role: .assistant, text: "", status: .running),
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
                message: ChatMessage(localId: "1", parentId: nil, role: .assistant, text: "今天过得怎么样？和我说说吧。", status: .complete),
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
                recallCount: nil, tokenUsageText: nil, modelError: "模型暂时不可用，稍后再试"
            )
        }
        .padding(.vertical)
    }
    .background(Color.bbBackground)
    .environment(AppState().avatarImages)
    .preferredColorScheme(.dark)
}
