import SwiftUI

/// 轻量 Toast(P10:仅用于轻量反馈,不打断;成功/失败提示都用它)。
/// 胶囊卡片浮在内容上方,自动消失;尊重减弱动效(装饰性动画降级为淡入淡出)。
public struct BBToast: View {
    let message: String
    let isError: Bool

    public init(_ message: String, isError: Bool = false) {
        self.message = message
        self.isError = isError
    }

    public var body: some View {
        Label(message, systemImage: isError ? "exclamationmark.circle" : "checkmark.circle")
            .font(.bbCaption)
            .foregroundStyle(isError ? Color.bbDanger : Color.bbInk)
            .padding(.horizontal, 16)
            .padding(.vertical, 10)
            .background(
                Color.bbCard,
                in: Capsule()
            )
            .shadow(color: Color.bbInk.opacity(0.08), radius: 8, y: 2)
            .accessibilityElement(children: .combine)
    }
}

private struct BBToastModifier: ViewModifier {
    @Binding var message: BBToastMessage?
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    func body(content: Content) -> some View {
        content
            .overlay(alignment: .top) {
                if let message {
                    BBToast(message.text, isError: message.isError)
                        .padding(.top, 8)
                        .transition(reduceMotion ? .opacity : .move(edge: .top).combined(with: .opacity))
                }
            }
            .animation(reduceMotion ? .easeInOut(duration: 0.15) : .spring(duration: 0.3), value: message != nil)
            .onChange(of: message) { _, newValue in
                guard newValue != nil else { return }
                Task { @MainActor in
                    try? await Task.sleep(for: .seconds(2.4))
                    // 只清掉同一条,避免把后到的 toast 提前关掉
                    if message == newValue { message = nil }
                }
            }
    }
}

/// Toast 内容载体(可比较,避免新 toast 被旧定时器误清)。
public struct BBToastMessage: Equatable, Sendable {
    public let text: String
    public let isError: Bool

    public init(_ text: String, isError: Bool = false) {
        self.text = text
        self.isError = isError
    }
}

public extension View {
    /// 顶部 toast 浮层;把 `message` 置为非 nil 即展示,约 2.4s 自动消失。
    func bbToast(_ message: Binding<BBToastMessage?>) -> some View {
        modifier(BBToastModifier(message: message))
    }
}

#Preview("浅色") {
    VStack(spacing: 16) {
        BBToast("已删除")
        BBToast("没保存成功,稍后再试", isError: true)
    }
    .padding()
    .frame(maxWidth: .infinity, maxHeight: .infinity)
    .background(Color.bbBackground)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    VStack(spacing: 16) {
        BBToast("已删除")
        BBToast("没保存成功,稍后再试", isError: true)
    }
    .padding()
    .frame(maxWidth: .infinity, maxHeight: .infinity)
    .background(Color.bbBackground)
    .preferredColorScheme(.dark)
}
