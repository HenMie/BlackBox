import SwiftUI
import Networking
import DesignSystem

/// 认证表单输入框样式:暖白卡片底 + 12pt 连续圆角(按钮圆角语言一致)。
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
    }
}

extension View {
    func bbAuthField() -> some View {
        modifier(AuthFieldStyle())
    }
}

/// 认证错误 → 行内文案(P1/P2 错误态;F1/F2 安全惯例不指明具体哪个字段错)。
enum AuthErrorMapper {
    static func loginMessage(for error: Error) -> String {
        switch error {
        case APIError.http(let statusCode, _, _, _) where statusCode == 401:
            return "邮箱或密码不对"
        case APIError.transport:
            return "网络好像断了,稍后再试"
        default:
            return "登录没成功,稍后再试"
        }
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
