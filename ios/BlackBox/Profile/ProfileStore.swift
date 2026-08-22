import Foundation
import Networking
import DesignSystem

/// 账号资料数据层(P8 账号 / P9 资料卡共用):
/// 用户名 / 邮箱来自 auth/me;头像取默认 user-profile 的 avatar_url
/// (头像拉取失败不拖垮资料卡,退化为首字淡染兜底)。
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
            avatarUrl = (profiles.first { $0.isDefault } ?? profiles.first)?.avatarUrl
        }
    }

    /// 改名(P8:用户名可改,走 auth/me PATCH)。成功返回 true。
    func saveUsername(_ newName: String) async -> Bool {
        let trimmed = newName.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return false }
        do {
            let me = try await client.updateMe(username: trimmed)
            username = me.username
            return true
        } catch APIError.unauthenticated {
            onSessionExpired()
            return false
        } catch {
            toast = BBToastMessage("没保存成功,稍后再试", isError: true)
            return false
        }
    }
}
