import Foundation
import OpenAPIRuntime

/// 消息 parts 的构造与读取帮手(聊天页 P4:文本 + 图片收发)。
/// 线格式与 Web 端一致:图片 part 的 `image` 字段存展示 URL,
/// 真正的资产引用放在 `provider_metadata.blackbox.media_asset_id`。
public extension Components.Schemas.MessagePart {
    /// 文本 part。
    static func text(_ text: String) -> Self {
        .case1(.init(text: text, _type: .text))
    }

    /// 思考过程 part（推理模型输出）。
    static func reasoning(_ text: String) -> Self {
        .case2(.init(text: text, _type: .reasoning))
    }

    /// 图片 part(媒体已上传,引用其 asset id)。
    static func image(mediaId: String, displayURL: URL, filename: String? = nil, mimeType: String? = nil) -> Self {
        .case3(.init(
            filename: filename,
            image: displayURL.absoluteString,
            mimeType: mimeType,
            providerMetadata: try? OpenAPIValueContainer(unvalidatedValue: [
                "blackbox": ["media_asset_id": mediaId],
            ]),
            _type: .image
        ))
    }

    /// 贴纸 part(三期):资产已在贴纸库里,直接引用 media_asset_id;
    /// 后端 data-sticker 类型会把它落进 chat_message_assets 参与上下文。
    static func sticker(mediaId: String) -> Self {
        let data: OpenAPIValueContainer
        do {
            data = try OpenAPIValueContainer(unvalidatedValue: ["media_asset_id": mediaId])
        } catch {
            // 字典字面量总能编码,理论不可达;兜底成空文本 part 防御。
            return .case1(.init(text: "", _type: .text))
        }
        return .case5(.init(data: data, _type: .dataSticker))
    }

    /// 文本内容(text part);其它类型返回 nil。
    var textValue: String? {
        if case let .case1(payload) = self { return payload.text }
        return nil
    }

    /// 思考过程文本(reasoning part);其它类型返回 nil。
    var reasoningValue: String? {
        if case let .case2(payload) = self { return payload.text }
        return nil
    }

    /// 图片引用:展示 URL + 媒体资产 id(从 provider_metadata 解析,可能没有)。
    var imageReference: (url: String, mediaId: String?)? {
        guard case let .case3(payload) = self else { return nil }
        let mediaId = (payload.providerMetadata?.value as? [String: Any])
            .flatMap { $0["blackbox"] as? [String: Any] }
            .flatMap { $0["media_asset_id"] as? String }
        return (payload.image, mediaId)
    }

    /// 贴纸媒体引用(data-sticker part 的 media_asset_id);其它类型返回 nil。
    var stickerMediaId: String? {
        guard case let .case5(payload) = self,
              let object = payload.data.value as? [String: Any]
        else { return nil }
        return object["media_asset_id"] as? String
    }
}

/// StoredMessageResponse 的便捷读取(聊天页渲染与"查看设定与消耗"弹层用)。
public extension Components.Schemas.StoredMessageResponse {
    /// 所有文本 part 拼接(渲染气泡正文)。
    var textContent: String {
        parts.compactMap(\.textValue).joined(separator: "\n")
    }

    /// 是否已珍藏（读取服务端返回的 `bookmarked`，缺失时回落 `metadata.bookmarked`）。
    var isBookmarked: Bool {
        if let bookmarked { return bookmarked }
        if let object = metadata.value as? [String: Any],
           let flag = object["bookmarked"] as? Bool {
            return flag
        }
        return false
    }

    /// 所有思考过程 part 拼接(推理模型输出;无则返回 nil)。
    var reasoningContent: String? {
        let joined = parts.compactMap(\.reasoningValue)
            .map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
            .filter { !$0.isEmpty }
            .joined(separator: "\n\n")
        return joined.isEmpty ? nil : joined
    }

    /// 所有图片 part 的引用。
    var imageReferences: [(url: String, mediaId: String?)] {
        parts.compactMap(\.imageReference)
    }

    /// 所有贴纸 part 的媒体引用(顺序保留)。
    var stickerMediaIds: [String] {
        parts.compactMap(\.stickerMediaId)
    }

    /// metadata 里的 prompt_inspect 摘要(模型信息 + token 估算),
    /// 后端在生成完成时持久化;没有则返回 nil。
    var promptInspectSummary: PromptInspectSummary? {
        guard let object = metadata.value as? [String: Any],
              let inspect = object["prompt_inspect"] as? [String: Any]
        else { return nil }
        let modelInfo = inspect["model_info"] as? [String: Any]
        return PromptInspectSummary(
            provider: modelInfo?["provider"] as? String,
            model: modelInfo?["model"] as? String,
            baseURL: modelInfo?["base_url"] as? String,
            totalTokenEstimate: (inspect["total_token_estimate"] as? NSNumber)?.intValue
        )
    }
}

/// prompt_inspect 的简版摘要(弹层展示用,字段均可能缺失)。
public struct PromptInspectSummary: Sendable, Equatable, Codable {
    public let provider: String?
    public let model: String?
    public let baseURL: String?
    public let totalTokenEstimate: Int?

    public init(provider: String?, model: String?, baseURL: String?, totalTokenEstimate: Int?) {
        self.provider = provider
        self.model = model
        self.baseURL = baseURL
        self.totalTokenEstimate = totalTokenEstimate
    }
}
