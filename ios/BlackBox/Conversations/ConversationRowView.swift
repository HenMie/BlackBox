import SwiftUI
import DesignSystem

/// 会话时间显示(P3):今天=时刻,更早=日期(同年省略年份)。
enum ConversationTimeFormatter {
    private static let timeFormatter: DateFormatter = {
        let formatter = DateFormatter()
        formatter.dateFormat = "HH:mm"
        return formatter
    }()

    private static let dayFormatter: DateFormatter = {
        let formatter = DateFormatter()
        formatter.dateFormat = "M月d日"
        return formatter
    }()

    private static let fullDayFormatter: DateFormatter = {
        let formatter = DateFormatter()
        formatter.dateFormat = "yyyy年M月d日"
        return formatter
    }()

    static func string(for date: Date, now: Date = .now, calendar: Calendar = .current) -> String {
        if calendar.isDateInToday(date) {
            return timeFormatter.string(from: date)
        }
        if calendar.component(.year, from: date) == calendar.component(.year, from: now) {
            return dayFormatter.string(from: date)
        }
        return fullDayFormatter.string(from: date)
    }
}

/// P3 会话列表行:头像 / 名字 / 最后一条消息摘要 / 时间 / 状态标记
/// (未读=圆点+数字,置顶=图钉;流式中=呼吸小圆点,波 3 接线)。
struct ConversationRowView: View {
    let item: ConversationListStore.Item

    var body: some View {
        HStack(spacing: 12) {
            CharacterAvatarView(name: item.displayName, avatarUrl: item.characterAvatarUrl, size: 48)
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
                Text(previewText)
                    .font(.bbCaption)
                    // 未读的会话摘要提到正文色:列表轻重一眼可辨;已读退回灰褐。
                    .foregroundStyle(item.unreadCount > 0 ? Color.bbInk : Color.bbSubtext)
                    .lineLimit(2)
            }

            Spacer(minLength: 8)

            VStack(alignment: .trailing, spacing: 6) {
                Text(ConversationTimeFormatter.string(for: item.updatedAt))
                    .font(.bbCaption)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbSubtext)
                statusMark
            }
        }
        .padding(.vertical, 4)
        .contentShape(Rectangle())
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
    static func preview(name: String = "半夏", unread: Int = 0, pinned: Bool = false, streaming: Bool = false) -> Self {
        .init(
            id: UUID().uuidString,
            characterId: UUID().uuidString,
            characterName: name,
            characterAvatarUrl: nil,
            userProfileId: UUID().uuidString,
            userProfileName: "身份",
            title: nil,
            lastMessage: "周末去的那家茶馆，下次一起去吧",
            updatedAt: .now,
            messageCount: 12,
            pinnedAt: pinned ? .now : nil,
            unreadCount: unread,
            isStreaming: streaming
        )
    }
}
