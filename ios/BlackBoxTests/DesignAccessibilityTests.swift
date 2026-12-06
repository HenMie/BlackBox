import XCTest
import SwiftUI
import DesignSystem
@testable import BlackBox

@MainActor
final class DesignAccessibilityTests: XCTestCase {
    func testTextColorPairsMeetAAInBothAppearances() {
        let pairs: [(Color, Color)] = [
            (.bbInk, .bbBackground), (.bbSubtext, .bbBackground),
            (.bbOnAccent, .bbAccent), (.bbAccent, .bbBackground),
            (.bbSubtext, .bbCard), (.bbDanger, .bbCard),
            (.bbDanger, .bbBackground),
            (.bbSubtext, .bbSeparator),
            (.bbInk, Color(uiColor: .secondarySystemGroupedBackground)),
            (.bbSubtext, Color(uiColor: .secondarySystemGroupedBackground)),
            (.bbDanger, Color(uiColor: .secondarySystemGroupedBackground)),
            (.bbSubtext, Color(uiColor: .systemGroupedBackground)),
        ]
        for style: UIUserInterfaceStyle in [.light, .dark] {
            for level: UIUserInterfaceLevel in [.base, .elevated] {
                for contrast: UIAccessibilityContrast in [.normal, .high] {
                    let traits = UITraitCollection { mutableTraits in
                        mutableTraits.userInterfaceStyle = style
                        mutableTraits.userInterfaceLevel = level
                        mutableTraits.accessibilityContrast = contrast
                    }
                    for (foreground, background) in pairs {
                        let values = [
                            luminance(UIColor(foreground).resolvedColor(with: traits)),
                            luminance(UIColor(background).resolvedColor(with: traits)),
                        ].sorted()
                        XCTAssertGreaterThanOrEqual(
                            (values[1] + 0.05) / (values[0] + 0.05),
                            4.5,
                            "Contrast failed for style=\(style.rawValue) level=\(level.rawValue) contrast=\(contrast.rawValue)"
                        )
                    }
                }
            }
        }
    }

    func testPreviewSummaryKeepsShortTextAndTruncatesLongTextCleanly() {
        XCTAssertEqual(DiaryEntrySummary.previewSummary("短正文", maxCharacters: 64), "短正文")
        let long = String(repeating: "庭", count: 80)
        let summary = DiaryEntrySummary.previewSummary(long, maxCharacters: 64)
        XCTAssertEqual(summary, String(repeating: "庭", count: 64) + "…")
    }

    func testMomentCardTextMetricsDistinguishesShortAndLongContent() {
        let short = "窗边的书读到一半，天色慢慢暗下来。今天有一点安静，也有一点值得记住的小事。"
        let long = "长文起点。" + String(repeating: short, count: 8) + "长文终点。"
        XCTAssertFalse(MomentCardTextMetrics.exceedsLineLimit(short, maxLines: 6, width: 342, dynamicTypeSize: .large))
        XCTAssertFalse(MomentCardTextMetrics.exceedsLineLimit(short, maxLines: 6, width: 700, dynamicTypeSize: .large))
        XCTAssertTrue(MomentCardTextMetrics.exceedsLineLimit(long, maxLines: 6, width: 342, dynamicTypeSize: .large))
        XCTAssertTrue(MomentCardTextMetrics.exceedsLineLimit(long, maxLines: 6, width: 700, dynamicTypeSize: .large))
    }

    private func luminance(_ color: UIColor) -> CGFloat {
        var red: CGFloat = 0, green: CGFloat = 0, blue: CGFloat = 0, alpha: CGFloat = 0
        XCTAssertTrue(color.getRed(&red, green: &green, blue: &blue, alpha: &alpha))
        let values = [red, green, blue].map { $0 <= 0.04045 ? $0 / 12.92 : pow(($0 + 0.055) / 1.055, 2.4) }
        return values[0] * 0.2126 + values[1] * 0.7152 + values[2] * 0.0722
    }
}
