import Foundation
import Networking

/// 当前身份解析的纯逻辑(持久化 key 结构 / 回落路径,BlackBoxTests 单测覆盖)。
enum IdentityResolution {
    /// 当前身份按 user id 隔离持久化:登出 / 换账号互不串。
    static func storageKey(userId: String) -> String {
        "bb.currentProfileId.\(userId)"
    }

    /// 冷启动解析:上次身份还在列表里则恢复;不在(被删 / 换账号脏数据)回落默认身份;
    /// 无默认兜底第一个;列表为空返回 nil。
    static func resolveCurrent(
        savedId: String?,
        identities: [IdentityStore.Identity]
    ) -> IdentityStore.Identity? {
        if let savedId, let match = identities.first(where: { $0.id == savedId }) {
            return match
        }
        return identities.first(where: \.isDefault) ?? identities.first
    }
}

/// 全局身份状态(身份 × 伙伴 × 会话体系,波 A)。
/// 身份是全局模式:会话列表 / 建会话 / 我的页身份卡全部读这里的当前身份。
/// 单身份用户零噪音:`showsIdentityUI = false` 时所有身份 UI 不出现。
/// 当前身份是客户端状态,按 user id 隔离存 UserDefaults,冷启动恢复;
/// 服务端 default 仅作兜底(见 IdentityResolution)。
@Observable
@MainActor
final class IdentityStore {
    struct Identity: Equatable, Hashable, Identifiable, Sendable {
        let id: String
        let username: String
        let avatarUrl: String?
        /// 该身份注入 prompt 的自我介绍(设置页编辑表单预填用;契约字段,可选)。
        let persona: String?
        let signature: String?
        let birthday: String?
        let isDefault: Bool

        init(
            id: String,
            username: String,
            avatarUrl: String?,
            persona: String? = nil,
            signature: String? = nil,
            birthday: String? = nil,
            isDefault: Bool
        ) {
            self.id = id
            self.username = username
            self.avatarUrl = avatarUrl
            self.persona = persona
            self.signature = signature
            self.birthday = birthday
            self.isDefault = isDefault
        }

        init(_ response: Components.Schemas.UserProfileResponse) {
            self.init(
                id: response.id,
                username: response.username,
                avatarUrl: response.avatarUrl,
                persona: response.persona,
                signature: response.signature,
                birthday: response.birthday,
                isDefault: response.isDefault
            )
        }
    }

    private let client: BlackBoxClient
    private let defaults: UserDefaults
    /// 401 时通知 AppState 退登;init 后注入(init 内捕获 self 编译不过)。
    var onSessionExpired: () -> Void = {}

    /// 身份归属的账号(user id):持久化 key 按它隔离。
    private(set) var userId: String?
    private(set) var user: Components.Schemas.UserResponse?
    private(set) var identities: [Identity] = []
    private(set) var current: Identity?
    private(set) var hasLoaded = false
    private(set) var loadError: String?
    private var generation = 0

    /// 身份列表 ≤1 时所有身份 UI 不出现(单身份用户永远看不到身份概念)。
    var showsIdentityUI: Bool { identities.count > 1 }

    init(
        client: BlackBoxClient,
        defaults: UserDefaults = .standard
    ) {
        self.client = client
        self.defaults = defaults
    }

    /// 登录 / 启动后随 profile 一起拉。失败保留现状(身份 UI 只是降级不出现,不阻断使用)。
    func load() async {
        generation += 1
        let requestGeneration = generation
        do {
            let me = try await client.me()
            let profiles = try await client.listUserProfiles()
            guard generation == requestGeneration, !Task.isCancelled else { return }
            user = me
            apply(userId: me.id, identities: profiles.map(Identity.init))
            loadError = nil
        } catch APIError.unauthenticated {
            guard generation == requestGeneration, !Task.isCancelled else { return }
            onSessionExpired()
        } catch let apiError as APIError {
            guard generation == requestGeneration, !Task.isCancelled else { return }
            loadError = apiError.userFacingMessage
        } catch {
            guard generation == requestGeneration, !Task.isCancelled else { return }
            loadError = "暂时无法读取账号信息，请检查网络后重试"
        }
    }

    /// 全局切换身份(低频郑重)。调用方负责导航侧处理(流式中弹回列表 / toast)。
    func switchTo(_ identity: Identity) {
        guard identities.contains(identity), identity != current else { return }
        current = identity
        persistCurrent()
    }

    // MARK: - 身份管理(波 B:设置页「身份管理」)

    /// 新建身份。成功后重拉列表保持单一事实来源(新建的身份永远不是默认,后端固定)。
    /// 抛错给调用方转 toast;401 由调用方走统一退登。
    @discardableResult
    func createIdentity(
        username: String,
        avatarUrl: String?,
        persona: String?,
        signature: String? = nil,
        birthday: String? = nil
    ) async throws -> Identity {
        let created = try await client.createUserProfile(
            username: username,
            avatarUrl: avatarUrl,
            persona: persona,
            signature: signature,
            birthday: birthday
        )
        await reload()
        return Identity(created)
    }

    /// 编辑身份(改名 / 换头像 / 自我介绍 / 签名 / 生日;未传字段保持原值，`clear*` 显式清空)。
    @discardableResult
    func updateIdentity(
        id: String,
        username: String?,
        avatarUrl: String?,
        persona: String?,
        signature: String? = nil,
        birthday: String? = nil,
        clearAvatar: Bool = false,
        clearPersona: Bool = false,
        clearSignature: Bool = false,
        clearBirthday: Bool = false
    ) async throws -> Identity {
        let updated = try await client.updateUserProfile(
            id: id,
            username: username,
            avatarUrl: avatarUrl,
            persona: persona,
            signature: signature,
            birthday: birthday,
            clearAvatar: clearAvatar,
            clearPersona: clearPersona,
            clearSignature: clearSignature,
            clearBirthday: clearBirthday
        )
        await reload()
        return Identity(updated)
    }

    /// 设为默认身份(仅服务端兜底语义,当前身份是客户端状态,不随它变)。
    func setDefaultIdentity(id: String) async throws {
        try await client.setDefaultUserProfile(id: id)
        await reload()
    }

    /// 删除身份(§7:不级联,调用方须先引导删完该身份下的会话)。
    /// 删的是当前身份时,apply 的回落逻辑自动切回默认身份并回写持久化。
    func deleteIdentity(id: String) async throws {
        try await client.deleteUserProfile(id: id)
        await reload()
    }

    /// 管理操作后的重拉:复用 load 的 apply 路径(当前身份解析 / 持久化回写不变)。
    /// me 没变,但 user id 需要从 load 里拿,这里直接重走 load(失败保留现状)。
    private func reload() async {
        await load()
    }

    /// 登出 / 换账号:只清当前用户的身份状态,其他用户的持久化不动。
    func clear() {
        generation += 1
        if let userId {
            defaults.removeObject(forKey: IdentityResolution.storageKey(userId: userId))
        }
        userId = nil
        user = nil
        identities = []
        current = nil
        hasLoaded = false
        loadError = nil
    }

    private func apply(userId: String, identities: [Identity]) {
        self.userId = userId
        self.identities = identities
        let savedId = defaults.string(forKey: IdentityResolution.storageKey(userId: userId))
        let resolved = IdentityResolution.resolveCurrent(savedId: savedId, identities: identities)
        current = resolved
        // 回落(上次身份被删)或首次:回写解析结果,清掉幽灵 id。
        if resolved?.id != savedId { persistCurrent() }
        hasLoaded = true
    }

    private func persistCurrent() {
        guard let userId else { return }
        if let current {
            defaults.set(current.id, forKey: IdentityResolution.storageKey(userId: userId))
        } else {
            defaults.removeObject(forKey: IdentityResolution.storageKey(userId: userId))
        }
    }
}
