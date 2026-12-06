import SwiftUI

/// 主按钮(设计基调):杏茶实心胶囊,随 Dynamic Type 弹性增高不裁切;
/// 禁用态使用高对比中性暖灰表面(bbSeparator + bbSubtext, WCAG AA >= 4.5:1),
/// 视觉清晰可辨且不牺牲对比度。
public struct BBPrimaryButton: View {
    let title: String
    let isLoading: Bool
    let isDisabled: Bool
    let action: () -> Void

    public init(
        _ title: String,
        isLoading: Bool = false,
        isDisabled: Bool = false,
        action: @escaping () -> Void
    ) {
        self.title = title
        self.isLoading = isLoading
        self.isDisabled = isDisabled
        self.action = action
    }

    private var showsDisabledSurface: Bool {
        isDisabled && !isLoading
    }

    public var body: some View {
        Button(action: action) {
            ZStack {
                Text(title)
                    .font(.headline)
                    .multilineTextAlignment(.center)
                    .fixedSize(horizontal: false, vertical: true)
                    .opacity(isLoading ? 0 : 1)
                if isLoading {
                    ProgressView()
                        .tint(Color.bbOnAccent)
                }
            }
            .padding(.horizontal, 20)
            .padding(.vertical, 13)
            .frame(maxWidth: .infinity, minHeight: 50)
            .foregroundStyle(showsDisabledSurface ? Color.bbSubtext : Color.bbOnAccent)
            .background(showsDisabledSurface ? Color.bbSeparator : Color.bbAccent, in: Capsule())
            .opacity(isLoading ? 0.8 : 1)
        }
        .buttonStyle(.plain)
        .disabled(isDisabled || isLoading)
        .accessibilityLabel(title)
        .accessibilityHint(isLoading ? "进行中" : "")
    }
}

#Preview("浅色") {
    VStack(spacing: 16) {
        BBPrimaryButton("登录") {}
        BBPrimaryButton("登录", isLoading: true) {}
        BBPrimaryButton("登录", isDisabled: true) {}
    }
    .padding()
    .background(Color.bbBackground)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    VStack(spacing: 16) {
        BBPrimaryButton("登录") {}
        BBPrimaryButton("登录", isLoading: true) {}
        BBPrimaryButton("登录", isDisabled: true) {}
    }
    .padding()
    .background(Color.bbBackground)
    .preferredColorScheme(.dark)
}
