import XCTest
@testable import BlackBox

/// 时区偏好(三期)纯逻辑单测:本地持久化 / 生效标识符 / 展示名。
final class TimezoneSelectionTests: XCTestCase {

    private func freshDefaults() -> UserDefaults {
        let suite = "TimezoneSelectionTests-\(UUID().uuidString)"
        let defaults = UserDefaults(suiteName: suite)!
        defaults.removePersistentDomain(forName: suite)
        return defaults
    }

    func testLoadDefaultsToSystem() {
        let defaults = freshDefaults()
        XCTAssertEqual(TimezoneSelection.load(defaults: defaults), .system)
    }

    func testPersistRoundTrip() {
        let defaults = freshDefaults()
        TimezoneSelection.custom("Asia/Tokyo").persist(defaults: defaults)
        XCTAssertEqual(TimezoneSelection.load(defaults: defaults), .custom("Asia/Tokyo"))
        // 切回跟随系统:清掉自定义值,避免脏数据复活。
        TimezoneSelection.system.persist(defaults: defaults)
        XCTAssertEqual(TimezoneSelection.load(defaults: defaults), .system)
    }

    func testSystemIdentifierFollowsDevice() {
        XCTAssertEqual(TimezoneSelection.system.identifier, TimeZone.current.identifier)
        XCTAssertEqual(TimezoneSelection.custom("Asia/Shanghai").identifier, "Asia/Shanghai")
    }

    func testDisplayTitleMapsCommonAndFallsBack() {
        XCTAssertEqual(TimezoneSelection.system.displayTitle, "跟随系统")
        XCTAssertEqual(TimezoneSelection.custom("Asia/Shanghai").displayTitle, "中国标准时间")
        // 非常用名单回退 IANA 标识符(不崩溃、不误标)。
        XCTAssertEqual(TimezoneSelection.custom("Pacific/Kiritimati").displayTitle, "Pacific/Kiritimati")
    }
}
