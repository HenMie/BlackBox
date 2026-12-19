import Foundation
import Network
import OSLog
import SwiftUI
import SwiftData
import Networking
import Persistence

private final class ReachabilityMonitor: @unchecked Sendable {
    private let monitor: NWPathMonitor

    init(queue: DispatchQueue, onChange: @escaping @Sendable (Bool) -> Void) {
        let monitor = NWPathMonitor()
        self.monitor = monitor
        monitor.pathUpdateHandler = { path in
            onChange(path.status == .satisfied)
        }
        monitor.start(queue: queue)
    }

    deinit {
        monitor.cancel()
    }
}

/// App 级状态:启动分流(F0)与登录失效处理(F8)。
/// 只持有一个 BlackBoxClient 实例,全 App 共享(内部含 token 生命周期与 SSE 重连)。
@Observable
@MainActor
final class AppState {
    enum AuthState: Equatable {
        /// 启动检查中(显示启动页)。
        case checking
        /// 未登录;sessionExpired = true 表示"登录已过期被退回"(F8),登录页顶部要多一行说明。
        case unauthenticated(sessionExpired: Bool)
        case authenticated
        case failed(message: String)
    }

    private(set) var authState: AuthState = .checking
    /// 最近一次 refresh 失败的稳定错误码(auth_session_revoked /
    /// auth_account_disabled 等),仅用于登录页文案映射,不含敏感细节。
    private(set) var sessionRevocationCode: String?
    /// 本机退出时清除 Keychain 凭据失败的可展示提示（供登录页显式提示，重新登录或重试清除时清空）。
    private(set) var signOutError: String?
    /// App 级网络可达性；仅用于恢复边沿，不阻止离线浏览。
    private(set) var isNetworkReachable = true
    let client: BlackBoxClient
    /// 账号身份确认后打开对应服务器/账号的缓存；登录前不读取无归属的旧缓存。
    private(set) var modelContainer: ModelContainer?
    /// 每次显式登出或本地缓存全量清理时递增，用于阻止异步草稿防抖写入把已清除的数据写回。
    private(set) var cacheGeneration: Int = 0
    /// 鉴权头像加载与内存缓存(媒体端点需 token)。
    let avatarImages: AvatarImageStore
    /// 全局身份状态(身份 × 伙伴 × 会话):当前身份 / 身份列表 / 按 user id 隔离持久化。
    let identity: IdentityStore
    private(set) var displaySettings: Components.Schemas.DisplaySettings = .init(
        chatTimestampFormat: ChatTimestampFormat.timeOnly.rawValue,
        fontScale: "md",
        themePreset: "warm_gold"
    )
    private(set) var timezoneSelection: TimezoneSelection
    private(set) var isTimezoneSyncPending: Bool

    /// 主 Tab 选择(空态"去伙伴页" / "换个身份聊"跳对话 Tab 用)。
    enum MainTab: Hashable {
        case conversations
        case characters
        /// 发现页(功能聚合:动态 / 日记 / 后续新功能)。
        case discover
        case profile
    }
    var selectedTab: MainTab = .conversations
    /// 「换个身份聊」落点:身份切换 + 会话找/建完成后,由对话 Tab 捡起并推进聊天页。
    var pendingChatOpen: ChatTarget?
    /// 外部链接（如 Bark 推送通知）落点:由对应 Tab 消费后清零;切号/登出同步清空。
    var pendingDeepLink: BlackBoxDeepLink?
    /// 动态新内容红点(轻量已读标记,不做精确未读数):feed 最新发布时间
    /// 晚于本地 last_seen 时亮;进发现页 / 打开 feed 即清除。按 user id 隔离。
    private(set) var momentsHasNew = false

    private static let logger = Logger(
        subsystem: Bundle.main.bundleIdentifier ?? "com.henmie.blackbox",
        category: "AppState"
    )
    /// 登录成功记住邮箱(下次预填,密码不记,P1 边界)。
    private static let lastEmailKey = "bb.lastLoginEmail"
    private static let timezoneSyncPendingKey = "bb.timezoneSyncPending"
    var lastLoginEmail: String? {
        UserDefaults.standard.string(forKey: Self.lastEmailKey)
    }

    private var networkMonitor: ReachabilityMonitor?
    private let networkMonitorQueue = DispatchQueue(label: "com.blackbox.network-monitor")
    private var lifecycleGeneration = 0
    private var accountTask: Task<Void, Never>?

    convenience init(configuration: AppConfiguration = .required()) {
        self.init(client: BlackBoxClient(baseURL: configuration.apiBaseURL))
    }

    /// 测试用:注入自定义 client(stub URLSession / 内存 token 存储)。
    init(client: BlackBoxClient) {
        self.client = client
        self.avatarImages = AvatarImageStore(client: client)
        self.modelContainer = nil
        self.identity = IdentityStore(client: client)
        let defaults = UserDefaults.standard
        self.timezoneSelection = TimezoneSelection.load(defaults: defaults)
        self.isTimezoneSyncPending = defaults.bool(forKey: Self.timezoneSyncPendingKey)
        identity.onSessionExpired = { [weak self] in self?.noteSessionExpired() }
        let monitor = ReachabilityMonitor(queue: networkMonitorQueue) { [weak self] reachable in
            Task { @MainActor [weak self] in
                self?.updateNetworkReachability(reachable)
            }
        }
        self.networkMonitor = monitor
    }

    /// F0 启动分流:refresh token 存在则静默续期(access token 只在内存,
    /// 冷启动必然为空,需经 refresh 恢复会话);失败按 F8 异常路径处理。
    /// 不做人造延迟,检查完成即分流(P0 ≤1s 指无网络异常的正常路径)。
    func start() async {
        lifecycleGeneration += 1
        let generation = lifecycleGeneration
        signOutError = nil
        authState = .checking
        do {
            guard try await client.session.tokenStore.currentRefreshToken() != nil else {
                guard generation == lifecycleGeneration else { return }
                authState = .unauthenticated(sessionExpired: false)
                return
            }
            try await client.session.refreshNow()
            guard generation == lifecycleGeneration, !Task.isCancelled else { return }
            await prepareAccount(generation: generation)
        } catch APIError.unauthenticated {
            guard generation == lifecycleGeneration, !Task.isCancelled else { return }
            sessionRevocationCode = await client.session.lastRefreshFailureCode
            guard generation == lifecycleGeneration else { return }
            clearVisibleAccount()
            authState = .unauthenticated(sessionExpired: true)
        } catch is CancellationError {
            return
        } catch {
            guard generation == lifecycleGeneration, !Task.isCancelled else { return }
            // 凭据保留，可显式重试；不能在账号归属未确认时打开其他账号缓存。
            authState = .failed(message: "暂时无法恢复会话，请检查网络后重试。")
        }
    }

    /// 登录 / 注册成功(同步等待账号就绪，避免登录页闪切启动页)。
    func completeLogin(email: String) async {
        lifecycleGeneration += 1
        let generation = lifecycleGeneration
        accountTask?.cancel()
        clearVisibleAccount()
        UserDefaults.standard.set(email, forKey: Self.lastEmailKey)
        sessionRevocationCode = nil
        signOutError = nil
        await prepareAccount(generation: generation)
    }

    /// 登录 / 注册成功(注册成功即登录,F1)。
    func didLogin(email: String) {
        lifecycleGeneration += 1
        let generation = lifecycleGeneration
        accountTask?.cancel()
        clearVisibleAccount()
        UserDefaults.standard.set(email, forKey: Self.lastEmailKey)
        sessionRevocationCode = nil
        signOutError = nil
        authState = .checking
        accountTask = Task { await prepareAccount(generation: generation) }
    }

    private func prepareAccount(generation: Int) async {
        await identity.load()
        guard generation == lifecycleGeneration, !Task.isCancelled else { return }
        guard let userId = identity.userId else {
            authState = .failed(message: identity.loadError ?? "无法读取账号身份，请重试。")
            return
        }
        if let user = identity.user {
            applyUser(user)
        }
        do {
            let namespace = "BlackBox-\(ServerIdentity.storageKey(for: client.baseURL))-\(userId)"
            modelContainer = try PersistenceModelContainer.makeContainer(namespace: namespace)
        } catch {
            authState = .failed(message: "无法打开本地数据，请重试。")
            return
        }
        authState = .authenticated
        if let pendingDeepLink {
            selectedTab = pendingDeepLink.targetTab
        }
        await checkMomentsUnread()
        guard generation == lifecycleGeneration, !Task.isCancelled else { return }
        await syncTimezoneIfNeeded()
    }

    /// 返回当前服务器与账号作用域下的聊天草稿存储（未登录或缓存未就绪时为 nil）。
    func chatDraftStore() -> ChatDraftStore? {
        guard let modelContainer, let userId = identity.userId else { return nil }
        return ChatDraftStore(
            container: modelContainer,
            serverKey: ServerIdentity.storageKey(for: client.baseURL),
            ownerUserId: userId
        )
    }

    private func clearChatDrafts() {
        chatDraftStore()?.removeAllForOwner()
    }

    private func clearVisibleAccount() {
        identity.clear()
        avatarImages.reset()
        modelContainer = nil
        momentsHasNew = false
        pendingChatOpen = nil
        pendingDeepLink = nil
        displaySettings = .init(
            chatTimestampFormat: ChatTimestampFormat.timeOnly.rawValue,
            fontScale: "md",
            themePreset: "warm_gold"
        )
        selectedTab = .conversations
    }

    /// 接收外部 URL（如 Bark 通知点击唤起的 `blackbox://...`）；非法链接静默忽略。
    func handleIncomingURL(_ url: URL) {
        guard let link = BlackBoxDeepLink.parse(url) else { return }
        enqueueDeepLink(link)
    }

    /// 注入待处理 Deep Link；已认证时立即切到目标 Tab，冷启动待认证完成再落地。
    func enqueueDeepLink(_ link: BlackBoxDeepLink) {
        pendingDeepLink = link
        if authState == .authenticated {
            selectedTab = link.targetTab
        }
    }

    /// 同步最新服务端用户资料中的显示偏好（如 `chat_timestamp_format`）。
    func applyUser(_ user: Components.Schemas.UserResponse) {
        displaySettings = user.displaySettings
    }

    /// 更新聊天时间显示格式：调用 `PATCH /api/v1/auth/me` 并立即更新内存中的 `displaySettings`。
    func updateChatTimestampFormat(_ format: ChatTimestampFormat) async throws {
        let next = Components.Schemas.DisplaySettings(
            chatTimestampFormat: format.rawValue,
            fontScale: displaySettings.fontScale,
            themePreset: displaySettings.themePreset
        )
        let updated = try await client.updateDisplaySettings(next)
        applyUser(updated)
    }

    /// 保存并同步时区。网络失败时本地选择立即生效，并保留待同步状态。
    func updateTimezoneSelection(_ selection: TimezoneSelection) async throws {
        timezoneSelection = selection
        selection.persist()
        do {
            try await client.updateMe(timezone: selection.identifier)
            setTimezoneSyncPending(false)
        } catch {
            setTimezoneSyncPending(true)
            throw error
        }
    }

    /// 启动、回前台和网络恢复时重试自定义时区；跟随系统同步当前设备时区。
    func syncTimezoneIfNeeded() async {
        guard authState == .authenticated else { return }
        let selection = timezoneSelection
        guard isNetworkReachable else {
            setTimezoneSyncPending(true)
            return
        }
        let shouldSync: Bool
        switch selection {
        case .system:
            shouldSync = true
        case .custom:
            shouldSync = isTimezoneSyncPending
        }
        guard shouldSync else { return }
        do {
            try await client.updateMe(timezone: selection.identifier)
            setTimezoneSyncPending(false)
        } catch APIError.unauthenticated {
            setTimezoneSyncPending(true)
            noteSessionExpired()
        } catch {
            setTimezoneSyncPending(true)
        }
    }

    /// RootView 在回前台时调用，覆盖没有打开聊天页的场景。
    func handleScenePhase(_ phase: ScenePhase) {
        guard phase == .active else { return }
        Task { await syncTimezoneIfNeeded() }
    }

    private func setTimezoneSyncPending(_ pending: Bool) {
        isTimezoneSyncPending = pending
        UserDefaults.standard.set(pending, forKey: Self.timezoneSyncPendingKey)
    }

    private func updateNetworkReachability(_ reachable: Bool) {
        let wasReachable = isNetworkReachable
        isNetworkReachable = reachable
        guard reachable, !wasReachable else { return }
        Task { await syncTimezoneIfNeeded() }
    }

    /// F8:任意已认证请求拿到 APIError.unauthenticated(refresh 链路已失败)时,
    /// 各数据层调用此入口静默退回登录页(本地数据不清)。
    func noteSessionExpired() {
        lifecycleGeneration += 1
        let generation = lifecycleGeneration
        accountTask?.cancel()
        clearVisibleAccount()
        authState = .unauthenticated(sessionExpired: true)
        Task {
            let code = await client.session.lastRefreshFailureCode
            guard generation == lifecycleGeneration else { return }
            sessionRevocationCode = code
        }
    }

    /// 红点探针(静默,失败不亮):拉 feed 首条对比本地 last_seen。
    func checkMomentsUnread() async {
        guard let userId = identity.userId else { return }
        do {
            let page = try await client.momentsFeed(limit: 1)
            momentsHasNew = MomentsReadMarker.hasNew(
                lastSeen: MomentsReadMarker.lastSeen(userId: userId),
                newestPublished: page.moments.first?.publishedAt
            )
        } catch {
            // 网络/服务异常:红点不亮,下次启动再探。
        }
    }

    /// 进发现页 / 打开 feed 时调用:记已读时间并熄灭红点。
    func markMomentsSeen() {
        if let userId = identity.userId {
            MomentsReadMarker.markSeen(userId: userId)
        }
        momentsHasNew = false
    }

    /// 催更成功后:人不在发现页时点亮红点,引导回来看。
    func noteMomentsGenerated() {
        if selectedTab != .discover {
            momentsHasNew = true
        }
    }

    /// 仅清除本机登录凭据并返回登录页（用于冷启动加载失败页的逃生通道，不依赖网络）。
    func signOutLocally() async {
        lifecycleGeneration += 1
        let generation = lifecycleGeneration
        accountTask?.cancel()
        signOutError = nil
        do {
            try await client.session.tokenStore.clear()
        } catch {
            Self.logger.error(
                "Failed to clear refresh token during local sign-out: \(error.localizedDescription, privacy: .public)"
            )
            guard generation == lifecycleGeneration else { return }
            signOutError = "已退出当前界面，但本机登录凭据清除失败，请稍后重试或重新登录。"
        }
        guard generation == lifecycleGeneration else { return }
        cacheGeneration &+= 1
        clearChatDrafts()
        clearVisibleAccount()
        sessionRevocationCode = nil
        authState = .unauthenticated(sessionExpired: false)
    }

    /// 备份恢复或本机归档覆盖导入完成后，清空当前账号的全部本地 SwiftData 缓存并重载身份与未读状态。
    func purgeLocalCacheAndReloadAfterDataReplace() async {
        cacheGeneration &+= 1
        if let container = modelContainer {
            let context = ModelContext(container)
            try? context.delete(model: CachedConversation.self)
            try? context.delete(model: CachedMessage.self)
            try? context.delete(model: CachedCharacter.self)
            try? context.delete(model: CursorStore.self)
            try? context.delete(model: PendingRun.self)
            try? context.delete(model: CachedMomentCommentDraft.self)
            try? context.delete(model: CachedSocialGenerationIntent.self)
            try? context.delete(model: CachedChatDraft.self)
            try? context.save()
        }
        avatarImages.reset()
        pendingChatOpen = nil
        await identity.load()
        await checkMomentsUnread()
    }

    /// 登出(吊销 refresh token)。设置页 P8 调用。
    func signOut() async throws {
        lifecycleGeneration += 1
        let generation = lifecycleGeneration
        accountTask?.cancel()
        try await client.logout()
        guard generation == lifecycleGeneration else { return }
        cacheGeneration &+= 1
        clearChatDrafts()
        clearVisibleAccount()
        sessionRevocationCode = nil
        signOutError = nil
        authState = .unauthenticated(sessionExpired: false)
    }

    /// 退出所有设备(设置页):logout-all 吊销当前账号全部会话(含本机)。
    /// 204/401 时 client 层已清本机 token;网络等瞬时错误保留本机会话并上抛,
    /// 由调用方提示重试。
    func signOutEverywhere() async throws {
        lifecycleGeneration += 1
        let generation = lifecycleGeneration
        accountTask?.cancel()
        try await client.logoutAll()
        guard generation == lifecycleGeneration else { return }
        cacheGeneration &+= 1
        clearChatDrafts()
        clearVisibleAccount()
        sessionRevocationCode = nil
        signOutError = nil
        authState = .unauthenticated(sessionExpired: false)
    }
}
