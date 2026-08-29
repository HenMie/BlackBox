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

    func testErrorEventIsTerminalWithoutReconnect() async throws {
        let calls = CallCounter()
        let streamer = RunStreamer(configuration: .init(maxReconnects: 2, initialBackoff: .zero))

        let output = try await collect(streamer.events {
            _ = calls.next()
            return testBody(testEvent(1, "error", data: "{\"error\":\"模型失败\"}"))
        })

        XCTAssertEqual(calls.value, 1)
        XCTAssertEqual(output.map(\.type), ["error"])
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
    let payload = data.map { ",\"data\":\($0)" } ?? ""
    return "data: {\"event_id\":\(id),\"type\":\"\(type)\"\(payload)}\n\n"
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
