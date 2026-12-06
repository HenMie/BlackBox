import XCTest
import Networking
import Persistence
import OpenAPIRuntime
@testable import BlackBox

@MainActor
final class ChatMessageCacheTests: XCTestCase {
    func testCachePreservesPartialStatusMediaAndMetadata() throws {
        let container = try PersistenceModelContainer.makeContainer(inMemory: true)
        let cache = SwiftDataChatMessageCache(container: container)
        let metadata = try JSONDecoder().decode(OpenAPIValueContainer.self, from: Data(#"{"stream_error":{"message":"中途断开"},"usage_status":"unknown","prompt_inspect":{"model_info":{"provider":"openai","model":"example"},"total_token_estimate":14}}"#.utf8))
        let response = Components.Schemas.StoredMessageResponse(
            conversationId: "conversation", createdAt: .now, formatVersion: 1, id: "assistant",
            metadata: metadata, parentId: "user", parts: [
                .text("已收到👋"), .image(mediaId: "image", displayURL: URL(string: "https://example.invalid/media/image")!),
                .sticker(mediaId: "sticker"),
            ], role: "assistant", status: "incomplete", updatedAt: .now
        )
        try cache.replaceMessages([response], conversationId: "conversation")
        let restored = try XCTUnwrap(try cache.loadMessages(conversationId: "conversation").first)
        XCTAssertEqual(ChatMessage(cached: restored), ChatMessage(response))
        let message = ChatMessage(cached: restored)
        XCTAssertEqual(message.status, .incomplete)
        XCTAssertEqual(message.errorMessage, "中途断开")
        XCTAssertEqual(message.usageStatus, "unknown")
        XCTAssertEqual(message.images.count, 1)
        XCTAssertEqual(message.stickerIds, ["sticker"])
        XCTAssertEqual(message.wireParts.compactMap(\.stickerMediaId), ["sticker"])
    }

    func testHistoryStatusIsNeverPromotedToSuccess() {
        for status in ["running", "error", "incomplete", "cancelled"] {
            let message = ChatMessage(cached: .init(id: "a", parentId: nil, role: "assistant", text: "partial", createdAt: .now, status: status))
            XCTAssertEqual(message.status.rawValue, status)
        }
        let unknown = ChatMessage(cached: .init(id: "a", parentId: nil, role: "assistant", text: "partial", createdAt: .now, status: "future-status"))
        XCTAssertEqual(unknown.status, .unknown)
        XCTAssertEqual(unknown.errorMessage, "这条消息的状态暂时无法显示")
        XCTAssertFalse(unknown.errorMessage?.contains("future-status") == true)
    }
}
