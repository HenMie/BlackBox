import Foundation
import Networking
import XCTest
@testable import BlackBox

@MainActor
final class ConsumerFeatureParityTests: XCTestCase {
    func testUsageMonthRangeHandlesCurrentAndPastMonths() throws {
        var utcCalendar = Calendar(identifier: .gregorian)
        utcCalendar.timeZone = TimeZone(secondsFromGMT: 0)!
        let march15 = try XCTUnwrap(utcCalendar.date(from: DateComponents(year: 2026, month: 3, day: 15, hour: 12)))

        let current = UsageStore.monthRange(monthOffset: 0, now: march15, timeZone: utcCalendar.timeZone)
        XCTAssertEqual(current.from, "2026-03-01")
        XCTAssertEqual(current.to, "2026-03-15")
        XCTAssertEqual(current.title, "2026年3月")

        let prev = UsageStore.monthRange(monthOffset: -1, now: march15, timeZone: utcCalendar.timeZone)
        XCTAssertEqual(prev.from, "2026-02-01")
        XCTAssertEqual(prev.to, "2026-02-28")
        XCTAssertEqual(prev.title, "2026年2月")
    }

    func testUsageTaskBreakdownAggregatesAndSortsDescending() {
        let rows: [Components.Schemas.TokenUsageSummary] = [
            .init(cacheReadPromptTokens: 0, cacheWritePromptTokens: 0, completionTokens: 20, date: "2026-03-01", estimatedCost: 0.01, promptTokens: 80, taskType: "diary", totalTokens: 100),
            .init(cacheReadPromptTokens: 10, cacheWritePromptTokens: 0, completionTokens: 100, date: "2026-03-01", estimatedCost: 0.05, promptTokens: 400, taskType: "main_chat", totalTokens: 500),
            .init(cacheReadPromptTokens: 0, cacheWritePromptTokens: 0, completionTokens: 50, date: "2026-03-02", estimatedCost: 0.02, promptTokens: 150, taskType: "main_chat", totalTokens: 200),
        ]
        let breakdown = UsageStore.aggregateByTaskType(rows)
        XCTAssertEqual(breakdown.count, 2)
        XCTAssertEqual(breakdown[0].taskType, "main_chat")
        XCTAssertEqual(breakdown[0].label, "对话")
        XCTAssertEqual(breakdown[0].totalTokens, 700)
        XCTAssertEqual(breakdown[0].estimatedCost, 0.07, accuracy: 0.0001)
        XCTAssertEqual(breakdown[1].taskType, "diary")
        XCTAssertEqual(breakdown[1].totalTokens, 100)
    }

    func testProfileBirthdayFormatterRoundTripsYYYYMMDD() throws {
        let parsed = try XCTUnwrap(ProfileBirthdayFormatter.parse("1998-07-19"))
        XCTAssertEqual(ProfileBirthdayFormatter.format(parsed), "1998-07-19")
        XCTAssertNil(ProfileBirthdayFormatter.parse(nil))
        XCTAssertNil(ProfileBirthdayFormatter.parse(""))
        XCTAssertNil(ProfileBirthdayFormatter.parse("not-a-date"))
    }

    func testChatMessageExtractsReasoningContentFromResponse() throws {
        let json = """
        {
          "id": "m-1",
          "conversation_id": "c-1",
          "parent_id": null,
          "role": "assistant",
          "status": "complete",
          "format_version": 2,
          "parts": [
            {"type": "reasoning", "text": "内部思考步骤"},
            {"type": "text", "text": "最终回复"}
          ],
          "metadata": {},
          "created_at": "2026-03-15T10:00:00Z",
          "updated_at": "2026-03-15T10:00:00Z"
        }
        """
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        let response = try decoder.decode(Components.Schemas.StoredMessageResponse.self, from: Data(json.utf8))
        let message = ChatMessage(response)
        XCTAssertEqual(message.reasoning, "内部思考步骤")
        XCTAssertEqual(message.text, "最终回复")
    }
}
