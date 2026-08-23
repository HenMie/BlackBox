import Foundation
import SwiftData
import Networking
import Persistence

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
    }

    private(set) var authState: AuthState = .checking
    let client: BlackBoxClient
    /// SwiftData 容器(会话/角色本地缓存);创建失败时退化为内存容器,缓存失效不阻断使用。
    let modelContainer: ModelContainer?
    /// 鉴权头像加载与内存缓存(媒体端点需 token)。
    let avatarImages: AvatarImageStore
    /// 全局身份状态(身份 × 伙伴 × 会话):当前身份 / 身份列表 / 按 user id 隔离持久化。
    let identity: IdentityStore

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
    /// 动态新内容红点(轻量已读标记,不做精确未读数):feed 最新发布时间
    /// 晚于本地 last_seen 时亮;进发现页 / 打开 feed 即清除。按 user id 隔离。
    private(set) var momentsHasNew = false

    /// 登录成功记住邮箱(下次预填,密码不记,P1 边界)。
    private static let lastEmailKey = "bb.lastLoginEmail"
    var lastLoginEmail: String? {
        UserDefaults.standard.string(forKey: Self.lastEmailKey)
    }

    init() {
        let raw = Bundle.main.object(forInfoDictionaryKey: "API_BASE_URL") as? String
        let baseURL = raw.flatMap(URL.init(string:)) ?? URL(string: "http://127.0.0.1:8080")!
        let client = BlackBoxClient(baseURL: baseURL)
        self.client = client
        self.avatarImages = AvatarImageStore(client: client)
        self.modelContainer = (try? PersistenceModelContainer.makeContainer())
            ?? (try? PersistenceModelContainer.makeContainer(inMemory: true))
        self.identity = IdentityStore(client: client)
        identity.onSessionExpired = { [weak self] in self?.noteSessionExpired() }
    }

    /// F0 启动分流:refresh token 存在则静默续期(access token 只在内存,
    /// 冷启动必然为空,需经 refresh 恢复会话);失败按 F8 异常路径处理。
    /// 不做人造延迟,检查完成即分流(P0 ≤1s 指无网络异常的正常路径)。
    func start() async {
        guard await client.session.tokenStore.currentRefreshToken() != nil else {
            authState = .unauthenticated(sessionExpired: false)
            return
        }
        do {
            try await client.session.refreshNow()
            authState = .authenticated
        } catch APIError.unauthenticated {
            // F8:refresh 被吊销,静默退回登录页 + 一行说明;本地缓存不清,重登后回来。
            authState = .unauthenticated(sessionExpired: true)
        } catch {
            // 网络等瞬时错误:不退登,按已登录进入(离线容忍),后续请求各自报错/重试。
            authState = .authenticated
        }
        if authState == .authenticated {
            await identity.load()
            await checkMomentsUnread()
            syncTimezoneIfNeeded()
        }
    }

    /// 登录 / 注册成功(注册成功即登录,F1)。
    func didLogin(email: String) {
        UserDefaults.standard.set(email, forKey: Self.lastEmailKey)
        authState = .authenticated
        Task {
            await identity.load()
            await checkMomentsUnread()
            syncTimezoneIfNeeded()
        }
    }

    /// 时区同步:「跟随系统」偏好下,把设备当前时区上报 users.timezone
    /// (动态自动发布的定点/日界、日记日界都按它对齐);失败静默,下次
    /// 启动再试。手动选定的时区在选择时已同步,不在此覆盖。
    private func syncTimezoneIfNeeded() {
        guard case .system = TimezoneSelection.load() else { return }
        let identifier = TimeZone.current.identifier
        Task {
            _ = try? await client.updateMe(timezone: identifier)
        }
    }

    /// F8:任意已认证请求拿到 APIError.unauthenticated(refresh 链路已失败)时,
    /// 各数据层调用此入口静默退回登录页(本地数据不清)。
    func noteSessionExpired() {
        authState = .unauthenticated(sessionExpired: true)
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

    /// 登出(吊销 refresh token)。设置页 P8 调用。
    func signOut() async {
        // 只清当前用户的身份状态(其他用户的持久化隔离保留)。
        identity.clear()
        try? await client.logout()
        authState = .unauthenticated(sessionExpired: false)
    }
}
