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

    func testSameDayClockTimeShiftsWithSelectedTimeZone() throws {
        var utc = Calendar(identifier: .gregorian)
        utc.timeZone = TimeZone(secondsFromGMT: 0)!
        let instant = try XCTUnwrap(utc.date(from: DateComponents(year: 2026, month: 3, day: 15, hour: 16, minute: 30)))
        let now = try XCTUnwrap(utc.date(from: DateComponents(year: 2026, month: 3, day: 15, hour: 20, minute: 0)))

        let tokyo = try XCTUnwrap(TimeZone(identifier: "Asia/Tokyo"))
        let losAngeles = try XCTUnwrap(TimeZone(identifier: "America/Los_Angeles"))

        XCTAssertEqual(ConversationTimeFormatter.string(for: instant, now: now, timeZone: utc.timeZone), "16:30")
        XCTAssertEqual(ConversationTimeFormatter.string(for: instant, now: now, timeZone: tokyo), "01:30")
        XCTAssertEqual(ConversationTimeFormatter.string(for: instant, now: now, timeZone: losAngeles), "09:30")

        // Calendar overload also respects calendar.timeZone instead of device default.
        var tokyoCalendar = Calendar(identifier: .gregorian)
        tokyoCalendar.timeZone = tokyo
        XCTAssertEqual(ConversationTimeFormatter.string(for: instant, now: now, calendar: tokyoCalendar), "01:30")
    }

    func testDayAndYearBoundariesRespectTimeZoneAndUsageFormatting() throws {
        var utc = Calendar(identifier: .gregorian)
        utc.timeZone = TimeZone(secondsFromGMT: 0)!
        let tokyo = try XCTUnwrap(TimeZone(identifier: "Asia/Tokyo"))

        // 2026-03-15 23:30 UTC vs 2026-03-16 01:00 UTC:
        // In UTC these are different days ("3月15日"); in Asia/Tokyo (+9) both are 2026-03-16 ("08:30").
        let crossDayInstant = try XCTUnwrap(utc.date(from: DateComponents(year: 2026, month: 3, day: 15, hour: 23, minute: 30)))
        let crossDayNow = try XCTUnwrap(utc.date(from: DateComponents(year: 2026, month: 3, day: 16, hour: 1, minute: 0)))
        XCTAssertEqual(ConversationTimeFormatter.string(for: crossDayInstant, now: crossDayNow, timeZone: utc.timeZone), "3月15日")
        XCTAssertEqual(ConversationTimeFormatter.string(for: crossDayInstant, now: crossDayNow, timeZone: tokyo), "08:30")
        XCTAssertEqual(UsageFormatting.entryTimestamp(crossDayInstant, now: crossDayNow, timeZone: utc.timeZone), "3月15日")
        XCTAssertEqual(UsageFormatting.entryTimestamp(crossDayInstant, now: crossDayNow, timeZone: tokyo), "08:30")

        // 2025-12-31 20:00 UTC vs 2026-01-05 12:00 UTC:
        // In UTC it's prior year ("2025年12月31日"); in Asia/Tokyo (+9) it's 2026-01-01 ("1月1日").
        let crossYearInstant = try XCTUnwrap(utc.date(from: DateComponents(year: 2025, month: 12, day: 31, hour: 20, minute: 0)))
        let crossYearNow = try XCTUnwrap(utc.date(from: DateComponents(year: 2026, month: 1, day: 5, hour: 12, minute: 0)))
        XCTAssertEqual(UsageFormatting.entryTimestamp(crossYearInstant, now: crossYearNow, timeZone: utc.timeZone), "2025年12月31日")
        XCTAssertEqual(UsageFormatting.entryTimestamp(crossYearInstant, now: crossYearNow, timeZone: tokyo), "1月1日")
    }
}
