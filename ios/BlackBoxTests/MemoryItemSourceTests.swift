import XCTest
@testable import BlackBox

/// 记忆来源解析(tags `source:{kind}`)纯逻辑单测:
/// 手动「告诉 TA」= manual,对话自动 = chat,未知 kind / 缺 tag 宽容为 nil。
final class MemoryItemSourceTests: XCTestCase {

    func testManualTagParsesToManual() {
        XCTAssertEqual(
            MemoryItem.parseSource(from: ["profile:abc", "source:manual"]),
            .manual
        )
    }

    func testChatTagParsesToChat() {
        XCTAssertEqual(
            MemoryItem.parseSource(from: ["source:chat", "profile:abc"]),
            .chat
        )
    }

    func testMissingTagIsNil() {
        XCTAssertNil(MemoryItem.parseSource(from: ["profile:abc"]))
        XCTAssertNil(MemoryItem.parseSource(from: []))
        XCTAssertNil(MemoryItem.parseSource(from: nil))
    }

    func testUnknownKindIsNil() {
        // 未来新增 kind(如 diary)不crash、不误标,等 UI 支持后再显示。
        XCTAssertNil(MemoryItem.parseSource(from: ["source:diary"]))
        XCTAssertNil(MemoryItem.parseSource(from: ["source:"]))
    }

    func testFirstSourceTagWins() {
        // 与 profile 归因一致的宽容策略:取第一个 `source:` tag。
        XCTAssertEqual(
            MemoryItem.parseSource(from: ["source:manual", "source:chat"]),
            .manual
        )
    }
}
