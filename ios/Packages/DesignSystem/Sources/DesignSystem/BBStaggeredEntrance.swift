import SwiftUI

/// 区块错落入场:透明度 + 轻微上浮,按次序延迟 50ms;减弱动效下瞬时到位。
/// 全 app 页面/区块首次出现的统一笔法(设计基调:动效是呼吸,不是表演)。
public struct BBStaggeredEntrance: ViewModifier {
    let appeared: Bool
    let order: Int
    let reduceMotion: Bool

    public init(appeared: Bool, order: Int, reduceMotion: Bool) {
        self.appeared = appeared
        self.order = order
        self.reduceMotion = reduceMotion
    }

    public func body(content: Content) -> some View {
        content
            .opacity(reduceMotion || appeared ? 1 : 0)
            .offset(y: reduceMotion || appeared ? 0 : 14)
            .animation(
                reduceMotion ? nil : .spring(duration: 0.5).delay(0.05 * Double(order)),
                value: appeared
            )
    }
}

public extension View {
    /// 错落入场:`appeared` 置真时从 14pt 下浮位置淡入归位,按 `order` 依次延迟。
    /// 用法:页面持一个 `@State appeared = false`,根视图 `.onAppear { appeared = true }`。
    func bbStaggeredEntrance(appeared: Bool, order: Int, reduceMotion: Bool) -> some View {
        modifier(BBStaggeredEntrance(appeared: appeared, order: order, reduceMotion: reduceMotion))
    }
}
