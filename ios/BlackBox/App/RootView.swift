import SwiftUI
import SwiftData

/// 根视图:按登录态分流(P0 → F0)。
/// 深色模式三档(P8)在这里统一生效:`bb.appearanceMode` 改变即全 App 切换。
struct RootView: View {
    @State private var appState = AppState()
    @Environment(\.scenePhase) private var scenePhase
    @AppStorage(AppearanceMode.storageKey) private var appearanceMode = AppearanceMode.system.rawValue

    var body: some View {
        routed
            .environment(appState)
            .environment(appState.avatarImages)
            .preferredColorScheme(AppearanceMode.current(appearanceMode).colorScheme)
            .task { await appState.start() }
            .onChange(of: scenePhase) { _, phase in
                appState.handleScenePhase(phase)
            }
    }

    @ViewBuilder
    private var routed: some View {
        let content = Group {
            switch appState.authState {
            case .checking:
                SplashView()
            case let .unauthenticated(sessionExpired):
                LoginView(sessionExpired: sessionExpired, prefilledEmail: appState.lastLoginEmail)
            case .authenticated:
                MainTabView()
            }
        }
        if let container = appState.modelContainer {
            content.modelContainer(container)
        } else {
            content
        }
    }
}

#Preview {
    RootView()
}
