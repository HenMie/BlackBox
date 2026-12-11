import Foundation
import Networking
import DesignSystem

/// 账号资料数据层（设置账号行 / 我的资料卡共用）：
/// 用户名 / 邮箱来自 auth/me；头像与自我介绍取默认 user-profile
/// （资料拉取失败不拖垮资料卡，退化为首字淡染兜底）。
@Observable
@MainActor
final class ProfileStore {
    enum Phase: Equatable {
        case loading
        case loaded
        case failed
    }

    private let client: BlackBoxClient
    private let onSessionExpired: () -> Void

    private(set) var phase: Phase = .loading
    private(set) var username = ""
    private(set) var email = ""
    private(set) var avatarUrl: String?
    private(set) var persona: String?
    private(set) var signature: String?
    private(set) var birthday: String?
    var toast: BBToastMessage?

    init(client: BlackBoxClient, onSessionExpired: @escaping () -> Void) {
        self.client = client
        self.onSessionExpired = onSessionExpired
    }

    func load() async {
        do {
            let me = try await client.me()
            username = me.username
            email = me.email
            phase = .loaded
        } catch APIError.unauthenticated {
            onSessionExpired()
            return
        } catch {
            phase = .failed
            return
        }
        if let profiles = try? await client.listUserProfiles() {
            let preferred = profiles.first { $0.isDefault } ?? profiles.first
            avatarUrl = preferred?.avatarUrl
            persona = preferred?.persona
            signature = preferred?.signature
            birthday = preferred?.birthday
        }
    }

    /// 静默刷新（保存资料后同步最新字段，不覆盖已加载界面）。
    func refreshSilently() async {
        do {
            let me = try await client.me()
            username = me.username
            email = me.email
            phase = .loaded
        } catch APIError.unauthenticated {
            onSessionExpired()
            return
        } catch {
            return
        }
        if let profiles = try? await client.listUserProfiles() {
            let preferred = profiles.first { $0.isDefault } ?? profiles.first
            avatarUrl = preferred?.avatarUrl
            persona = preferred?.persona
            signature = preferred?.signature
            birthday = preferred?.birthday
        }
    }

    /// 保存成功后立即写入本地状态，让返回页即刻显示最新内容。
    func applySaved(
        username: String? = nil,
        avatarUrl: String? = nil,
        clearAvatar: Bool = false,
        persona: String? = nil,
        clearPersona: Bool = false,
        signature: String? = nil,
        clearSignature: Bool = false,
        birthday: String? = nil,
        clearBirthday: Bool = false
    ) {
        if let username { self.username = username }
        if clearAvatar { self.avatarUrl = nil } else if let avatarUrl { self.avatarUrl = avatarUrl }
        if clearPersona { self.persona = nil } else if let persona { self.persona = persona }
        if clearSignature { self.signature = nil } else if let signature { self.signature = signature }
        if clearBirthday { self.birthday = nil } else if let birthday { self.birthday = birthday }
    }

    /// 改名（走 auth/me PATCH），抛错交由组合保存链路处理。
    func updateAccountUsername(_ newName: String) async throws {
        let trimmed = newName.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return }
        let me = try await client.updateMe(username: trimmed)
        username = me.username
    }

    /// 改名（走 auth/me PATCH）。成功返回 true。
    func saveUsername(_ newName: String) async -> Bool {
        let trimmed = newName.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return false }
        do {
            try await updateAccountUsername(trimmed)
            return true
        } catch APIError.unauthenticated {
            onSessionExpired()
            return false
        } catch {
            toast = BBToastMessage("没保存成功，稍后再试", isError: true)
            return false
        }
    }
}
