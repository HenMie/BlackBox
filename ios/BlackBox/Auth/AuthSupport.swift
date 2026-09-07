import SwiftUI
import Networking
import DesignSystem

/// 认证表单输入框样式:暖白卡片底 + 12pt 连续圆角(按钮圆角语言一致)。
/// 暖白底落在纸面上,勾 0.5pt 发丝线托住边缘(勾边与阴影二选一,本系统不用阴影)。
struct AuthFieldStyle: ViewModifier {
    func body(content: Content) -> some View {
        content
            .font(.bbMessage)
            .foregroundStyle(Color.bbInk)
            .padding(.horizontal, 14)
            .frame(height: 50)
            .background(
                Color.bbCard,
                in: RoundedRectangle(cornerRadius: 12, style: .continuous)
            )
            .overlay {
                RoundedRectangle(cornerRadius: 12, style: .continuous)
                    .stroke(Color.bbSeparator, lineWidth: 0.5)
            }
    }
}

extension View {
    func bbAuthField() -> some View {
        modifier(AuthFieldStyle())
    }
}

/// 认证错误 → 行内文案(P1/P2 错误态;F1/F2 安全惯例不指明具体哪个字段错)。
enum AuthErrorMapper {
    /// 账户被禁用时的统一提示(登录 403 / refresh 返回 auth_account_disabled 共用),
    /// 不透露封禁细节。
    static let accountUnavailableMessage = "账号暂时无法继续使用,如有疑问请通过「意见反馈」联系我们"

    static func loginMessage(for error: Error) -> String {
        switch error {
        case APIError.http(let statusCode, _, _, _) where statusCode == 401:
            return "邮箱或密码不对"
        case APIError.http(let statusCode, _, _, _) where statusCode == 403:
            return accountUnavailableMessage
        case APIError.transport:
            return "网络好像断了,稍后再试"
        default:
            return "登录没成功,稍后再试"
        }
    }

    /// F8 会话失效说明(登录页顶部一行):覆盖密码重置 / 其他设备退出 /
    /// 全部设备退出等场景,清晰但不暴露 token 与吊销细节;
    /// auth_account_disabled 走统一的无法继续使用提示。
    static func sessionExpiredMessage(revocationCode: String?) -> String {
        if revocationCode == "auth_account_disabled" {
            return accountUnavailableMessage
        }
        return "登录状态已失效(可能在其他设备退出或密码已修改),请重新登录"
    }

    static func registerMessage(for error: Error) -> String {
        switch error {
        case APIError.http(let statusCode, _, _, _) where statusCode == 409:
            return "这个邮箱已经注册过了,试试直接登录"
        case APIError.http(let statusCode, _, _, _) where statusCode == 403:
            return "注册暂未开放"
        case APIError.transport:
            return "网络好像断了,稍后再试"
        default:
            return "注册没成功,稍后再试"
        }
    }
}
