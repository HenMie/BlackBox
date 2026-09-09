import XCTest
import SwiftUI
import DesignSystem

@MainActor
final class DesignAccessibilityTests: XCTestCase {
    func testTextColorPairsMeetAAInBothAppearances() {
        let pairs: [(Color, Color)] = [
            (.bbInk, .bbBackground), (.bbSubtext, .bbBackground),
            (.bbOnAccent, .bbAccent), (.bbAccent, .bbBackground),
            (.bbSubtext, .bbCard), (.bbDanger, .bbCard),
            (.bbInk, Color(uiColor: .secondarySystemGroupedBackground)),
            (.bbSubtext, Color(uiColor: .secondarySystemGroupedBackground)),
            (.bbSubtext, Color(uiColor: .systemGroupedBackground)),
        ]
        for style: UIUserInterfaceStyle in [.light, .dark] {
            let traits = UITraitCollection(userInterfaceStyle: style)
            for (foreground, background) in pairs {
                let values = [luminance(UIColor(foreground).resolvedColor(with: traits)), luminance(UIColor(background).resolvedColor(with: traits))].sorted()
                XCTAssertGreaterThanOrEqual((values[1] + 0.05) / (values[0] + 0.05), 4.5)
            }
        }
    }

    private func luminance(_ color: UIColor) -> CGFloat {
        var red: CGFloat = 0, green: CGFloat = 0, blue: CGFloat = 0, alpha: CGFloat = 0
        XCTAssertTrue(color.getRed(&red, green: &green, blue: &blue, alpha: &alpha))
        let values = [red, green, blue].map { $0 <= 0.04045 ? $0 / 12.92 : pow(($0 + 0.055) / 1.055, 2.4) }
        return values[0] * 0.2126 + values[1] * 0.7152 + values[2] * 0.0722
    }
}
