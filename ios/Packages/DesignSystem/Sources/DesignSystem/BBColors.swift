import SwiftUI

enum DesignSystemResources {
    static var bundle: Bundle { .module }
}

/// 颜色 token 与 iOS 26/27 材质 / 布局基础修饰器。
/// light / dark 及 high-contrast 四象限定值位于 Resources/Colors.xcassets。
public extension Color {
    /// 主背景:暖米白 #FAF7F2 / 暖深灰 #1C1A17(非纯黑)。
    static let bbBackground = Color("bbBackground", bundle: .module)
    /// 卡片 / TA 气泡:暖白 #FFFFFF / #26231F。
    static let bbCard = Color("bbCard", bundle: .module)
    /// 主色杏茶:#A95536 / 深色 #D98F6B；浅色文字与主按钮满足 AA 对比度。
    static let bbAccent = Color("bbAccent", bundle: .module)
    /// 辅色苔绿 #7A8B6F:少量用于成功 / 在线等状态。
    static let bbMoss = Color("bbMoss", bundle: .module)
    /// 正文墨灰 #2B2622 / #EDE8E0。
    static let bbInk = Color("bbInk", bundle: .module)
    /// 次要文字灰褐 #635B55 / #ADA49B，在纸面、卡片与表单分组底色上留足 AA 抗锯齿余量。
    static let bbSubtext = Color("bbSubtext", bundle: .module)
    /// 分隔线 #E8E2D9,几乎看不见,只起节奏作用;高对比度自动加深。
    static let bbSeparator = Color("bbSeparator", bundle: .module)
    /// 主色之上的文字 / 图标:浅色系暖白,深色系暖深灰。
    static let bbOnAccent = Color("bbOnAccent", bundle: .module)
    /// 语义错误色:压低饱和的陶红，永远与图标 + 文案同现,不做单通道。
    static let bbDanger = Color("bbDanger", bundle: .module)

    /// 主色淡染底(我的气泡、无图头像兜底):浅色 15% / 深色 20% 透明度。
    static func bbAccentTint(for scheme: ColorScheme) -> Color {
        bbAccent.opacity(scheme == .dark ? 0.2 : 0.15)
    }
}

/// 悬浮 Liquid Glass 表面修饰器：遵循 iOS 26/27 材质分层纪律，
/// 开启「降低透明度」时自动退化为暖白/暖灰实色卡片 + 0.5pt 发丝线。
public struct BBFloatingGlassModifier<GlassShape: InsettableShape>: ViewModifier {
    let shape: GlassShape
    let interactive: Bool
    @Environment(\.accessibilityReduceTransparency) private var reduceTransparency

    public init(shape: GlassShape, interactive: Bool = false) {
        self.shape = shape
        self.interactive = interactive
    }

    public func body(content: Content) -> some View {
        if reduceTransparency {
            content
                .background(Color.bbCard, in: shape)
                .overlay {
                    shape.strokeBorder(Color.bbSeparator, lineWidth: 0.5)
                }
        } else {
            content
                .glassEffect(interactive ? .regular.interactive() : .regular, in: shape)
        }
    }
}

/// 可读宽度居中容器：在 iPad 与 iOS 27 可自由缩放宽窗口下约束内容宽度，
/// 避免手机单列布局横向拉满。
public struct BBReadableWidthModifier: ViewModifier {
    let maxWidth: CGFloat

    public init(maxWidth: CGFloat) {
        self.maxWidth = maxWidth
    }

    public func body(content: Content) -> some View {
        content
            .frame(maxWidth: maxWidth)
            .frame(maxWidth: .infinity)
    }
}

public extension View {
    /// 纯色纸面背景（对齐 DESIGN.md「底层是纯色纸面」），避免半透明渐变导致底色漂移与对比度误判。
    func bbPaperBackdrop() -> some View {
        background(Color.bbBackground.ignoresSafeArea())
    }

    /// 标准暖纸卡片表面：纯色暖白底 + 0.5pt 发丝线内描边 + `.containerShape` 同心圆角声明。
    func bbCardSurface(cornerRadius: CGFloat = 16) -> some View {
        let shape = RoundedRectangle(cornerRadius: cornerRadius, style: .continuous)
        return background(Color.bbCard, in: shape)
            .overlay {
                shape.strokeBorder(Color.bbSeparator, lineWidth: 0.5)
            }
            .containerShape(.rect(cornerRadius: cornerRadius, style: .continuous))
    }

    /// 悬浮控制层 Liquid Glass（圆角矩形）。严禁用于正文内容卡片与消息流。
    func bbFloatingGlass(cornerRadius: CGFloat = 24, interactive: Bool = false) -> some View {
        modifier(BBFloatingGlassModifier(
            shape: RoundedRectangle(cornerRadius: cornerRadius, style: .continuous),
            interactive: interactive
        ))
    }

    /// 悬浮控制层 Liquid Glass（胶囊形，用于 Toast、贴纸推荐条等轻浮层）。
    func bbFloatingGlassCapsule(interactive: Bool = false) -> some View {
        modifier(BBFloatingGlassModifier(shape: Capsule(), interactive: interactive))
    }

    /// 约束宽屏/iPad 下的居中可读宽度（默认 760pt；聚焦表单推荐 520pt）。
    func bbReadableWidth(_ maxWidth: CGFloat = 760) -> some View {
        modifier(BBReadableWidthModifier(maxWidth: maxWidth))
    }
}
