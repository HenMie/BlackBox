import XCTest
import Networking
import UIKit

@MainActor
final class StreamingAcceptanceTests: XCTestCase {
    func testLoginAccessibilityAndLandscapeLayout() throws {
        let baseURL = try XCTUnwrap(ProcessInfo.processInfo.environment["BLACKBOX_TEST_BASE_URL"])
        let app = XCUIApplication()
        app.launchArguments = ["-bb.customApiBaseURL", baseURL, "-bb.lastLoginEmail", "", "-bb.appearanceMode", "light"]
        app.launch()
        try dismissPasswordPrompt()
        guard app.textFields["邮箱"].waitForExistence(timeout: 15) else {
            XCTAssertTrue(app.buttons["对话"].waitForExistence(timeout: 10))
            try app.performAccessibilityAudit(for: [.contrast, .sufficientElementDescription, .textClipped])
            capture(app, "authenticated-accessibility")
            app.terminate()
            return
        }
        try app.performAccessibilityAudit(for: [.contrast, .sufficientElementDescription, .textClipped])
        capture(app, "login-accessibility")
        if UIDevice.current.userInterfaceIdiom == .pad {
            XCUIDevice.shared.orientation = .landscapeLeft
            XCTAssertTrue(app.textFields["邮箱"].isHittable)
            capture(app, "ipad-landscape-login")
            XCUIDevice.shared.orientation = .portrait
        }
        app.terminate()
    }

    func testLiveStreamingRecoveryAndAppearance() async throws {
        continueAfterFailure = false
        let baseURL = try XCTUnwrap(URL(string: ProcessInfo.processInfo.environment["BLACKBOX_TEST_BASE_URL"] ?? ""))
        let client = BlackBoxClient(baseURL: baseURL, refreshTokenStorage: InMemoryRefreshTokenStorage())
        let suffix = UUID().uuidString.prefix(8).lowercased()
        let email = "ui-\(suffix)@example.com"
        let password = "ui-pass-\(suffix)"
        let name = "验收伙伴\(suffix)"
        try await client.register(email: email, password: password, username: "ui-\(suffix)")
        let character = try await client.createCharacter(name: name)
        let conversation = try await client.createConversation(characterId: character.id, title: name)

        let app = XCUIApplication()
        app.launchArguments = ["-bb.customApiBaseURL", baseURL.absoluteString, "-bb.lastLoginEmail", "", "-bb.appearanceMode", "light", "-bb.memoryRecallTeachingDone", "YES"]
        app.launch()
        try dismissPasswordPrompt()
        if !app.textFields["邮箱"].waitForExistence(timeout: 3) {
            app.buttons["我的"].firstMatch.tap()
            app.buttons["设置"].tap()
            app.buttons["退出登录"].tap()
            app.alerts.buttons["退出登录"].tap()
        }
        XCTAssertTrue(app.textFields["邮箱"].waitForExistence(timeout: 15))
        capture(app, "login-light")
        app.textFields["邮箱"].tap()
        app.textFields["邮箱"].typeText(email)
        app.secureTextFields["密码"].tap()
        app.secureTextFields["密码"].typeText(password)
        app.buttons["登录"].tap()
        try dismissPasswordPrompt()
        let conversationButton = app.buttons.matching(NSPredicate(format: "label CONTAINS %@", name)).firstMatch
        XCTAssertTrue(conversationButton.waitForExistence(timeout: 20))
        capture(app, "conversations-light")
        conversationButton.tap()
        let input = app.textFields["和 TA 说点什么…"]
        XCTAssertTrue(input.waitForExistence(timeout: 15))
        input.tap()
        input.typeText("Start with BEGIN_UI_REPLY, then write 350 words about a peaceful garden in three paragraphs.")
        XCTAssertTrue(app.buttons["发送"].isHittable)
        capture(app, "chat-keyboard")
        app.buttons["发送"].tap()
        let reply = app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH %@", "BEGIN_UI_REPLY")).firstMatch
        XCTAssertTrue(reply.waitForExistence(timeout: 60))
        XCTAssertTrue(app.staticTexts["正在输入…"].exists, "First visible body must arrive before generation ends")
        capture(app, "chat-streaming")

        XCUIDevice.shared.press(.home)
        app.activate()
        let deadline = Date().addingTimeInterval(60)
        var finalText: String?
        while Date() < deadline {
            let history = try await client.listMessages(conversationId: conversation.id)
            if let assistant = history.messages.last(where: { $0.role == "assistant" }), assistant.status == "complete" {
                finalText = assistant.textContent
                XCTAssertEqual(history.messages.filter { $0.role == "assistant" }.count, 1)
                break
            }
            try await Task.sleep(for: .seconds(1))
        }
        let text = try XCTUnwrap(finalText)
        XCTAssertTrue(reply.waitForExistence(timeout: 20))
        let receivedFinalText = XCTNSPredicateExpectation(predicate: NSPredicate(format: "label == %@", text), object: reply)
        let result = await XCTWaiter.fulfillment(of: [receivedFinalText], timeout: 20)
        XCTAssertEqual(result, .completed)
        XCTAssertEqual(reply.label, text)
        capture(app, "chat-complete")
        app.terminate()
        app.launch()
        XCTAssertTrue(conversationButton.waitForExistence(timeout: 20))
        conversationButton.tap()
        XCTAssertTrue(reply.waitForExistence(timeout: 20))
        XCTAssertEqual(reply.label, text)
        capture(app, "chat-relaunch")
        try app.performAccessibilityAudit(for: [.contrast, .sufficientElementDescription, .trait, .textClipped])

        app.terminate()
        app.launchArguments += ["-bb.appearanceMode", "dark", "-UIPreferredContentSizeCategoryName", "UICTContentSizeCategoryAccessibilityM"]
        app.launch()
        XCTAssertTrue(conversationButton.waitForExistence(timeout: 20))
        capture(app, "conversations-dark-large")
        conversationButton.tap()
        XCTAssertTrue(input.waitForExistence(timeout: 15))
        capture(app, "chat-dark-large")
        app.swipeDown()
        capture(app, "chat-dark-large-scrolled")
        app.navigationBars.buttons.element(boundBy: 0).tap()
        for title in ["伙伴", "发现", "我的"] {
            let tab = app.buttons[title].firstMatch
            XCTAssertTrue(tab.waitForExistence(timeout: 10))
            tab.tap()
            capture(app, "tab-\(title)-dark-large")
        }
        try app.performAccessibilityAudit(for: [.contrast, .sufficientElementDescription, .trait, .textClipped])
        app.terminate()
        try await client.deleteCharacter(id: character.id)
        try await client.logoutAll()
    }

    private func capture(_ app: XCUIApplication, _ name: String) {
        let attachment = XCTAttachment(screenshot: app.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    private func dismissPasswordPrompt() throws {
        let alert = XCUIApplication().alerts["保存密码？"]
        if alert.waitForExistence(timeout: 2) {
            alert.buttons["以后"].tap()
            return
        }
        let service = XCUIApplication(bundleIdentifier: "com.apple.SafariViewService")
        let later = service.buttons["以后"]
        if later.waitForExistence(timeout: 5) {
            later.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
            guard later.waitForNonExistence(timeout: 5) else {
                throw NSError(domain: "UIAcceptance", code: 1, userInfo: [NSLocalizedDescriptionKey: "System password prompt did not dismiss"])
            }
        }
    }
}
