import SwiftUI
import SwiftData

/// 根视图:按登录态分流(P0 → F0)。
/// 深色模式三档(P8)在这里统一生效:`bb.appearanceMode` 改变即全 App 切换。
struct RootView: View {
    @State private var appState: AppState?
    @State private var configurationError: String?
    @Environment(\.scenePhase) private var scenePhase
    @AppStorage(AppearanceMode.storageKey) private var appearanceMode = AppearanceMode.system.rawValue
    /// DEBUG 自定义服务器地址:值一变即重建 AppState(client 指向新地址)。
    #if DEBUG
    @AppStorage(CustomServerStore.storageKey) private var customServerURL: String?
    #endif

    var body: some View {
        routed
            .preferredColorScheme(AppearanceMode.current(appearanceMode).colorScheme)
            .task(id: configuredServer) { await startConfiguredApp() }
            .onChange(of: scenePhase) { _, phase in
                appState?.handleScenePhase(phase)
            }
    }

    private var configuredServer: String? {
        #if DEBUG
        customServerURL
        #else
        nil
        #endif
    }

    private func startConfiguredApp() async {
        appState = nil
        configurationError = nil
        do {
            let configuration = try AppConfiguration.load()
            let baseURL = try CustomServerStore.effectiveBaseURL(fallback: configuration.apiBaseURL)
            let state = AppState(client: .init(baseURL: baseURL))
            appState = state
            await state.start()
        } catch {
            configurationError = error.localizedDescription
        }
    }

    @ViewBuilder
    private var routed: some View {
        if let configurationError {
            ContentUnavailableView {
                Label("服务器配置无效", systemImage: "exclamationmark.triangle")
            } description: {
                Text(configurationError)
            } actions: {
                #if DEBUG
                Button("恢复默认服务器") { CustomServerStore.clear() }
                #endif
            }
        } else if let appState {
            accountContent(appState)
                .environment(appState)
                .environment(appState.avatarImages)
        } else {
            SplashView()
        }
    }

    @ViewBuilder
    private func accountContent(_ appState: AppState) -> some View {
        let content = Group {
            switch appState.authState {
            case .checking:
                SplashView()
            case let .unauthenticated(sessionExpired):
                LoginView(sessionExpired: sessionExpired, prefilledEmail: appState.lastLoginEmail)
            case .authenticated:
                MainTabView()
            case let .failed(message):
                ContentUnavailableView {
                    Label("暂时无法打开", systemImage: "exclamationmark.triangle")
                } description: {
                    Text(message)
                } actions: {
                    Button("重试") { Task { await appState.start() } }
                }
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
