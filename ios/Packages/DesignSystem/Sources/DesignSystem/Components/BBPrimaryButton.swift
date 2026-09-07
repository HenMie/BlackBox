import SwiftUI

/// 主按钮(设计基调 §4):杏茶实心胶囊,带加载态;禁用 / 加载时降不透明度。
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

    public var body: some View {
        Button(action: action) {
            ZStack {
                Text(title)
                    .font(.headline)
                    .opacity(isLoading ? 0 : 1)
                if isLoading {
                    ProgressView()
                        .tint(Color.bbOnAccent)
                }
            }
            .frame(maxWidth: .infinity)
            .frame(height: 50)
            .foregroundStyle(Color.bbOnAccent)
            .background(Color.bbAccent, in: Capsule())
            // Disabled controls remain contrast-safe; the disabled trait and hit testing
            // provide the state cue without washing white text into the background.
            .opacity(isLoading ? 0.75 : 1)
        }
        .disabled(isDisabled || isLoading)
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
