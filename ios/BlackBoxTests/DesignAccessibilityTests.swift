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

    func testBBAvatarFallbackMeetsAAOnBackgroundAndCardInBothAppearances() {
        for style: UIUserInterfaceStyle in [.light, .dark] {
            let tintAlpha: CGFloat = style == .dark ? 0.20 : 0.15
            for level: UIUserInterfaceLevel in [.base, .elevated] {
                for contrast: UIAccessibilityContrast in [.normal, .high] {
                    let traits = UITraitCollection { mutableTraits in
                        mutableTraits.userInterfaceStyle = style
                        mutableTraits.userInterfaceLevel = level
                        mutableTraits.accessibilityContrast = contrast
                    }
                    let fg = UIColor(Color.bbInk).resolvedColor(with: traits)
                    let accent = UIColor(Color.bbAccent).resolvedColor(with: traits)
                    for surface in [Color.bbBackground, Color.bbCard] {
                        let bg = UIColor(surface).resolvedColor(with: traits)
                        let blended = composite(foreground: accent, alpha: tintAlpha, over: bg)
                        let values = [luminance(fg), luminance(blended)].sorted()
                        XCTAssertGreaterThanOrEqual(
                            (values[1] + 0.05) / (values[0] + 0.05),
                            4.5,
                            "BBAvatar contrast failed for style=\(style.rawValue) level=\(level.rawValue) contrast=\(contrast.rawValue)"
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

    func testMomentCardTextMetricsAlignsParagraphLineSpacingWithBodyScale() {
        let baseSpacing = MomentCardTextMetrics.lineSpacing(for: .large)
        let axSpacing = MomentCardTextMetrics.lineSpacing(for: .accessibility1)
        let maxAxSpacing = MomentCardTextMetrics.lineSpacing(for: .accessibility5)
        XCTAssertEqual(baseSpacing, MomentCardTextMetrics.baseLineSpacing, accuracy: 0.01)
        XCTAssertGreaterThan(axSpacing, baseSpacing)
        XCTAssertGreaterThan(maxAxSpacing, axSpacing)

        let style = MomentCardTextMetrics.paragraphStyle(for: .accessibility1)
        XCTAssertEqual(style.lineSpacing, axSpacing, accuracy: 0.01)
        XCTAssertEqual(style.lineBreakMode, NSLineBreakMode.byWordWrapping)
    }

    func testFullscreenImagePresentationRespectsReduceTransparencyAndReduceMotion() {
        let opaqueReduced = FullscreenImagePresentation.resolve(
            dragOffset: 180,
            reduceTransparency: true,
            reduceMotion: true
        )
        XCTAssertEqual(opaqueReduced.backdropOpacity, 1.0, accuracy: 0.001)
        XCTAssertTrue(opaqueReduced.usesOpaqueHighContrastChrome)
        XCTAssertFalse(opaqueReduced.usesSpringAnimation)

        let normal = FullscreenImagePresentation.resolve(
            dragOffset: 180,
            reduceTransparency: false,
            reduceMotion: false
        )
        XCTAssertEqual(normal.backdropOpacity, 0.5, accuracy: 0.001)
        XCTAssertFalse(normal.usesOpaqueHighContrastChrome)
        XCTAssertTrue(normal.usesSpringAnimation)

        let clamped = FullscreenImagePresentation.resolve(
            dragOffset: 600,
            reduceTransparency: false,
            reduceMotion: false
        )
        XCTAssertEqual(clamped.backdropOpacity, 0.4, accuracy: 0.001)
    }

    func testFullscreenImageLoadStateHandlesFailureAndRetry() {
        XCTAssertEqual(
            FullscreenImageLoadState.resolve(hasImage: true, mediaId: "m1", isLoading: false, hasFailure: false),
            .loaded
        )
        XCTAssertEqual(
            FullscreenImageLoadState.resolve(hasImage: false, mediaId: nil, isLoading: false, hasFailure: false),
            .failed(canRetry: false)
        )
        XCTAssertEqual(
            FullscreenImageLoadState.resolve(hasImage: false, mediaId: "   \n ", isLoading: false, hasFailure: false),
            .failed(canRetry: false)
        )
        XCTAssertEqual(
            FullscreenImageLoadState.resolve(hasImage: false, mediaId: "m1", isLoading: true, hasFailure: true),
            .loading
        )
        XCTAssertEqual(
            FullscreenImageLoadState.resolve(hasImage: false, mediaId: "m1", isLoading: false, hasFailure: true),
            .failed(canRetry: true)
        )
        XCTAssertEqual(
            FullscreenImageLoadState.resolve(hasImage: false, mediaId: "m1", isLoading: false, hasFailure: false),
            .loading
        )
    }

    private func composite(foreground fg: UIColor, alpha: CGFloat, over bg: UIColor) -> UIColor {
        var fr: CGFloat = 0, fgg: CGFloat = 0, fb: CGFloat = 0, fa: CGFloat = 0
        var br: CGFloat = 0, bgg: CGFloat = 0, bb: CGFloat = 0, ba: CGFloat = 0
        XCTAssertTrue(fg.getRed(&fr, green: &fgg, blue: &fb, alpha: &fa))
        XCTAssertTrue(bg.getRed(&br, green: &bgg, blue: &bb, alpha: &ba))
        return UIColor(
            red: fr * alpha + br * (1 - alpha),
            green: fgg * alpha + bgg * (1 - alpha),
            blue: fb * alpha + bb * (1 - alpha),
            alpha: 1
        )
    }

    private func luminance(_ color: UIColor) -> CGFloat {
        var red: CGFloat = 0, green: CGFloat = 0, blue: CGFloat = 0, alpha: CGFloat = 0
        XCTAssertTrue(color.getRed(&red, green: &green, blue: &blue, alpha: &alpha))
        let values = [red, green, blue].map { $0 <= 0.04045 ? $0 / 12.92 : pow(($0 + 0.055) / 1.055, 2.4) }
        return values[0] * 0.2126 + values[1] * 0.7152 + values[2] * 0.0722
    }
}
