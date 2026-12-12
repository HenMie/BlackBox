import SwiftUI

/// 气泡归属:我的 / TA 的。
public enum BBBubbleStyle: Sendable {
    case outgoing
    case incoming
}

/// 聊天气泡(设计基调 §4,本波先建好,波 3 消息流使用):
/// - 我的:主色淡染底(浅色 15% / 深色 20%)+ 墨灰文字
/// - TA 的:暖白纯色(深色用卡片色)+ 墨灰文字,消息流不用玻璃
/// - 18pt 连续圆角,正文 17pt + 约 1.45 行高
public struct BBBubble: View {
    let text: String
    let style: BBBubbleStyle

    @Environment(\.colorScheme) private var colorScheme

    public init(_ text: String, style: BBBubbleStyle) {
        self.text = text
        self.style = style
    }

    public var body: some View {
        Text(text)
            .bbMessageTextStyle()
            .foregroundStyle(Color.bbInk)
            .fixedSize(horizontal: false, vertical: true)
            .padding(.horizontal, 14)
            .padding(.vertical, 10)
            .background(
                background,
                in: RoundedRectangle(cornerRadius: 18, style: .continuous)
            )
            .overlay {
                // TA 的暖白气泡在暖米白底上需要一圈发丝线托住边缘;
                // 我的淡染气泡自带色块,不需要。
                if style == .incoming {
                    RoundedRectangle(cornerRadius: 18, style: .continuous)
                        .strokeBorder(Color.bbSeparator, lineWidth: 0.5)
                }
            }
    }

    private var background: Color {
        switch style {
        case .outgoing:
            Color.bbAccentTint(for: colorScheme)
        case .incoming:
            Color.bbCard
        }
    }
}

#Preview("浅色") {
    VStack(alignment: .leading, spacing: 12) {
        BBBubble("今天过得怎么样?", style: .incoming)
        BBBubble("还不错,下午喝了一杯杏茶。长一点的消息看看折行和 1.45 行高的阅读感是不是舒服。", style: .outgoing)
    }
    .padding()
    .background(Color.bbBackground)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    VStack(alignment: .leading, spacing: 12) {
        BBBubble("今天过得怎么样?", style: .incoming)
        BBBubble("还不错,下午喝了一杯杏茶。长一点的消息看看折行和 1.45 行高的阅读感是不是舒服。", style: .outgoing)
    }
    .padding()
    .background(Color.bbBackground)
    .preferredColorScheme(.dark)
}
