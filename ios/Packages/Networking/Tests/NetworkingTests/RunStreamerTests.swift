import Foundation
import OpenAPIRuntime
import XCTest
@testable import Networking

final class RunStreamerTests: XCTestCase {
    func testReconnectDeduplicatesReplayEvents() async throws {
        let calls = CallCounter()
        let streamer = RunStreamer(configuration: .init(maxReconnects: 1, initialBackoff: .zero))

        let output = try await collect(streamer.events {
            if calls.next() == 1 {
                return testDisconnectingBody(
                    testEvent(1, "message_start") + testEvent(2, "content_chunk", data: "{\"content\":\"你好\"}")
                )
            }
            return testBody(
                testEvent(1, "message_start"),
                testEvent(2, "content_chunk", data: "{\"content\":\"你好\"}"),
                testEvent(3, "done")
            )
        })

        XCTAssertEqual(calls.value, 2)
        XCTAssertEqual(output.map(\.eventId), [1, 2, 3])
        XCTAssertEqual(output.map(\.type), ["message_start", "content_chunk", "done"])
    }

    func testErrorWithoutDoneRequiresRecovery() async throws {
        let calls = CallCounter()
        let streamer = RunStreamer(configuration: .init(maxReconnects: 2, initialBackoff: .zero))

        let output = try await collect(streamer.events {
            _ = calls.next()
            if calls.value == 1 { return testBody(testEvent(1, "error", data: "{\"error\":\"模型失败\"}")) }
            return testBody(testEvent(1, "error", data: "{\"error\":\"模型失败\"}"), testEvent(2, "done", data: "{\"message_id\":\"assistant\",\"status\":\"error\",\"finishReason\":\"error\"}"))
        })

        XCTAssertEqual(calls.value, 2)
        XCTAssertEqual(output.map(\.type), ["error", "done"])
    }

    func testRetryMatrix() async throws {
        let cases: [(APIError, Bool)] = [
            (.http(statusCode: 409, code: nil, message: "run in progress", retryable: false), true),
            (.http(statusCode: 409, code: nil, message: "idempotency conflict", retryable: false), false),
            (.unauthenticated, false),
            (.http(statusCode: 503, code: nil, message: "upstream", retryable: false), true),
            (.http(statusCode: 500, code: nil, message: "server error", retryable: false), true),
        ]

        for (error, shouldRetry) in cases {
            let calls = CallCounter()
            let streamer = RunStreamer(configuration: .init(maxReconnects: 1, initialBackoff: .zero))
            let stream = streamer.events {
                if calls.next() == 1 { throw error }
                return testBody(testEvent(1, "done"))
            }

            if shouldRetry {
                let output = try await collect(stream)
                XCTAssertEqual(output.map(\.type), ["done"])
                XCTAssertEqual(calls.value, 2)
            } else {
                do {
                    _ = try await collect(stream)
                    XCTFail("expected non-retryable error: \(error)")
                } catch let actual as APIError {
                    XCTAssertEqual(actual, error)
                    XCTAssertEqual(calls.value, 1)
                }
            }
        }
    }

    func testInvalidEnvelopeAndTerminalDoNotBecomeSuccessfulRuns() async {
        let invalid = [
            "data: [DONE]\n\n",
            "data: {broken}\n\n",
            testEvent(1, "done", data: "{}"),
            testEvent(2, "done"),
            testEvent(1, "done").replacingOccurrences(of: "event: done", with: "event: content_chunk"),
        ]
        for transcript in invalid {
            let calls = CallCounter()
            let streamer = RunStreamer(configuration: .init(maxReconnects: 2, initialBackoff: .zero))
            do {
                _ = try await collect(streamer.events { _ = calls.next(); return testBody(transcript) })
                XCTFail("invalid transcript must fail")
            } catch let error as APIError {
                guard case .decoding = error else { return XCTFail("expected decoding failure") }
            } catch { XCTFail("unexpected error: \(error)") }
            XCTAssertEqual(calls.value, 1)
        }
    }

    func testFirstDeltaArrivesBeforeUpstreamReleasesDone() async throws {
        let (bytes, source) = AsyncThrowingStream<HTTPBody.ByteChunk, any Error>.makeStream()
        let streamer = RunStreamer(configuration: .init(maxReconnects: 0))
        var iterator = streamer.events { HTTPBody(bytes, length: .unknown) }.makeAsyncIterator()
        source.yield(ArraySlice(testEvent(1, "content_chunk", data: "{\"content\":\"你好👋\"}").utf8))
        let first = try await iterator.next()
        XCTAssertEqual(first?.type, "content_chunk")
        source.yield(ArraySlice(testEvent(2, "done").utf8))
        source.finish()
        let done = try await iterator.next()
        XCTAssertEqual(done?.type, "done")
        let end = try await iterator.next()
        XCTAssertNil(end)
    }

    private func collect(_ stream: AsyncThrowingStream<RunEvent, any Error>) async throws -> [RunEvent] {
        var result: [RunEvent] = []
        for try await item in stream { result.append(item) }
        return result
    }

}

private final class CallCounter: @unchecked Sendable {
    private let lock = NSLock()
    private var count = 0

    @discardableResult
    func next() -> Int {
        lock.lock()
        defer { lock.unlock() }
        count += 1
        return count
    }

    var value: Int {
        lock.lock()
        defer { lock.unlock() }
        return count
    }
}

private func testEvent(_ id: Int, _ type: String, data: String? = nil) -> String {
    let payload = data ?? (type == "done"
        ? "{\"message_id\":\"assistant\",\"finishReason\":\"stop\",\"status\":\"complete\"}"
        : "{}")
    return "id: \(id)\nevent: \(type)\ndata: {\"protocol_version\":1,\"event_id\":\(id),\"type\":\"\(type)\",\"data\":\(payload)}\n\n"
}

private func testBody(_ events: String...) -> HTTPBody {
    HTTPBody(Data(events.joined().utf8))
}

private func testDisconnectingBody(_ text: String) -> HTTPBody {
    let stream = AsyncThrowingStream<HTTPBody.ByteChunk, any Error> { continuation in
        continuation.yield(ArraySlice(text.utf8))
        continuation.finish(throwing: APIError.transport("SSE 断线"))
    }
    return HTTPBody(stream, length: .unknown)
}
