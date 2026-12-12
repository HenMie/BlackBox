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
            return Self.localizedHTTPMessage(statusCode: statusCode, code: code, message: message)
        case .transport:
            return "网络连接异常，请检查网络后重试"
        case .decoding:
            return "服务器返回了无法识别的数据，请稍后重试"
        }
    }

    public var errorDescription: String? {
        userFacingMessage
    }

    private static func localizedHTTPMessage(statusCode: Int, code: String?, message: String) -> String {
        let trimmed = message.trimmingCharacters(in: .whitespacesAndNewlines)
        let lower = trimmed.lowercased()
        let lowerCode = code?.lowercased()

        if lowerCode == "auth_session_expired" {
            return "登录状态已失效，请重新登录"
        }
        if lowerCode == "invalid_current_password" {
            return "当前密码不正确"
        }
        if lowerCode == "restoring" || (statusCode == 409 && lower.contains("restore")) {
            return "正在恢复数据，请稍后再试"
        }
        if statusCode == 403 && lower.contains("registration") {
            return "当前未开放公开注册，请联系管理员创建账号"
        }
        if statusCode >= 500 {
            return "服务器暂时开小差了，请稍后再试"
        }
        if statusCode == 429 || lowerCode == "rate_limited" || lower.contains("too many requests") || lower.contains("rate limit") {
            return "操作太快了，请稍等片刻再试"
        }

        if let mapped = mapKnownClientError(statusCode: statusCode, code: lowerCode, lowerMessage: lower) {
            return mapped
        }

        if isSafeLocalizedChineseMessage(trimmed) {
            return trimmed
        }

        return fallbackClientMessage(statusCode: statusCode)
    }

    private static func mapKnownClientError(statusCode: Int, code: String?, lowerMessage lower: String) -> String? {
        // 认证与账号
        if lower.contains("invalid credentials") {
            return "邮箱或密码不正确"
        }
        if lower.contains("account disabled") || lower.contains("user not found or disabled") {
            return "账号暂不可用，请联系管理员"
        }
        if lower.contains("email already registered") {
            return "该邮箱已被注册"
        }
        if lower.contains("invalid email") {
            return "请输入有效的邮箱地址"
        }
        if lower.contains("current password is required") {
            return "请输入当前密码"
        }
        if lower.contains("new password must be different") {
            return "新密码不能与当前密码相同"
        }
        if lower.contains("password must be at least") {
            return "密码长度至少需要 8 位"
        }
        if lower.contains("invalid refresh token")
            || lower.contains("invalid or expired token")
            || lower.contains("missing authorization")
            || lower.contains("invalid token payload")
        {
            return "登录状态已失效，请重新登录"
        }

        // 个人资料、时区、Bark 推送与身份管理
        if lower.contains("invalid timezone") {
            return "所选时区无效，请重新选择"
        }
        if lower.contains("username must be between") || lower.contains("invalid username") {
            return "称呼长度需在 1 到 100 个字之间"
        }
        if lower.contains("signature must be at most") {
            return "个性签名最多 500 个字"
        }
        if lower.contains("bark_enabled cannot be true when clearing bark_url") {
            return "清空 Bark 推送地址时不能开启推送"
        }
        if lower.contains("bark push not configured") {
            return "尚未配置 Bark 推送地址"
        }
        if lower.contains("bark push not enabled") {
            return "尚未开启 Bark 推送"
        }
        if lower.contains("bark url") || lower.contains("bark_url") {
            return "Bark 推送地址格式无效，请使用公网 HTTPS 链接"
        }
        if lower.contains("cannot delete the default profile") {
            return "默认身份无法删除"
        }
        if lower.contains("cannot delete the last profile") {
            return "至少需要保留一个身份"
        }
        if lower.contains("cannot delete a profile bound to conversations") {
            return "该身份仍有绑定的对话，请先处理后再删除"
        }
        if lower.contains("user profile not found") {
            return "未找到对应的身份信息"
        }

        // 资源未找到
        if lower.contains("conversation not found") {
            return "对话不存在或已被删除"
        }
        if lower.contains("character not found") {
            return "未找到该伙伴，可能已被删除"
        }
        if lower.contains("message not found") {
            return "未找到该消息，可能已被删除"
        }
        if lower.contains("moment not found") {
            return "未找到该动态，可能已被删除"
        }
        if lower.contains("source comment not found") {
            return "未找到原评论，可能已被删除"
        }
        if lower.contains("diary") && lower.contains("not found") {
            return "未找到对应日记"
        }
        if lower.contains("anniversary not found") {
            return "未找到该纪念日"
        }
        if lower.contains("sticker pack not found") {
            return "未找到该贴纸包"
        }
        if lower.contains("sticker not found") {
            return "未找到该贴纸"
        }
        if lower.contains("media asset not found") || lower.contains("file not found on disk") {
            return "未找到该图片或文件"
        }
        if lower.contains("prompt template") && lower.contains("not found") {
            return "未找到该表达模板"
        }
        if lower.contains("task not found") {
            return "未找到对应任务"
        }

        // 模型预设与任务模型
        if lower.contains("conversation model is not configured") {
            return "当前对话尚未选择可用模型，请先选择模型"
        }
        if code == "task_model_unavailable"
            || code == "task_model_configuration_failed"
            || lower.contains("selected model is unavailable")
            || lower.contains("catalog model is unavailable")
            || lower.contains("model preset is disabled")
            || lower.contains("model preset has not passed validation")
            || lower.contains("model preset not found")
            || lower.contains("model entry not found")
            || (lower.contains("preset") && (lower.contains("unavailable") || lower.contains("disabled") || lower.contains("not found")))
        {
            return "当前所选模型暂不可用，请更换其他模型后再试"
        }
        if lower.contains("admin default is not configured") {
            return "尚未配置默认模型，请联系管理员"
        }

        // 记忆状态
        if lower.contains("memory is disabled") {
            return "该伙伴尚未开启记忆功能"
        }
        if lower.contains("memory is already synchronized") {
            return "这条内容已经同步过记忆了"
        }
        if lower.contains("memory sync claim expired") {
            return "记忆同步状态已过期，请稍后重试"
        }

        // 导入与媒体上传
        if lower.contains("file too large") || lower.contains("exceeds maximum size") || lower.contains("payload too large") {
            return "文件体积超出上限，请压缩或换一个小一点的文件"
        }
        if lower.contains("empty file") || lower.contains("empty jsonl file") {
            return "所选文件为空，请重新选择"
        }
        if lower.contains("unsupported lobehub export version") {
            return "暂不支持该版本的聊天记录导出文件"
        }
        if lower.contains("unsupported import format") {
            return "暂不支持该导入格式"
        }
        if lower.contains("invalid datetime") || lower.contains("invalid numeric timestamp") {
            return "时间格式不正确，请重新选择"
        }
        if lower.contains("missing or invalid 'messages'") || lower.contains("invalid utf-8") || lower.contains("invalid json") {
            return "文件内容格式有误，无法导入"
        }
        if lower.contains("media asset is not an image") {
            return "所选文件不是有效的图片"
        }
        if lower.contains("filename is required") {
            return "文件信息不完整，请重新选择"
        }

        // 常见表单校验
        if lower.contains("content cannot be empty") || lower.contains("query cannot be empty") || lower == "field required" {
            return "请填写必填内容后再试"
        }
        if lower.contains("temperature must be")
            || lower.contains("top_p must be")
            || lower.contains("max_tokens must be")
            || lower.contains("top_k must be")
        {
            return "模型参数超出有效范围，请检查后再试"
        }

        if statusCode == 403 && lower.contains("admin access required") {
            return "当前账号没有管理员权限"
        }
        return nil
    }

    private static func isSafeLocalizedChineseMessage(_ text: String) -> Bool {
        !text.isEmpty
            && containsChineseCharacters(text)
            && !containsTechnicalJargon(text)
            && !containsMultiWordEnglishProse(text)
    }

    private static func containsTechnicalJargon(_ text: String) -> Bool {
        if text.hasPrefix("HTTP ") {
            return true
        }
        if text.range(of: #"\b(?:http\s+\d{3}|sse|sql)\b"#, options: [.regularExpression, .caseInsensitive]) != nil {
            return true
        }
        let technicalPhrases = [
            "provider request",
            "refresh token",
            "access token",
            "bearer token",
            "invalid json",
            "json decode",
            "json parse",
            "decoding",
            "serialization",
            "traceback",
            "stack trace",
            "sqlx",
            "postgres",
            "redis",
        ]
        return technicalPhrases.contains { text.localizedCaseInsensitiveContains($0) }
    }

    private static func containsMultiWordEnglishProse(_ text: String) -> Bool {
        text.range(of: #"\b[A-Za-z]{2,}\s+[A-Za-z]{2,}\b"#, options: .regularExpression) != nil
    }

    private static func containsChineseCharacters(_ text: String) -> Bool {
        text.unicodeScalars.contains { scalar in
            (0x4E00 ... 0x9FFF).contains(scalar.value)
                || (0x3400 ... 0x4DBF).contains(scalar.value)
        }
    }

    private static func fallbackClientMessage(statusCode: Int) -> String {
        switch statusCode {
        case 401:
            return "登录状态已失效，请重新登录"
        case 403:
            return "当前没有操作权限"
        case 404:
            return "未找到相关内容，可能已被删除"
        case 409:
            return "当前状态有冲突，请刷新后再试"
        case 413:
            return "文件体积超出上限，请压缩或换一个小一点的文件"
        case 422:
            return "提交的信息格式有误，请检查后再试"
        default:
            return "请求没成功，请稍后再试"
        }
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
