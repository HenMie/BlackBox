import SwiftUI
import DesignSystem

/// 动态卡片(朋友圈式):伙伴头像+名字 / 正文 / 相对时间 / 点赞+评论行;
/// 点「评论」在卡片内展开评论区(用户评论 + TA 的回复)与行内输入,
/// 不做详情页、少一层导航。评论归因身份小标按 showsIdentityUI 门禁
/// (单身份用户零噪音)。
struct MomentCardView: View {
    let card: MomentCard
    /// 伙伴资料(混合流经 store 名册解析;nil 防御降级"伙伴")。
    let character: CharacterSummary?
    let showsIdentityUI: Bool
    /// 评论提交失败等行外反馈(toast 由持有 feed 的页面出)。
    let onError: (String) -> Void
    var isLiking = false
    let onLike: () async -> Void
    let onComment: (String) async -> Bool

    @State private var showComments = false
    @State private var draft = ""
    @State private var isSending = false
    @FocusState private var draftFocused: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            header
            Text(card.content)
                .font(.bbMessage)
                .foregroundStyle(Color.bbInk)
                .fixedSize(horizontal: false, vertical: true)
                .frame(maxWidth: .infinity, alignment: .leading)
            Text(MomentTimeText.string(for: card.publishedAt))
                .font(.bbCaption)
                .monospacedDigit()
                .foregroundStyle(Color.bbSubtext)
            actionBar
            if showComments {
                commentSection
                    .transition(.opacity.combined(with: .move(edge: .top)))
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
        .overlay {
            // 暖白卡片落在纸面上的发丝线,与 TA 气泡同一笔法(勾边不投影)。
            RoundedRectangle(cornerRadius: 16, style: .continuous)
                .stroke(Color.bbSeparator, lineWidth: 0.5)
        }
        .animation(.easeOut(duration: 0.18), value: showComments)
    }

    // MARK: - 头部

    private var header: some View {
        HStack(alignment: .top, spacing: 10) {
            CharacterAvatarView(
                name: character?.name ?? "伙伴",
                avatarUrl: character?.avatarUrl,
                size: 40
            )
            VStack(alignment: .leading, spacing: 2) {
                Text(character?.name ?? "伙伴")
                    .font(.bbListTitle)
                    .foregroundStyle(Color.bbInk)
                Text(card.content.isEmpty ? "" : "发了条动态")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }
            Spacer()
        }
        .accessibilityElement(children: .combine)
    }

    // MARK: - 互动行

    private var actionBar: some View {
        HStack(spacing: 20) {
            Button {
                Task { await onLike() }
            } label: {
                HStack(spacing: 4) {
                    Image(systemName: card.userLiked ? "heart.fill" : "heart")
                    Text("\(card.likeCount)")
                        .monospacedDigit()
                }
                .font(.bbCaption)
                .foregroundStyle(card.userLiked ? Color.bbAccent : Color.bbSubtext)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .disabled(isLiking)
            .accessibilityValue(isLiking ? "正在更新" : "")
            .accessibilityLabel(card.userLiked ? "取消点赞,当前 \(card.likeCount) 个赞" : "点赞,当前 \(card.likeCount) 个赞")

            Button {
                showComments.toggle()
                if showComments { draftFocused = true }
            } label: {
                HStack(spacing: 4) {
                    Image(systemName: "bubble.left")
                    Text("\(card.commentCount)")
                        .monospacedDigit()
                }
                .font(.bbCaption)
                .foregroundStyle(Color.bbSubtext)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel("评论,当前 \(card.commentCount) 条评论")

            Spacer()
        }
    }

    // MARK: - 评论区

    private var commentSection: some View {
        VStack(alignment: .leading, spacing: 10) {
            if card.comments.isEmpty {
                Text("还没有评论,说点什么吧")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            } else {
                VStack(alignment: .leading, spacing: 8) {
                    ForEach(card.comments) { comment in
                        commentRow(comment)
                    }
                }
            }
            composer
        }
        .padding(10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.bbBackground, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
    }

    private func commentRow(_ comment: MomentComment) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            HStack(spacing: 6) {
                if comment.isFromCharacter {
                    Text(character?.name ?? "TA")
                        .font(.bbCaption.weight(.semibold))
                        .foregroundStyle(Color.bbAccent)
                } else {
                    Text("我")
                        .font(.bbCaption.weight(.semibold))
                        .foregroundStyle(Color.bbInk)
                    // 身份归因小标:仅多身份用户可见,TA 回复时叫得对名字的语义来源。
                    if showsIdentityUI, let profile = comment.profileUsername {
                        Text(profile)
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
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
        }
        .accessibilityElement(children: .combine)
    }

    private var composer: some View {
        HStack(alignment: .bottom, spacing: 8) {
            TextField("说点什么…", text: $draft, axis: .vertical)
                .font(.bbMessage)
                .focused($draftFocused)
                .lineLimit(1 ... 4)
                .padding(.horizontal, 10)
                .padding(.vertical, 7)
                .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 10, style: .continuous))
            if isSending {
                ProgressView()
                    .controlSize(.small)
            } else {
                Button {
                    Task { await send() }
                } label: {
                    Text("发送")
                        .font(.bbCaption.weight(.medium))
                        .foregroundStyle(MomentCommentValidation.isSubmittable(draft) ? Color.bbAccent : Color.bbSubtext.opacity(0.5))
                }
                .buttonStyle(.plain)
                .disabled(!MomentCommentValidation.isSubmittable(draft))
                .accessibilityLabel("发送评论")
            }
        }
    }

    private func send() async {
        let text = draft.trimmingCharacters(in: .whitespacesAndNewlines)
        guard MomentCommentValidation.isSubmittable(text), !isSending else { return }
        isSending = true
        let ok = await onComment(text)
        isSending = false
        if ok {
            draft = ""
        } else {
            onError("评论没发出去,稍后再试")
        }
    }
}

#Preview("浅色") {
    MomentCardView(
        card: MomentCard(
            id: "m1",
            characterId: "c1",
            content: "今天路过我们上次说到的那家小店,门口的猫还是蹲在老位置。",
            likeCount: 2,
            commentCount: 1,
            userLiked: true,
            comments: []
        ),
        character: CharacterSummary(
            id: "c1", name: "小满", avatarUrl: nil, memoryEnabled: true, diaryEnabled: true, createdAt: .now
        ),
        showsIdentityUI: true,
        onError: { _ in },
        onLike: {},
        onComment: { _ in true }
    )
    .padding(16)
    .background(Color.bbBackground)
    .preferredColorScheme(.light)
}
