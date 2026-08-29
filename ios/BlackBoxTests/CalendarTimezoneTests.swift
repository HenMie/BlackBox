import XCTest
@testable import BlackBox
import Networking

@MainActor
final class CalendarTimezoneTests: XCTestCase {
    func testSameInstantCanBelongToDifferentLocalDates() {
        let instant = Date(timeIntervalSince1970: 0)
        let tokyo = TimeZone(identifier: "Asia/Tokyo")!
        let losAngeles = TimeZone(identifier: "America/Los_Angeles")!

        XCTAssertEqual(CalendarStore.dateString(for: instant, timeZone: tokyo), "1970-01-01")
        XCTAssertEqual(CalendarStore.dateString(for: instant, timeZone: losAngeles), "1969-12-31")
    }

    func testDateRoundTripUsesSelectedTimezoneAcrossDST() {
        let timeZone = TimeZone(identifier: "America/Los_Angeles")!
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        let date = calendar.date(from: DateComponents(year: 2026, month: 3, day: 8, hour: 23, minute: 30))!

        let dateString = CalendarStore.dateString(for: date, timeZone: timeZone)
        let parsed = CalendarStore.date(from: dateString, timeZone: timeZone)

        XCTAssertEqual(dateString, "2026-03-08")
        XCTAssertNotNil(parsed)
        XCTAssertEqual(CalendarStore.dateString(for: parsed!, timeZone: timeZone), dateString)
    }

    func testCalendarStoreInitialMonthUsesInjectedClockAndTimezone() {
        let timeZone = TimeZone(identifier: "Asia/Tokyo")!
        let fixedDate = Date(timeIntervalSince1970: 0)
        let store = CalendarStore(
            client: BlackBoxClient(baseURL: URL(string: "http://127.0.0.1:8080")!),
            characterId: "character-a",
            timeZone: timeZone,
            now: { fixedDate },
            onSessionExpired: {}
        )

        XCTAssertEqual(store.timeZone, timeZone)
        XCTAssertEqual(store.year, 1970)
        XCTAssertEqual(store.month, 1)
        XCTAssertEqual(store.todayString, "1970-01-01")
    }

    func testCalendarAnniversaryItemKeepsTheServerEventIDSeparateFromDisplayID() {
        let response = Components.Schemas.CalendarItemResponse(
            code: "anniversary:8b6d4f4e-6b2e-4e68-9ef1-2d8d2d7f8f1a",
            date: "2026-08-28",
            title: "相识日",
            _type: "anniversary"
        )

        let item = CalendarItem(response)

        XCTAssertEqual(item.eventId, "8b6d4f4e-6b2e-4e68-9ef1-2d8d2d7f8f1a")
        XCTAssertTrue(item.id.contains("2026-08-28"))
    }
}
