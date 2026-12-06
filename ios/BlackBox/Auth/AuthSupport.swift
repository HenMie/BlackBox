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
            .padding(.vertical, 12)
            .frame(minHeight: 50)
            .background(
                Color.bbCard,
                in: RoundedRectangle(cornerRadius: 12, style: .continuous)
            )
            .overlay {
                RoundedRectangle(cornerRadius: 12, style: .continuous)
                    .strokeBorder(Color.bbSeparator, lineWidth: 0.5)
            }
    }
}

extension View {
    func bbAuthField() -> some View {
        modifier(AuthFieldStyle())
    }
}

/// 密码输入框（带显隐切换按钮，满足 44×44pt 触控底线与完整无障碍语义）。
struct BBPasswordField: View {
    let title: String
    @Binding var text: String
    var contentType: UITextContentType = .password
    var submitLabel: SubmitLabel = .done
    var onSubmit: () -> Void = {}

    @State private var isRevealed = false

    var body: some View {
        HStack(spacing: 4) {
            Group {
                if isRevealed {
                    TextField(title, text: $text)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                } else {
                    SecureField(title, text: $text)
                }
            }
            .textContentType(contentType)
            .submitLabel(submitLabel)
            .onSubmit(onSubmit)
            .font(.bbMessage)
            .foregroundStyle(Color.bbInk)
            .padding(.leading, 14)
            .padding(.vertical, 12)
            .frame(minHeight: 50)

            Button {
                isRevealed.toggle()
            } label: {
                Image(systemName: isRevealed ? "eye.slash" : "eye")
                    .font(.body)
                    .foregroundStyle(Color.bbSubtext)
                    .frame(width: 44, height: 44)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel(isRevealed ? "隐藏密码" : "显示密码")
            .padding(.trailing, 4)
        }
        .background(
            Color.bbCard,
            in: RoundedRectangle(cornerRadius: 12, style: .continuous)
        )
        .overlay {
            RoundedRectangle(cornerRadius: 12, style: .continuous)
                .strokeBorder(Color.bbSeparator, lineWidth: 0.5)
        }
    }
}

/// 认证错误 → 行内文案(P1/P2 错误态;F1/F2 安全惯例不指明具体哪个字段错)。
enum AuthErrorMapper {
    /// 账户被禁用时的统一提示(登录 403 / refresh 返回 auth_account_disabled 共用),
    /// 不透露封禁细节,也不引导未登录用户访问需登录才可见的「意见反馈」。
    static let accountUnavailableMessage = "账号暂时无法继续使用，如有疑问请联系服务器管理员"

    static func loginMessage(for error: Error) -> String {
        switch error {
        case APIError.http(let statusCode, _, _, _) where statusCode == 401:
            return "邮箱或密码不对"
        case APIError.http(let statusCode, _, _, _) where statusCode == 403:
            return accountUnavailableMessage
        case APIError.transport:
            return "网络好像断了，请检查网络或服务器地址后重试"
        default:
            return "登录没成功，请稍后再试"
        }
    }

    /// F8 会话失效说明(登录页顶部一行):覆盖密码重置 / 其他设备退出 /
    /// 全部设备退出等场景,清晰但不暴露 token 与吊销细节;
    /// auth_account_disabled 走统一的无法继续使用提示。
    static func sessionExpiredMessage(revocationCode: String?) -> String {
        if revocationCode == "auth_account_disabled" {
            return accountUnavailableMessage
        }
        return "登录状态已失效，请重新登录"
    }

    static func registerMessage(for error: Error) -> String {
        switch error {
        case APIError.http(let statusCode, _, _, _) where statusCode == 409:
            return "这个邮箱已经注册过了，试试直接登录"
        case APIError.http(let statusCode, _, _, _) where statusCode == 403:
            return "注册暂未开放"
        case APIError.transport:
            return "网络好像断了，请检查网络或服务器地址后重试"
        default:
            return "注册没成功，请稍后再试"
        }
    }
}
