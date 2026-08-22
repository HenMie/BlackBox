import Foundation

/// Networking 层统一错误。
public enum APIError: Error, Sendable, Equatable {
    /// 服务端返回了错误响应(已解析 ErrorBody,若可解析)。
    case http(statusCode: Int, code: String?, message: String, retryable: Bool)
    /// refresh 失败(401/503),本地 token 已清空,需要重新登录。
    case unauthenticated
    /// 传输层错误(断网、超时等),SSE 重连语义里视为可重试。
    case transport(String)
    /// 响应无法按契约解析。
    case decoding(String)

    /// 是否为"无可用模型"类的可跳过错误(集成测试用)。
    /// 后端在会话没有可用模型 preset 时对 run 返回 4xx。
    public var isLikelyNoModelAvailable: Bool {
        guard case let .http(statusCode, _, message, _) = self else { return false }
        guard (400 ... 499).contains(statusCode) else { return false }
        let lowered = message.lowercased()
        return lowered.contains("model") || lowered.contains("preset")
    }

    /// 是否为上游模型网关的临时故障(服务端 5xx)。集成测试按"环境不可用"
    /// skip——走查目标是验证本仓库的链路,不是上游商用服务的可用性。
    public var isTransientUpstreamFailure: Bool {
        guard case let .http(statusCode, _, _, _) = self else { return false }
        return statusCode >= 500
    }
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
