import XCTest
@testable import BlackBox

/// 流式分段器(P4 逐段淡入):~22 字切段,尽量在标点 / 空白处断开。
@MainActor
final class StreamingSegmentsTests: XCTestCase {
    func testShortTextIsSingleSegment() {
        XCTAssertEqual(ChatStore.segments(of: "今天天气不错。"), ["今天天气不错。"])
    }

    func testEmptyTextProducesNoSegments() {
        XCTAssertEqual(ChatStore.segments(of: ""), [])
    }

    func testPunctuationBeforeThresholdDoesNotSplit() {
        // 第 5 字是句号但不足 22 字:不切,整段返回。
        let text = "你好。这里是同一句话的后半部分,还没够长。"
        XCTAssertEqual(ChatStore.segments(of: text), [text])
    }

    func testSplitsAtPunctuationAfterThreshold() {
        // 21 个普通字 + 句号:第 22 字是标点,恰好触发切段。
        let head = String(repeating: "字", count: 21) + "。"
        let text = head + "下一段开始"
        XCTAssertEqual(ChatStore.segments(of: text), [head, "下一段开始"])
    }

    func testSplitsRepeatedlyAtWhitespace() {
        // 两个足够长的片段各以空格结尾:切成两段。
        let first = String(repeating: "a", count: 22) + " "
        let second = String(repeating: "b", count: 23)
        XCTAssertEqual(ChatStore.segments(of: first + second), [first, second])
    }

    func testLongTextWithoutBreakPointStaysSingleSegment() {
        // 没有标点 / 空白:不做硬切,整段返回。
        let text = String(repeating: "永", count: 80)
        XCTAssertEqual(ChatStore.segments(of: text), [text])
    }
}
