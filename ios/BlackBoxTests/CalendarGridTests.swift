import XCTest
@testable import BlackBox

/// 月历网格纯逻辑(三期)单测:42 格结构 / 首列偏移 / 前后月补位 /
/// 月份切换边界 / 日期串格式。
final class CalendarGridTests: XCTestCase {

    func testGridAlwaysHasFortyTwoCells() {
        for month in 1...12 {
            let cells = CalendarGrid.cells(year: 2026, month: month)
            XCTAssertEqual(cells.count, 42, "固定 6 周网格")
            let inMonth = cells.filter(\.isInMonth).count
            let days = Calendar(identifier: .gregorian)
                .range(of: .day, in: .month, for: Calendar(identifier: .gregorian)
                    .date(from: DateComponents(year: 2026, month: month, day: 1))!)!.count
            XCTAssertEqual(inMonth, days, "当月格数等于当月天数")
        }
    }

    func testLeadingOffsetPlacesFirstDayUnderWeekdayColumn() {
        // 2026-08-01 是周六;周日起排(firstWeekday=1)→ 偏移 6(前 6 格为 7 月尾)。
        let cells = CalendarGrid.cells(year: 2026, month: 8, firstWeekday: 1)
        XCTAssertEqual(cells[0], CalendarGrid.Cell(day: 26, isInMonth: false), "7 月 26 日补位")
        XCTAssertEqual(cells[6], CalendarGrid.Cell(day: 1, isInMonth: true), "8 月 1 日落在周六列")
        // 周一起排(firstWeekday=2)→ 偏移 5。
        let mondayFirst = CalendarGrid.cells(year: 2026, month: 8, firstWeekday: 2)
        XCTAssertEqual(mondayFirst[5], CalendarGrid.Cell(day: 1, isInMonth: true))
    }

    func testTrailingCellsCarryNextMonthDays() {
        // 2026-02:28 天,周日起(2/1 是周日)→ 无前置补位,尾部 14 格为 3 月。
        let cells = CalendarGrid.cells(year: 2026, month: 2, firstWeekday: 1)
        XCTAssertEqual(cells[0], CalendarGrid.Cell(day: 1, isInMonth: true))
        XCTAssertEqual(cells[27], CalendarGrid.Cell(day: 28, isInMonth: true))
        XCTAssertEqual(cells[28], CalendarGrid.Cell(day: 1, isInMonth: false), "3 月 1 日")
        XCTAssertEqual(cells[41], CalendarGrid.Cell(day: 14, isInMonth: false))
    }

    func testAdjacentMonthWrapsYearBoundary() {
        XCTAssertEqual(CalendarGrid.adjacent(year: 2026, month: 1, delta: -1).year, 2025)
        XCTAssertEqual(CalendarGrid.adjacent(year: 2026, month: 1, delta: -1).month, 12)
        XCTAssertEqual(CalendarGrid.adjacent(year: 2026, month: 12, delta: 1).year, 2027)
        XCTAssertEqual(CalendarGrid.adjacent(year: 2026, month: 12, delta: 1).month, 1)
        XCTAssertEqual(CalendarGrid.adjacent(year: 2026, month: 6, delta: -5).month, 1)
        XCTAssertEqual(CalendarGrid.adjacent(year: 2026, month: 6, delta: 7).month, 1)
        XCTAssertEqual(CalendarGrid.adjacent(year: 2026, month: 6, delta: 7).year, 2027)
    }

    func testDateStringIsZeroPadded() {
        XCTAssertEqual(CalendarGrid.dateString(year: 2026, month: 8, day: 3), "2026-08-03")
        XCTAssertEqual(CalendarGrid.dateString(year: 2026, month: 12, day: 31), "2026-12-31")
    }
}
