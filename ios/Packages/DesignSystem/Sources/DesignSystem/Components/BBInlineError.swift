import SwiftUI

/// 行内错误条(设计基调 §2:错误 = 图标 + 文案,不靠颜色单通道)。
public struct BBInlineError: View {
    let message: String

    public init(_ message: String) {
        self.message = message
    }

    public var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 8) {
            Image(systemName: "exclamationmark.circle.fill")
            Text(message)
                .font(.bbCaption)
                .fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: 0)
        }
        .foregroundStyle(Color.bbDanger)
        .padding(.horizontal, 12)
        .padding(.vertical, 10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(
            Color.bbDanger.opacity(0.08),
            in: RoundedRectangle(cornerRadius: 10, style: .continuous)
        )
        .accessibilityElement(children: .combine)
        .accessibilityLabel("错误：\(message)")
    }
}

#Preview("浅色") {
    VStack(spacing: 12) {
        BBInlineError("邮箱或密码不对")
        BBInlineError("网络好像断了，稍后再试。这是一条比较长的错误文案，用来验证多行折行表现。")
    }
    .padding()
    .background(Color.bbBackground)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    VStack(spacing: 12) {
        BBInlineError("邮箱或密码不对")
        BBInlineError("网络好像断了，稍后再试。这是一条比较长的错误文案，用来验证多行折行表现。")
    }
    .padding()
    .background(Color.bbBackground)
    .preferredColorScheme(.dark)
}
