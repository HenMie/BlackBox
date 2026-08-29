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
    let protocol_version: Int?
    let event_id: Int?
    let type: String?
    let data: JSONValue?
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
/// 终止条件:收到 `done` 帧;或 `error` 帧后流结束;或重连次数耗尽。
struct RunStreamer: Sendable {
    let configuration: RunStreamConfiguration

    private static let decoder = JSONDecoder()

    /// `postRun` 每次调用都用同一 Idempotency-Key 发起 POST。
    func events(
        postRun: @escaping @Sendable () async throws -> OpenAPIRuntime.HTTPBody
    ) -> AsyncThrowingStream<RunEvent, any Error> {
        AsyncThrowingStream { continuation in
            let task = Task {
                var seenEventIds = Set<Int>()
                var attempt = 0
                streamLoop: while true {
                    var sawError = false
                    do {
                        let body = try await postRun()
                        for try await frame in body.asDecodedServerSentEvents() {
                            try Task.checkCancellation()
                            guard let raw = frame.data, !raw.isEmpty else { continue }
                            // 兼容非 JSON 终止符(当前后端不发送,如有则过滤)。
                            if raw == "[DONE]" { break streamLoop }
                            guard
                                let data = raw.data(using: .utf8),
                                let envelope = try? Self.decoder.decode(RunEventEnvelope.self, from: data),
                                let type = envelope.type
                            else { continue }
                            // 重放转录时按 event_id 去重。
                            if let eventId = envelope.event_id {
                                guard seenEventIds.insert(eventId).inserted else { continue }
                            }
                            if type == "error" { sawError = true }
                            if type == "heartbeat", !configuration.includeHeartbeats { continue }
                            let event = RunEvent(eventId: envelope.event_id, type: type, data: envelope.data)
                            continuation.yield(event)
                            if event.isTerminal { break streamLoop }
                        }
                        // 流结束但没收到 done:error 帧后的结束按终止处理,
                        // 否则视为断线,进入重连。
                        if sawError { break streamLoop }
                        throw APIError.transport("SSE 流在 done 之前意外结束")
                    } catch is CancellationError {
                        continuation.finish()
                        return
                    } catch let error as APIError {
                        guard error.isReconnectable, attempt < configuration.maxReconnects else {
                            continuation.finish(throwing: error)
                            return
                        }
                        attempt += 1
                        configuration.onReconnect?(attempt, configuration.maxReconnects)
                        try? await Task.sleep(for: configuration.initialBackoff * attempt)
                    } catch {
                        // URLSession/传输层错误:同样走重连预算。
                        guard attempt < configuration.maxReconnects else {
                            continuation.finish(throwing: error)
                            return
                        }
                        attempt += 1
                        configuration.onReconnect?(attempt, configuration.maxReconnects)
                        try? await Task.sleep(for: configuration.initialBackoff * attempt)
                    }
                }
                continuation.finish()
            }
            continuation.onTermination = { _ in task.cancel() }
        }
    }
}

extension APIError {
    /// 是否值得用同一 Idempotency-Key 重放整个 run。
    var isReconnectable: Bool {
        switch self {
        case .transport:
            return true
        case let .http(statusCode, _, message, retryable):
            // 409 still-in-progress:原 run 还在处理,稍后重放可拿到转录;
            // 但 409 "key 被不同请求体占用"不可重试,靠 message 区分。
            if statusCode == 409 { return message.contains("in progress") }
            return retryable || statusCode >= 500
        case .unauthenticated, .decoding:
            return false
        }
    }
}
