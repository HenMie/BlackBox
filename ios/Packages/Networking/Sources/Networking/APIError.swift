import Foundation

/// Networking 层统一错误。
public enum APIError: Error, Sendable, Equatable {
    /// 服务端返回了错误响应(已解析 ErrorBody,若可解析)。
    case http(statusCode: Int, code: String?, message: String, retryable: Bool)
    /// 未认证或 refresh 已吊销；临时服务故障以 HTTP 错误报告并保留凭据。
    case unauthenticated
    /// 传输层错误(断网、超时等),SSE 重连语义里视为可重试。
    case transport(String)
    /// 响应无法按契约解析。
    case decoding(String)
}

extension APIError: LocalizedError {
    /// 面向最终用户的通俗中文错误说明，避免暴露 HTTP 状态码、SSE 协议、token 等底层术语。
    public var userFacingMessage: String {
        switch self {
        case .unauthenticated:
            return "登录状态已失效，请重新登录"
        case let .http(statusCode, code, message, _):
            let trimmed = message.trimmingCharacters(in: .whitespacesAndNewlines)
            if code == "invalid_current_password" {
                return "当前密码不正确"
            }
            if code == "restoring" || (statusCode == 409 && trimmed.localizedCaseInsensitiveContains("restore")) {
                return "正在恢复数据，请稍后再试"
            }
            if statusCode == 403 && trimmed.localizedCaseInsensitiveContains("registration") {
                return "当前未开放公开注册，请联系管理员创建账号"
            }
            if statusCode >= 500 {
                return "服务器暂时开小差了，请稍后再试"
            }
            if statusCode == 429 {
                return "操作太快了，请稍等片刻再试"
            }
            if !trimmed.isEmpty,
               !trimmed.hasPrefix("HTTP "),
               !trimmed.localizedCaseInsensitiveContains("provider request"),
               !trimmed.localizedCaseInsensitiveContains("json"),
               !trimmed.localizedCaseInsensitiveContains("refresh")
            {
                return trimmed
            }
            return "请求没成功，请稍后再试"
        case .transport:
            return "网络连接异常，请检查网络后重试"
        case .decoding:
            return "服务器返回了无法识别的数据，请稍后重试"
        }
    }

    public var errorDescription: String? {
        userFacingMessage
    }
}

extension APIError: CustomStringConvertible {
    public var description: String {
        switch self {
        case let .http(statusCode, code, message, _):
            "HTTP \(statusCode) [\(code ?? "-")] \(message)"
        case .unauthenticated:
            "未认证：登录已失效，请重新登录"
        case let .transport(message):
            "传输错误: \(message)"
        case let .decoding(message):
            "解码错误: \(message)"
        }
    }
}
