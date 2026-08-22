import SwiftUI

/// 空状态(设计基调 §6/§8):SF Symbol 图标(默认 sparkles,后续换细线条插画)
/// + 一句话文案 + 可选行动按钮。图标浓度纪律沿用 ✦ 签名位:透明度 ≤20%,
/// 尺寸小,不做主视觉。禁止用 emoji 当页面文案。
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
                .font(.system(size: 28, weight: .light))
                .foregroundStyle(Color.bbAccent.opacity(0.18))
            Text(title)
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
                .multilineTextAlignment(.center)
            if let message {
                Text(message)
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .multilineTextAlignment(.center)
            }
            if let actionTitle, let action {
                Button(actionTitle, action: action)
                    .font(.bbListTitle)
                    .foregroundStyle(Color.bbAccent)
                    .padding(.top, 6)
            }
        }
        .padding(32)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Color.bbBackground)
        .accessibilityElement(children: .contain)
    }
}

#Preview("浅色") {
    BBEmptyState(
        title: "这里还空着,TA 在等你",
        message: "去创建你的第一个伙伴吧",
        actionTitle: "创建伙伴"
    ) {}
    .preferredColorScheme(.light)
}

#Preview("深色") {
    BBEmptyState(
        title: "这里还空着,TA 在等你",
        message: "去创建你的第一个伙伴吧",
        actionTitle: "创建伙伴"
    ) {}
    .preferredColorScheme(.dark)
}
