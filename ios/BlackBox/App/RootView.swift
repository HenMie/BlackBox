import SwiftUI

/// 根视图:先确定服务器地址,再按登录态分流(P0 → F0)。
/// 深色模式三档(P8)在这里统一生效:`bb.appearanceMode` 改变即全 App 切换。
struct RootView: View {
    @State private var appState: AppState?
    /// 已保存地址非法:显式报错,不静默回退(IOS-07)。
    @State private var savedEndpointError: (raw: String, error: AppConfiguration.ConfigurationError)?
    /// 需要先选服务器(Prod 首次启动 / 构建无默认地址)。
    @State private var setupContext: ServerSetupContext?
    /// 已确认的服务器地址;变即重建 AppState(地址切换按服务器隔离会话与缓存)。
    @State private var resolvedServer: URL?
    @Environment(\.scenePhase) private var scenePhase
    @AppStorage(AppearanceMode.storageKey) private var appearanceMode = AppearanceMode.system.rawValue
    /// 用户保存的服务器地址(Prod 用独立键;Dev 沿用 bb.customApiBaseURL)。
    @AppStorage(ServerEndpointStore.lane.savedURLKey) private var savedServerURL: String?
    /// Prod 首次启动的确认标记。
    @AppStorage(ServerEndpointStore.lane.setupCompletionKey) private var setupCompleted = false

    var body: some View {
        routed
            .preferredColorScheme(AppearanceMode.current(appearanceMode).colorScheme)
            .task(id: launchRouteID) { resolveLaunchRoute() }
            .onChange(of: scenePhase) { _, phase in
                appState?.handleScenePhase(phase)
            }
    }

    /// 分流输入变化(保存地址 / 首次确认标记)时重新分流,等同于切换服务器。
    private var launchRouteID: String {
        "\(savedServerURL ?? "")|\(setupCompleted)|\(resolvedServer?.absoluteString ?? "")"
    }

    private func resolveLaunchRoute() {
        let bakedIn = AppConfiguration.defaultEndpoint()
        let policy = ServerAddressPolicy(
            lane: ServerEndpointStore.lane,
            plistAllowsInsecureLocalAPI: bakedIn.allowsInsecureLocalAPI
        )
        let inputs = ServerLaunchInputs(
            saved: ServerEndpointStore.classify(rawValue: savedServerURL, policy: policy),
            bakedIn: bakedIn,
            hasCompletedSetup: ServerEndpointStore.hasCompletedSetup(),
            requiresExplicitSetup: ServerLaunchRouter.requiresExplicitSetup
        )

        switch ServerLaunchRouter.decide(inputs) {
        case let .useServer(url):
            savedEndpointError = nil
            setupContext = nil
            start(url)
        case let .showSetup(context):
            savedEndpointError = nil
            setupContext = context
            resolvedServer = nil
            appState = nil
        case let .savedEndpointInvalid(raw, error):
            setupContext = nil
            resolvedServer = nil
            appState = nil
            savedEndpointError = (raw, error)
        }
    }

    /// 地址确定后才创建 AppState(client 指向该地址;token 与缓存按 ServerIdentity 隔离)。
    private func start(_ baseURL: URL) {
        guard resolvedServer != baseURL else { return }
        resolvedServer = baseURL
        appState = nil
        let state = AppState(client: .init(baseURL: baseURL))
        appState = state
        Task {
            guard resolvedServer == baseURL else { return }
            await state.start()
        }
    }

    /// 独立设置页确认地址:写入已保存地址并继续启动(标记已由设置页落地)。
    private func confirmSetup(_ url: URL) {
        ServerEndpointStore.save(url)
        setupContext = nil
        start(url)
    }

    /// 非法保存值:清除后重新进入独立设置页(Prod 仍要求确认,Dev 直接沿用默认地址)。
    /// 连首次确认标记一起清,否则 Prod 会拿构建默认地址直接进登录页,不再给用户选择。
    private func discardInvalidSavedValue() {
        ServerEndpointStore.resetSetup()
        savedEndpointError = nil
        resolveLaunchRoute()
    }

    @ViewBuilder
    private var routed: some View {
        if let savedEndpointError {
            ContentUnavailableView {
                Label("服务器配置无效", systemImage: "exclamationmark.triangle")
            } description: {
                Text(savedEndpointError.error.errorDescription ?? "保存的服务器地址无法使用")
            } actions: {
                Button("重新设置服务器地址") { discardInvalidSavedValue() }
            }
        } else if let setupContext {
            ServerSetupView(context: setupContext, onConfirm: confirmSetup)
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
        // 按服务器地址区分 identity:切服后重建视图树,不沿用上一台服务器的 @State。
        let identified = content.id(appState.client.baseURL.absoluteString)
        if let container = appState.modelContainer {
            identified.modelContainer(container)
        } else {
            identified
        }
    }
}

#Preview {
    RootView()
}
