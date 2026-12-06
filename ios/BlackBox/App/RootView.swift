import SwiftUI
import DesignSystem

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
    @State private var showServerSheet = false
    /// 冷启动时 `.onOpenURL` 可能先于 `AppState` 创建触发，暂存待 `start` 后移交。
    @State private var queuedExternalURL: URL?
    @Environment(\.scenePhase) private var scenePhase
    @AppStorage(AppearanceMode.storageKey) private var appearanceMode = AppearanceMode.system.rawValue
    /// 用户保存的服务器地址(Prod 用独立键;Dev 沿用 bb.customApiBaseURL)。
    @AppStorage(ServerEndpointStore.lane.savedURLKey) private var savedServerURL: String?
    /// Prod 首次启动的确认标记。
    @AppStorage(ServerEndpointStore.lane.setupCompletionKey) private var setupCompleted = false

    var body: some View {
        routed
            .tint(Color.bbAccent)
            .preferredColorScheme(AppearanceMode.current(appearanceMode).colorScheme)
            .task(id: launchRouteID) { resolveLaunchRoute() }
            .onChange(of: scenePhase) { _, phase in
                appState?.handleScenePhase(phase)
            }
            .onOpenURL { url in
                handleIncomingURL(url)
            }
            .sheet(isPresented: $showServerSheet) {
                ServerAddressSheet(
                    defaultURL: AppConfiguration.defaultEndpoint().url,
                    savedRaw: savedServerURL
                )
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
        if let queued = queuedExternalURL {
            queuedExternalURL = nil
            state.handleIncomingURL(queued)
        }
        appState = state
        Task {
            guard resolvedServer == baseURL else { return }
            await state.start()
        }
    }

    private func handleIncomingURL(_ url: URL) {
        if let appState {
            appState.handleIncomingURL(url)
        } else {
            queuedExternalURL = url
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
            VStack(spacing: 16) {
                BBEmptyState(
                    symbol: "exclamationmark.triangle",
                    title: "服务器配置无效",
                    message: ServerAddressCopy.validationMessage(
                        for: savedEndpointError.error,
                        policy: ServerAddressPolicy.current
                    )
                )
                BBPrimaryButton("重新设置服务器地址") {
                    discardInvalidSavedValue()
                }
                .padding(.horizontal, 48)
                .bbReadableWidth(520)
                .padding(.bottom, 72)
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .bbPaperBackdrop()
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
                VStack(spacing: 12) {
                    BBEmptyState(
                        symbol: "exclamationmark.triangle",
                        title: "暂时无法打开",
                        message: message
                    )
                    BBPrimaryButton("重试") {
                        Task { await appState.start() }
                    }
                    .padding(.horizontal, 48)
                    .bbReadableWidth(520)

                    Button {
                        showServerSheet = true
                    } label: {
                        Text("修改服务器地址")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbAccent)
                            .frame(minWidth: 44, minHeight: 44)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)

                    Button(role: .destructive) {
                        Task { await appState.signOutLocally() }
                    } label: {
                        Text("退出当前账号")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                            .frame(minWidth: 44, minHeight: 44)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .padding(.bottom, 48)
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .bbPaperBackdrop()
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
