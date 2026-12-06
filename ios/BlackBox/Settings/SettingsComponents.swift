import SwiftUI
import DesignSystem

/// 设置 / 我的页的暖白卡片分组(设计基调 §4:卡片 16pt 连续圆角)。
struct BBCardSection<Content: View>: View {
    @ViewBuilder let content: Content

    var body: some View {
        VStack(spacing: 0) {
            content
        }
        .bbCardSurface(cornerRadius: 16)
    }
}

/// 卡片内单行:图标 + 标题 + 可选右侧值 / 箭头;可点按。
struct BBSettingsRow: View {
    let title: String
    var systemImage: String? = nil
    var value: String? = nil
    var showsChevron = false
    var isDestructive = false
    var action: (() -> Void)? = nil

    @ScaledMetric(relativeTo: .body) private var iconColumnWidth: CGFloat = 22

    var body: some View {
        let label = HStack(spacing: 12) {
            if let systemImage {
                Image(systemName: systemImage)
                    .font(.body.weight(.regular))
                    .foregroundStyle(isDestructive ? Color.bbDanger : Color.bbSubtext)
                    .frame(width: iconColumnWidth)
                    .accessibilityHidden(true)
            }
            Text(title)
                .font(.bbListTitle)
                .foregroundStyle(isDestructive ? Color.bbDanger : Color.bbInk)
            Spacer(minLength: 8)
            if let value {
                Text(value)
                    .font(.bbCaption)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbSubtext)
                    .lineLimit(2)
                    .multilineTextAlignment(.trailing)
            }
            if showsChevron {
                Image(systemName: "chevron.right")
                    .font(.caption)
                    .foregroundStyle(Color.bbSubtext)
                    .accessibilityHidden(true)
            }
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 13)
        .frame(minHeight: 44)
        .contentShape(Rectangle())

        if let action {
            Button(action: action) { label }
                .buttonStyle(.plain)
        } else {
            label
                .accessibilityElement(children: .combine)
        }
    }
}

/// 卡片内分隔线(极浅暖灰,只起节奏作用)。
struct BBRowDivider: View {
    @ScaledMetric(relativeTo: .body) private var iconColumnWidth: CGFloat = 22

    var body: some View {
        Divider()
            .overlay(Color.bbSeparator)
            .padding(.leading, 14 + iconColumnWidth + 12)
    }
}

/// 分组小标题(灰褐小号,左对齐)。
struct BBSectionHeader: View {
    let title: String

    var body: some View {
        Text(title)
            .font(.bbCaption)
            .foregroundStyle(Color.bbSubtext)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, 4)
            .accessibilityAddTraits(.isHeader)
    }
}

#Preview("浅色") {
    VStack(spacing: 8) {
        BBSectionHeader(title: "通用")
        BBCardSection {
            BBSettingsRow(title: "深色模式", systemImage: "moon", value: "跟随系统", showsChevron: true) {}
            BBRowDivider()
            BBSettingsRow(title: "退出登录", systemImage: "rectangle.portrait.and.arrow.right", isDestructive: true) {}
        }
    }
    .padding(16)
    .background(Color.bbBackground)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    VStack(spacing: 8) {
        BBSectionHeader(title: "通用")
        BBCardSection {
            BBSettingsRow(title: "深色模式", systemImage: "moon", value: "跟随系统", showsChevron: true) {}
            BBRowDivider()
            BBSettingsRow(title: "退出登录", systemImage: "rectangle.portrait.and.arrow.right", isDestructive: true) {}
        }
    }
    .padding(16)
    .background(Color.bbBackground)
    .preferredColorScheme(.dark)
}
