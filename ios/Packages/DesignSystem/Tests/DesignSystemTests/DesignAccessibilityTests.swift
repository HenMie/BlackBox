import Foundation
import SwiftUI
import XCTest
@testable import DesignSystem

final class DesignAccessibilityTests: XCTestCase {
    private struct RGBAColor {
        let r: Double
        let g: Double
        let b: Double
        let a: Double
    }

    func testBBAvatarFallbackMeetsWCAGAAOnBackgroundAndCardInLightAndDark() throws {
        let accent = try loadColorSet("bbAccent")
        let ink = try loadColorSet("bbInk")
        let background = try loadColorSet("bbBackground")
        let card = try loadColorSet("bbCard")

        let cases: [(key: String, tintAlpha: Double)] = [
            ("light", 0.15),
            ("light-high", 0.15),
            ("dark", 0.20),
            ("dark-high", 0.20),
        ]

        for (key, tintAlpha) in cases {
            let fg = try XCTUnwrap(ink[key], "Missing bbInk[\(key)]")
            let accentColor = try XCTUnwrap(accent[key], "Missing bbAccent[\(key)]")
            let tint = RGBAColor(r: accentColor.r, g: accentColor.g, b: accentColor.b, a: tintAlpha)

            for (surfaceName, surfaceMap) in [("bbBackground", background), ("bbCard", card)] {
                let surface = try XCTUnwrap(surfaceMap[key], "Missing \(surfaceName)[\(key)]")
                let blended = alphaComposite(foreground: tint, background: surface)
                let ratio = contrastRatio(fg, blended)
                XCTAssertGreaterThanOrEqual(
                    ratio,
                    4.5,
                    "BBAvatar bbInk on bbAccentTint/\(surfaceName) (\(key)) contrast \(String(format: "%.2f", ratio)):1 < 4.5:1"
                )
            }
        }
    }

    func testBBAvatarOldAccentForegroundWouldFailAAOnSurfaces() throws {
        let accent = try loadColorSet("bbAccent")
        let background = try loadColorSet("bbBackground")
        let card = try loadColorSet("bbCard")

        let failingCases: [(key: String, tintAlpha: Double, surfaceName: String, surfaceMap: [String: RGBAColor])] = [
            ("light", 0.15, "bbBackground", background),
            ("light", 0.15, "bbCard", card),
            ("dark", 0.20, "bbCard", card),
        ]

        for (key, tintAlpha, surfaceName, surfaceMap) in failingCases {
            let fg = try XCTUnwrap(accent[key])
            let tint = RGBAColor(r: fg.r, g: fg.g, b: fg.b, a: tintAlpha)
            let surface = try XCTUnwrap(surfaceMap[key])
            let blended = alphaComposite(foreground: tint, background: surface)
            let ratio = contrastRatio(fg, blended)
            XCTAssertLessThan(
                ratio,
                4.5,
                "Regression guard: bbAccent over bbAccentTint/\(surfaceName) (\(key)) should fail AA, proving bbInk fix is required"
            )
        }
    }

    @MainActor
    func testBBEmptyStateAndBBAvatarConstructCleanly() {
        let avatar = BBAvatar(name: "小满", size: 44)
        let empty = BBEmptyState(title: "这里还空着", message: "稍后再来看")
        XCTAssertNotNil(avatar)
        XCTAssertNotNil(empty)
    }

    // MARK: - Helpers

    private func loadColorSet(_ name: String, filePath: StaticString = #filePath) throws -> [String: RGBAColor] {
        let bundleURL = DesignSystemResources.bundle.resourceURL?
            .appendingPathComponent("Colors.xcassets", isDirectory: true)
            .appendingPathComponent("\(name).colorset", isDirectory: true)
            .appendingPathComponent("Contents.json")
        let sourceFallbackURL = URL(fileURLWithPath: "\(filePath)")
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .deletingLastPathComponent()
            .appendingPathComponent("Sources/DesignSystem/Resources/Colors.xcassets", isDirectory: true)
            .appendingPathComponent("\(name).colorset", isDirectory: true)
            .appendingPathComponent("Contents.json")
        let contentsURL: URL
        if let bundleURL, FileManager.default.fileExists(atPath: bundleURL.path) {
            contentsURL = bundleURL
        } else {
            contentsURL = sourceFallbackURL
        }
        let data = try Data(contentsOf: contentsURL)
        let root = try XCTUnwrap(JSONSerialization.jsonObject(with: data) as? [String: Any])
        let entries = try XCTUnwrap(root["colors"] as? [[String: Any]])

        var parsed: [String: RGBAColor] = [:]
        for entry in entries {
            let appearances = (entry["appearances"] as? [[String: Any]]) ?? []
            let isDark = appearances.contains {
                ($0["appearance"] as? String) == "luminosity" && ($0["value"] as? String) == "dark"
            }
            let isHigh = appearances.contains {
                ($0["appearance"] as? String) == "contrast" && ($0["value"] as? String) == "high"
            }
            guard let colorDict = entry["color"] as? [String: Any],
                  let comp = colorDict["components"] as? [String: Any] else { continue }
            let rgba = RGBAColor(
                r: try parseComponent(comp["red"]),
                g: try parseComponent(comp["green"]),
                b: try parseComponent(comp["blue"]),
                a: try parseComponent(comp["alpha"] ?? "1.0")
            )
            let key = "\(isDark ? "dark" : "light")\(isHigh ? "-high" : "")"
            parsed[key] = rgba
        }
        return parsed
    }

    private func parseComponent(_ raw: Any?) throws -> Double {
        let str = String(describing: try XCTUnwrap(raw)).trimmingCharacters(in: .whitespacesAndNewlines)
        if str.hasPrefix("0x") || str.hasPrefix("0X") {
            let value = try XCTUnwrap(UInt32(str.dropFirst(2), radix: 16))
            return Double(value) / 255.0
        }
        let value = try XCTUnwrap(Double(str))
        return value > 1.0 ? value / 255.0 : value
    }

    private func alphaComposite(foreground fg: RGBAColor, background bg: RGBAColor) -> RGBAColor {
        RGBAColor(
            r: fg.r * fg.a + bg.r * (1.0 - fg.a),
            g: fg.g * fg.a + bg.g * (1.0 - fg.a),
            b: fg.b * fg.a + bg.b * (1.0 - fg.a),
            a: 1.0
        )
    }

    private func relativeLuminance(_ color: RGBAColor) -> Double {
        func linear(_ c: Double) -> Double {
            c <= 0.04045 ? c / 12.92 : pow((c + 0.055) / 1.055, 2.4)
        }
        return 0.2126 * linear(color.r) + 0.7152 * linear(color.g) + 0.0722 * linear(color.b)
    }

    private func contrastRatio(_ lhs: RGBAColor, _ rhs: RGBAColor) -> Double {
        let l1 = relativeLuminance(lhs)
        let l2 = relativeLuminance(rhs)
        let hi = max(l1, l2)
        let lo = min(l1, l2)
        return (hi + 0.05) / (lo + 0.05)
    }
}
