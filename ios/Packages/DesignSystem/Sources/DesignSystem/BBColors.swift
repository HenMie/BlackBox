import SwiftUI

/// 颜色 token,全部取值自《设计基调 v1.0》(tmp/ios-app-design-language.md)。
/// light/dark 双值定义在 Resources/Colors.xcassets,此处只做语义化命名。
public extension Color {
    /// 主背景:暖米白 #FAF7F2 / 暖深灰 #1C1A17(非纯黑)。
    static let bbBackground = Color("bbBackground", bundle: .module)
    /// 卡片 / TA 气泡:暖白 #FFFFFF / #26231F。
    static let bbCard = Color("bbCard", bundle: .module)
    /// 主色杏茶:#C96F4A / 深色提亮一档 #D98F6B。
    static let bbAccent = Color("bbAccent", bundle: .module)
    /// 辅色苔绿 #7A8B6F:少量用于成功 / 在线等状态。
    static let bbMoss = Color("bbMoss", bundle: .module)
    /// 正文墨灰 #2B2622 / #EDE8E0。
    static let bbInk = Color("bbInk", bundle: .module)
    /// 次要文字灰褐 #8A8078 / #9A9188(时间、消耗、记忆提示等元信息专用)。
    static let bbSubtext = Color("bbSubtext", bundle: .module)
    /// 分隔线 #E8E2D9,几乎看不见,只起节奏作用;深色为衍生值。
    static let bbSeparator = Color("bbSeparator", bundle: .module)
    /// 主色之上的文字 / 图标:浅色系暖白,深色系深灰。
    static let bbOnAccent = Color("bbOnAccent", bundle: .module)
    /// 语义错误色:压低饱和的陶红。设计基调只规定"错误一色、饱和度压低一档"
    /// 未给定值,此为衍生值;且永远与图标 + 文案同现,不做单通道。
    static let bbDanger = Color("bbDanger", bundle: .module)

    /// 主色淡染底(我的气泡、无图头像兜底):浅色 15% / 深色 20% 透明度。
    static func bbAccentTint(for scheme: ColorScheme) -> Color {
        bbAccent.opacity(scheme == .dark ? 0.2 : 0.15)
    }
}
