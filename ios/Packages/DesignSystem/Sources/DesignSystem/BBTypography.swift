import SwiftUI

/// 排版 token(设计基调 §3)。
/// 全部映射到系统动态字体层级,天然支持动态字体(无障碍硬要求);
/// 数字场景另行叠加 `.monospacedDigit()`(等宽数字,避免跳动)。
public extension Font {
    /// 消息正文:17pt regular(= .body)。
    static var bbMessage: Font { .body }
    /// 列表标题(会话名等):16pt medium(= .callout medium)。
    static var bbListTitle: Font { .callout.weight(.medium) }
    /// 辅助信息(时间、消耗、记忆提示):13pt(= .footnote),配 bbSubtext 使用。
    static var bbCaption: Font { .footnote }
    /// 大标题(伙伴主页名字等):28pt semibold(= .title semibold),少用。
    static var bbLargeTitle: Font { .title.weight(.semibold) }
}

/// 消息正文样式:17pt regular + 约 1.45 行高(.body 自然行高约 1.29,
/// 补 3pt 间距;随动态字体按 .body 比例缩放)。
public struct BBMessageTextStyle: ViewModifier {
    @ScaledMetric(relativeTo: .body) private var lineSpacing: CGFloat = 3

    public init() {}

    public func body(content: Content) -> some View {
        content
            .font(.bbMessage)
            .lineSpacing(lineSpacing)
    }
}

public extension View {
    /// 应用消息正文样式(17pt + 约 1.45 行高)。
    func bbMessageTextStyle() -> some View {
        modifier(BBMessageTextStyle())
    }
}
