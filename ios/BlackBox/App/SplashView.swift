import SwiftUI
import DesignSystem

/// P0 启动页:极淡 ✦,只覆盖登录态检查的极短窗口,不做人造延迟。
struct SplashView: View {
    var body: some View {
        Text("✦")
            .font(.system(size: 32))
            .foregroundStyle(Color.bbAccent.opacity(0.18))
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(Color.bbBackground.ignoresSafeArea())
    }
}

#Preview("浅色") {
    SplashView().preferredColorScheme(.light)
}

#Preview("深色") {
    SplashView().preferredColorScheme(.dark)
}
