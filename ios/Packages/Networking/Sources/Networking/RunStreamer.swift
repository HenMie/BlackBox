import Foundation
import OpenAPIRuntime

/// 一条 SSE 业务事件(已拆信封,见 openapi-mvp.md 6.1)。
public struct RunEvent: Sendable, Equatable {
    /// 服务端递增序号,与 SSE `id:` 行一致;重放时用它去重。
    public let eventId: Int?
    /// 事件名(`message_start` / `content_chunk` / `done` / ...)。
    public let type: String
    /// 各事件的负载,自由形态 JSON。
    public let data: JSONValue?

    public init(eventId: Int?, type: String, data: JSONValue?) {
        self.eventId = eventId
        self.type = type
        self.data = data
    }

    /// 是否为终止帧。
    public var isTerminal: Bool { type == "done" }
}

/// SSE 帧 JSON 信封。
struct RunEventEnvelope: Decodable {
    let protocol_version: Int
    let event_id: Int
    let type: String
    let data: JSONValue
}

public struct RunStreamConfiguration: Sendable {
    /// 断线后整体重放(同一 Idempotency-Key 重新 POST)的最大次数。
    public var maxReconnects: Int
    /// 首次重连退避间隔,之后线性递增。
    public var initialBackoff: Duration
    /// 是否把 heartbeat 帧也交给上层(默认解析层跳过)。
    public var includeHeartbeats: Bool
    /// 断线后每次整体重放前的回调(attempt 从 1 开始),
    /// 供 UI 显示"连接中…";重放耗尽时流以错误收尾,由上层展示"连接失败"。
    public var onReconnect: (@Sendable (_ attempt: Int, _ maxAttempts: Int) -> Void)?

    public init(
        maxReconnects: Int = 2,
        initialBackoff: Duration = .milliseconds(500),
        includeHeartbeats: Bool = false,
        onReconnect: (@Sendable (_ attempt: Int, _ maxAttempts: Int) -> Void)? = nil
    ) {
        self.maxReconnects = maxReconnects
        self.initialBackoff = initialBackoff
        self.includeHeartbeats = includeHeartbeats
        self.onReconnect = onReconnect
    }
}

/// run SSE 流封装。
///
/// 断线重连语义(openapi-mvp.md 6.4):没有事件级断点续传,重连 =
/// 用同一个 Idempotency-Key 重新 POST 整个 run,按 `event_id` 去重。
/// 只有有效 `done` 帧表示服务端已提交终态。错误帧后的 EOF 仍须恢复。
struct RunStreamer: Sendable {
    let configuration: RunStreamConfiguration

    /// `postRun` 每次调用都用同一 Idempotency-Key 发起 POST。
    func events(
        postRun: @escaping @Sendable () async throws -> OpenAPIRuntime.HTTPBody
    ) -> AsyncThrowingStream<RunEvent, any Error> {
        AsyncThrowingStream { continuation in
            let task = Task {
                var highestEventId = 0
                var sawError = false
                var attempt = 0
                do {
                    while true {
                        try Task.checkCancellation()
                        do {
                            let body = try await postRun()
                            var previousEventId = 0
                            for try await frame in body.asDecodedServerSentEvents() {
                                try Task.checkCancellation()
                                guard let raw = frame.data, !raw.isEmpty else { continue }
                                let envelope: RunEventEnvelope
                                do {
                                    envelope = try JSONDecoder().decode(RunEventEnvelope.self, from: Data(raw.utf8))
                                } catch {
                                    throw APIError.decoding("SSE 事件信封无效")
                                }
                                guard envelope.protocol_version == 1,
                                      envelope.event_id == previousEventId + 1,
                                      frame.id == String(envelope.event_id),
                                      frame.event == envelope.type,
                                      !envelope.type.isEmpty else {
                                    throw APIError.decoding("SSE 版本、事件类型或序号不一致")
                                }
                                previousEventId = envelope.event_id
                                if envelope.type == "error" { sawError = true }
                                if envelope.type == "done" {
                                    try Self.validateTerminal(envelope.data, sawError: sawError)
                                }
                                guard envelope.event_id > highestEventId else { continue }
                                highestEventId = envelope.event_id
                                if envelope.type == "heartbeat", !configuration.includeHeartbeats { continue }
                                let event = RunEvent(eventId: envelope.event_id, type: envelope.type, data: envelope.data)
                                continuation.yield(event)
                                if event.isTerminal {
                                    continuation.finish()
                                    return
                                }
                            }
                            throw APIError.transport("SSE 流在 done 之前意外结束")
                        } catch {
                            try Task.checkCancellation()
                            let reconnectable = (error as? APIError)?.isReconnectable ?? !(error is CancellationError)
                            guard reconnectable, attempt < configuration.maxReconnects else { throw error }
                            attempt += 1
                            configuration.onReconnect?(attempt, configuration.maxReconnects)
                            try await Task.sleep(for: configuration.initialBackoff * attempt)
                        }
                    }
                } catch {
                    continuation.finish(throwing: error)
                }
            }
            continuation.onTermination = { _ in task.cancel() }
        }
    }

    private static func validateTerminal(_ data: JSONValue, sawError: Bool) throws {
        guard case let .object(fields) = data,
              case let .string(messageId) = fields["message_id"], !messageId.isEmpty,
              case let .string(reason) = fields["finishReason"], !reason.isEmpty,
              case let .string(status) = fields["status"],
              ["complete", "error", "incomplete", "cancelled"].contains(status),
              (status == "error") == (reason == "error"),
              (status == "incomplete") == (reason == "interrupted"),
              (status == "cancelled") == (reason == "cancelled"),
              !(status == "complete" && sawError) else {
            throw APIError.decoding("SSE done 缺少有效的消息终态")
        }
    }
}

extension APIError {
    /// 是否值得用同一 Idempotency-Key 重放整个 run。
    var isReconnectable: Bool {
        switch self {
        case .transport:
            return true
        case let .http(statusCode, code, message, retryable):
            // 409 still-in-progress:原 run 还在处理,稍后重放可拿到转录;
            // 但 409 "key 被不同请求体占用"不可重试,靠 message 区分。
            if statusCode == 409 { return code == "run_in_progress" || (code == nil && message.contains("in progress")) }
            return retryable || statusCode >= 500
        case .unauthenticated, .decoding:
            return false
        }
    }
}
