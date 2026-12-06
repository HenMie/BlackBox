import Foundation
import Networking

/// 月历网格纯逻辑(可单测):某年月 → 固定 42 格(6 周),含前后月补位;
/// 首列由 `firstWeekday` 决定(iOS `Calendar.current.firstWeekday`,
/// 中国 locale 通常为 1 = 周日)。
enum CalendarGrid {
    struct Cell: Equatable {
        /// 当月日期(1...31);补位格为前后月的日期数。
        let day: Int
        let isInMonth: Bool
    }

    static func cells(
        year: Int,
        month: Int,
        firstWeekday: Int = 1,
        timeZone: TimeZone = .current
    ) -> [Cell] {
        precondition((1...12).contains(month), "month must be 1-12")
        var calendar = Calendar(identifier: .gregorian)
        calendar.firstWeekday = firstWeekday
        calendar.timeZone = timeZone
        guard let firstOfMonth = calendar.date(from: DateComponents(year: year, month: month, day: 1)) else {
            return []
        }
        let weekday = calendar.component(.weekday, from: firstOfMonth)
        // 当月 1 号相对首列的偏移(周日=1 的分量体系下)。
        let leading = (weekday - firstWeekday + 7) % 7
        let daysInMonth = calendar.range(of: .day, in: .month, for: firstOfMonth)?.count ?? 30
        // 前一个月的总天数(补位用)。
        let prevComponents = DateComponents(year: year, month: month, day: 0)
        let prevMonthDays = calendar.date(from: prevComponents).map { date in
            calendar.component(.day, from: date)
        } ?? 30

        var cells: [Cell] = []
        for offset in 0..<42 {
            let position = offset - leading
            if position < 0 {
                cells.append(Cell(day: prevMonthDays + position + 1, isInMonth: false))
            } else if position < daysInMonth {
                cells.append(Cell(day: position + 1, isInMonth: true))
            } else {
                cells.append(Cell(day: position - daysInMonth + 1, isInMonth: false))
            }
        }
        return cells
    }

    /// 月份显示("2026年8月")。
    static func title(year: Int, month: Int) -> String {
        "\(year)年\(month)月"
    }

    /// 上/下个月的 (year, month)。
    static func adjacent(year: Int, month: Int, delta: Int) -> (year: Int, month: Int) {
        var total = year * 12 + (month - 1) + delta
        let y = total / 12
        total -= y * 12
        return (y, total + 1)
    }

    /// YYYY-MM-DD(与后端契约的 date 字段对齐)。
    static func dateString(year: Int, month: Int, day: Int) -> String {
        String(format: "%04d-%02d-%02d", year, month, day)
    }

    /// 展示用日期（"2026年8月20日"）；格式异常时回退原文。
    static func displayDate(_ dateString: String) -> String {
        let parts = dateString.split(separator: "-")
        guard parts.count == 3,
              let year = Int(parts[0]),
              let month = Int(parts[1]),
              let day = Int(parts[2]),
              (1...12).contains(month),
              (1...31).contains(day) else {
            return dateString
        }
        return "\(year)年\(month)月\(day)日"
    }

    /// 紧凑展示用日期（同年 "8月20日"，跨年 "2025年8月20日"）；格式异常时回退原文。
    static func shortDisplayDate(_ dateString: String, timeZone: TimeZone = .current, now: Date = .now) -> String {
        let parts = dateString.split(separator: "-")
        guard parts.count == 3,
              let year = Int(parts[0]),
              let month = Int(parts[1]),
              let day = Int(parts[2]),
              (1...12).contains(month),
              (1...31).contains(day) else {
            return dateString
        }
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        if year == calendar.component(.year, from: now) {
            return "\(month)月\(day)日"
        }
        return "\(year)年\(month)月\(day)日"
    }
}

/// 月历项(领域模型)。
struct CalendarItem: Identifiable, Equatable {
    enum Kind: Equatable {
        case festival(isLunar: Bool)
        case anniversary
    }

    let id: String
    let kind: Kind
    let title: String
    /// YYYY-MM-DD。
    let date: String
    /// 纪念日接口的真实 UUID;节日为 nil。
    let eventId: String?
    let note: String?
    /// 纪念日才有:记忆同步状态(pending/processing/completed/failed)。
    let memorySyncStatus: String?

    init(_ response: Components.Schemas.CalendarItemResponse) {
        id = "\(response._type):\(response.code):\(response.date)"
        kind = response._type == "anniversary"
            ? .anniversary
            : .festival(isLunar: response.isLunar == true)
        title = response.title
        date = response.date
        if response._type == "anniversary" {
            let prefix = "anniversary:"
            eventId = response.code.hasPrefix(prefix)
                ? String(response.code.dropFirst(prefix.count))
                : response.code
        } else {
            eventId = nil
        }
        note = response.note
        memorySyncStatus = response.memorySyncStatus
    }
}

/// 月历数据层:当月日历项(节日 + 纪念日)+ 有日记的日期打点。
@Observable
@MainActor
final class CalendarStore {
    enum Phase: Equatable {
        case loading
        case loaded
        case failed
    }

    private let client: BlackBoxClient
    let characterId: String
    private let onSessionExpired: () -> Void
    private let now: () -> Date
    /// 只接受最后一次月份/时区请求的响应，避免快速操作时旧请求覆盖新月份。
    private var loadGeneration = 0

    private(set) var phase: Phase = .loading
    private(set) var year: Int
    private(set) var month: Int
    private(set) var timeZone: TimeZone
    private(set) var items: [CalendarItem] = []
    private(set) var diaryDates: Set<String> = []
    private(set) var errorMessage: String?

    init(
        client: BlackBoxClient,
        characterId: String,
        timeZone: TimeZone = .current,
        now: @escaping () -> Date = { .now },
        onSessionExpired: @escaping () -> Void
    ) {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        self.client = client
        self.characterId = characterId
        self.timeZone = timeZone
        self.now = now
        self.onSessionExpired = onSessionExpired
        self.year = calendar.component(.year, from: now())
        self.month = calendar.component(.month, from: now())
    }

    /// 按日期索引的项(点格弹详情用)。
    func items(on date: String) -> [CalendarItem] {
        items.filter { $0.date == date }
    }

    func hasDiary(on date: String) -> Bool {
        diaryDates.contains(date)
    }

    /// 今天的 YYYY-MM-DD(高亮用,所选时区)。
    var todayString: String {
        Self.dateString(for: now(), timeZone: timeZone)
    }

    static func dateString(for date: Date, timeZone: TimeZone) -> String {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        let components = calendar.dateComponents([.year, .month, .day], from: date)
        guard let year = components.year, let month = components.month, let day = components.day else {
            preconditionFailure("Unable to convert date in time zone \(timeZone.identifier)")
        }
        return CalendarGrid.dateString(year: year, month: month, day: day)
    }

    static func date(from dateString: String, timeZone: TimeZone) -> Date? {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        calendar.locale = Locale(identifier: "en_US_POSIX")
        let formatter = DateFormatter()
        formatter.calendar = calendar
        formatter.locale = calendar.locale
        formatter.timeZone = timeZone
        formatter.dateFormat = "yyyy-MM-dd"
        return formatter.date(from: dateString)
    }

    func load() async {
        loadGeneration &+= 1
        let generation = loadGeneration
        let requestedYear = year
        let requestedMonth = month
        do {
            // Calendar and diary markers share one visible load outcome.
            async let monthItems = try client.calendarMonth(characterId: characterId, year: Int32(requestedYear), month: Int32(requestedMonth))
            async let diaryList = try client.listDiaryDates(characterId: characterId, year: Int32(requestedYear), month: Int32(requestedMonth))
            let (response, diaryDateList) = try await (monthItems, diaryList)
            guard generation == loadGeneration, year == requestedYear, month == requestedMonth else { return }
            items = response.items.map(CalendarItem.init)
            diaryDates = Set(diaryDateList)
            errorMessage = nil
            phase = .loaded
        } catch APIError.unauthenticated {
            guard generation == loadGeneration else { return }
            onSessionExpired()
        } catch {
            guard generation == loadGeneration else { return }
            errorMessage = "日历刷新失败，请重试"
            phase = .failed
        }
    }

    func moveMonth(_ delta: Int) async {
        let next = CalendarGrid.adjacent(year: year, month: month, delta: delta)
        year = next.year
        month = next.month
        phase = .loading
        await load()
    }

    func jumpToToday() async {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        year = calendar.component(.year, from: now())
        month = calendar.component(.month, from: now())
        phase = .loading
        await load()
    }

    func updateTimeZone(_ timeZone: TimeZone) async {
        guard self.timeZone != timeZone else { return }
        self.timeZone = timeZone
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        year = calendar.component(.year, from: now())
        month = calendar.component(.month, from: now())
        phase = .loading
        await load()
    }

    /// 纪念日变更后刷新(新建/编辑/删除/重试同步)。
    func reload() async {
        await load()
    }
}
