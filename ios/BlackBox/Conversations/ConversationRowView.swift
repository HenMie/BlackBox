import SwiftUI
import DesignSystem

/// 会话时间显示(P3):今天=时刻,更早=日期(同年省略年份)，严格按传入日历/时区格式化。
enum ConversationTimeFormatter {
    static func string(for date: Date, now: Date = .now, timeZone: TimeZone) -> String {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        return string(for: date, now: now, calendar: calendar)
    }

    static func string(for date: Date, now: Date = .now, calendar: Calendar = .current) -> String {
        let components = calendar.dateComponents([.year, .month, .day, .hour, .minute], from: date)
        let year = components.year ?? 0
        let month = components.month ?? 0
        let day = components.day ?? 0
        let hour = components.hour ?? 0
        let minute = components.minute ?? 0

        if calendar.isDate(date, inSameDayAs: now) {
            return String(format: "%02d:%02d", hour, minute)
        }
        if year == calendar.component(.year, from: now) {
            return "\(month)月\(day)日"
        }
        return String(format: "%04d年%d月%d日", year, month, day)
    }
}

/// P3 会话列表行:头像 / 名字（及重命名标题） / 最后一条消息摘要 / 时间 / 状态标记
/// (未读=圆点+数字,置顶=图钉;流式中=呼吸小圆点,波 3 接线)。
struct ConversationRowView: View {
    let item: ConversationListStore.Item
    var timeZone: TimeZone = .current

    var body: some View {
        HStack(spacing: 12) {
            CharacterAvatarView(name: item.resolvedCharacterName, avatarUrl: item.characterAvatarUrl, size: 48)
                .accessibilityHidden(true)

            VStack(alignment: .leading, spacing: 4) {
                HStack(spacing: 6) {
                    Text(item.displayName)
                        .font(.bbListTitle)
                        .foregroundStyle(Color.bbInk)
                        .lineLimit(2)
                    if item.isPinned {
                        Image(systemName: "pin.fill")
                            .font(.caption2)
                            .foregroundStyle(Color.bbSubtext)
                            .accessibilityLabel("已置顶")
                    }
                }
                if let characterSubtitle = item.subtitleCharacterName {
                    Text(characterSubtitle)
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .lineLimit(2)
                }
                if let draftPreview = item.draftPreview {
                    Text(draftAttributedText(draftPreview))
                        .lineLimit(2)
                        .accessibilityLabel("草稿：\(draftPreview)")
                } else {
                    Text(previewText)
                        .font(.bbCaption)
                        // 未读的会话摘要提到正文色:列表轻重一眼可辨;已读退回灰褐。
                        .foregroundStyle(item.unreadCount > 0 ? Color.bbInk : Color.bbSubtext)
                        .lineLimit(2)
                }
            }

            Spacer(minLength: 8)

            VStack(alignment: .trailing, spacing: 6) {
                Text(ConversationTimeFormatter.string(for: item.updatedAt, timeZone: timeZone))
                    .font(.bbCaption)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbSubtext)
                statusMark
            }
        }
        .padding(.vertical, 4)
        .contentShape(Rectangle())
    }

    private func draftAttributedText(_ snippet: String) -> AttributedString {
        var prefix = AttributedString("[草稿] ")
        prefix.font = .bbCaption.weight(.medium)
        prefix.foregroundColor = Color.bbAccent
        var body = AttributedString(snippet)
        body.font = .bbCaption
        body.foregroundColor = Color.bbSubtext
        prefix.append(body)
        return prefix
    }

    private var previewText: String {
        let trimmed = item.lastMessage?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        if !trimmed.isEmpty {
            return trimmed
        }
        return item.messageCount > 0 ? "[图片或贴纸]" : "还没有消息，去和 TA 说点什么"
    }

    @ViewBuilder
    private var statusMark: some View {
        if item.isStreaming {
            BreathingDot()
        } else if item.unreadCount > 0 {
            Text(item.unreadCount > 99 ? "99+" : String(item.unreadCount))
                .font(.caption2.weight(.medium))
                .monospacedDigit()
                .foregroundStyle(Color.bbOnAccent)
                .padding(.horizontal, 6)
                .padding(.vertical, 2)
                .background(Color.bbAccent, in: Capsule())
                .accessibilityLabel("\(item.unreadCount) 条未读")
        }
    }
}

/// 流式中呼吸小圆点(设计基调 §5);减弱动效时退化为常亮圆点。
struct BreathingDot: View {
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var isBreathing = false

    var body: some View {
        Circle()
            .fill(Color.bbAccent)
            .frame(width: 8, height: 8)
            .opacity(reduceMotion ? 1 : (isBreathing ? 1 : 0.3))
            .onAppear {
                guard !reduceMotion else {
                    isBreathing = false
                    return
                }
                withAnimation(.easeInOut(duration: 0.8).repeatForever(autoreverses: true)) {
                    isBreathing = true
                }
            }
            .onChange(of: reduceMotion) { _, reduced in
                if reduced {
                    isBreathing = false
                } else {
                    withAnimation(.easeInOut(duration: 0.8).repeatForever(autoreverses: true)) {
                        isBreathing = true
                    }
                }
            }
            .accessibilityLabel("正在输入")
    }
}

/// 首屏骨架行(P3 加载态,3-4 条灰形)。
struct ConversationSkeletonRow: View {
    var body: some View {
        HStack(spacing: 12) {
            Circle().fill(Color.bbSeparator).frame(width: 48, height: 48)
            VStack(alignment: .leading, spacing: 6) {
                RoundedRectangle(cornerRadius: 4, style: .continuous)
                    .fill(Color.bbSeparator)
                    .frame(width: 120, height: 12)
                RoundedRectangle(cornerRadius: 4, style: .continuous)
                    .fill(Color.bbSeparator.opacity(0.6))
                    .frame(width: 200, height: 10)
            }
            Spacer()
        }
        .padding(.vertical, 6)
        .accessibilityHidden(true)
    }
}

#Preview("浅色") {
    List {
        ConversationRowView(item: .preview())
        ConversationRowView(item: .preview(name: "小满", unread: 3, pinned: true))
        ConversationRowView(item: .preview(name: "Ada", streaming: true))
        ConversationSkeletonRow()
    }
    .environment(AppState().avatarImages)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    List {
        ConversationRowView(item: .preview())
        ConversationRowView(item: .preview(name: "小满", unread: 3, pinned: true))
        ConversationRowView(item: .preview(name: "Ada", streaming: true))
        ConversationSkeletonRow()
    }
    .environment(AppState().avatarImages)
    .preferredColorScheme(.dark)
}

extension ConversationListStore.Item {
    static func preview(
        name: String = "半夏",
        title: String? = nil,
        unread: Int = 0,
        pinned: Bool = false,
        streaming: Bool = false
    ) -> Self {
        .init(
            id: UUID().uuidString,
            characterId: UUID().uuidString,
            characterName: name,
            characterAvatarUrl: nil,
            userProfileId: UUID().uuidString,
            userProfileName: "身份",
            title: title,
            lastMessage: "周末去的那家茶馆，下次一起去吧",
            updatedAt: .now,
            messageCount: 12,
            pinnedAt: pinned ? .now : nil,
            unreadCount: unread,
            isStreaming: streaming
        )
    }
}
