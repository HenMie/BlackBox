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

extension APIError: CustomStringConvertible {
    public var description: String {
        switch self {
        case let .http(statusCode, code, message, _):
            "HTTP \(statusCode) [\(code ?? "-")] \(message)"
        case .unauthenticated:
            "未认证:token 已失效,请重新登录"
        case let .transport(message):
            "传输错误: \(message)"
        case let .decoding(message):
            "解码错误: \(message)"
        }
    }
}
