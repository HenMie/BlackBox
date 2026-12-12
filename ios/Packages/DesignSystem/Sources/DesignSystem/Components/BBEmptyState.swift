import SwiftUI

/// 空状态(设计基调):SF Symbol 细线条符号(默认 sparkles)
/// + 一句话文案 + 可选行动按钮(≥44pt 命中区)。图标透明度 ≤20%, 不做主视觉。
public struct BBEmptyState: View {
    /// SF Symbol 名称(不是 emoji / 文本符号)。
    let symbol: String
    let title: String
    let message: String?
    let actionTitle: String?
    let action: (() -> Void)?

    public init(
        symbol: String = "sparkles",
        title: String,
        message: String? = nil,
        actionTitle: String? = nil,
        action: (() -> Void)? = nil
    ) {
        self.symbol = symbol
        self.title = title
        self.message = message
        self.actionTitle = actionTitle
        self.action = action
    }

    public var body: some View {
        VStack(spacing: 14) {
            Image(systemName: symbol)
                .font(.title.weight(.light))
                .foregroundStyle(Color.bbAccent.opacity(0.18))
                .accessibilityHidden(true)
            Text(title)
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
                .multilineTextAlignment(.center)
                .fixedSize(horizontal: false, vertical: true)
            if let message, !message.isEmpty {
                Text(message)
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .multilineTextAlignment(.center)
                    .fixedSize(horizontal: false, vertical: true)
            }
            if let actionTitle, let action {
                Button(actionTitle, action: action)
                    .font(.bbListTitle)
                    .foregroundStyle(Color.bbAccent)
                    .padding(.horizontal, 16)
                    .frame(minWidth: 44, minHeight: 44)
                    .contentShape(Rectangle())
                    .padding(.top, 2)
            }
        }
        .padding(32)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .accessibilityElement(children: .contain)
    }
}

#Preview("浅色") {
    BBEmptyState(
        title: "这里还空着，TA 在等你",
        message: "去创建你的第一个伙伴吧",
        actionTitle: "创建伙伴"
    ) {}
    .background(Color.bbBackground)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    BBEmptyState(
        title: "这里还空着，TA 在等你",
        message: "去创建你的第一个伙伴吧",
        actionTitle: "创建伙伴"
    ) {}
    .background(Color.bbBackground)
    .preferredColorScheme(.dark)
}
