import XCTest
@testable import BlackBox

/// 会话时间格式化(P3):今天=时刻,更早=日期(同年省略年份)。
final class ConversationTimeFormatterTests: XCTestCase {
    private var calendar: Calendar {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = TimeZone(identifier: "Asia/Shanghai")!
        return calendar
    }

    private func date(_ components: DateComponents) -> Date {
        calendar.date(from: components)!
    }

    func testTodayShowsClockTime() {
        // 用真实"现在":必然命中 isDateInToday,格式 HH:mm。
        let text = ConversationTimeFormatter.string(for: .now, calendar: calendar)
        XCTAssertTrue(text.wholeMatch(of: /\d{2}:\d{2}/) != nil, "得到 \(text)")
    }

    func testSameYearEarlierDateOmitsYear() {
        // 固定历史日期(2001 年,绝不可能是"今天"):同年显示 M月d日。
        let day = date(.init(year: 2001, month: 3, day: 8))
        let now = date(.init(year: 2001, month: 12, day: 1))
        XCTAssertEqual(ConversationTimeFormatter.string(for: day, now: now, calendar: calendar), "3月8日")
    }

    func testDifferentYearShowsFullDate() {
        let day = date(.init(year: 1999, month: 12, day: 31))
        let now = date(.init(year: 2001, month: 1, day: 1))
        XCTAssertEqual(ConversationTimeFormatter.string(for: day, now: now, calendar: calendar), "1999年12月31日")
    }
}
