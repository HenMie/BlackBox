import SwiftUI

/// 轻量 Toast(仅用于轻量反馈,不打断;成功/失败提示都用它)。
/// 采用原生 Liquid Glass 胶囊(降低透明度时自动退化为暖白卡片 + 发丝线),
/// 支持 VoiceOver 主动播报、轻触关闭与减弱动态效果降级。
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
            .multilineTextAlignment(.center)
            .padding(.horizontal, 16)
            .padding(.vertical, 10)
            .frame(minHeight: 44)
            .bbFloatingGlassCapsule(interactive: true)
            .accessibilityElement(children: .combine)
            .accessibilityLabel(isError ? "提示错误，\(message)" : message)
    }
}

private struct BBToastModifier: ViewModifier {
    @Binding var message: BBToastMessage?
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var dismissTask: Task<Void, Never>?

    func body(content: Content) -> some View {
        content
            .overlay(alignment: .top) {
                if let message {
                    Button {
                        dismissTask?.cancel()
                        self.message = nil
                    } label: {
                        BBToast(message.text, isError: message.isError)
                    }
                    .buttonStyle(.plain)
                    .accessibilityHint("点按关闭提示")
                    .padding(.top, 8)
                    .padding(.horizontal, 16)
                    .transition(reduceMotion ? .opacity : .move(edge: .top).combined(with: .opacity))
                }
            }
            .animation(reduceMotion ? .easeInOut(duration: 0.15) : .spring(duration: 0.3), value: message != nil)
            .onChange(of: message) { _, newValue in
                dismissTask?.cancel()
                guard let newValue else { return }
                AccessibilityNotification.Announcement(newValue.text).post()
                dismissTask = Task { @MainActor in
                    try? await Task.sleep(for: .seconds(newValue.isError ? 4.0 : 2.8))
                    guard !Task.isCancelled else { return }
                    if message == newValue { message = nil }
                }
            }
            .onDisappear {
                dismissTask?.cancel()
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
    /// 顶部 Liquid Glass toast 浮层;把 `message` 置为非 nil 即展示并播报,约 2.8s 自动消失或轻触关闭。
    func bbToast(_ message: Binding<BBToastMessage?>) -> some View {
        modifier(BBToastModifier(message: message))
    }
}

#Preview("浅色") {
    VStack(spacing: 16) {
        BBToast("已删除")
        BBToast("没保存成功，稍后再试", isError: true)
    }
    .padding()
    .frame(maxWidth: .infinity, maxHeight: .infinity)
    .background(Color.bbBackground)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    VStack(spacing: 16) {
        BBToast("已删除")
        BBToast("没保存成功，稍后再试", isError: true)
    }
    .padding()
    .frame(maxWidth: .infinity, maxHeight: .infinity)
    .background(Color.bbBackground)
    .preferredColorScheme(.dark)
}
