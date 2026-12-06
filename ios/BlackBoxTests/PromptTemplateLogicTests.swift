import XCTest
@testable import BlackBox

/// A4 模板纯逻辑单测:生效模板解析 / 排序提交体 / 展示名 / 变量占位。
final class PromptTemplateLogicTests: XCTestCase {
    private func template(
        _ id: String,
        isDefault: Bool = false,
        scope: String = "chat"
    ) -> PromptTemplateSummary {
        PromptTemplateSummary(id: id, name: "模板\(id)", scope: scope, isDefault: isDefault)
    }

    // MARK: - currentTemplateID

    func testDirectBindingWins() {
        let templates = [template("a", isDefault: true), template("b")]
        XCTAssertEqual(
            PromptTemplateLogic.currentTemplateID(promptTemplateID: "b", templates: templates),
            "b"
        )
    }

    func testNoBindingFallsBackToDefault() {
        let templates = [template("a", isDefault: true), template("b")]
        XCTAssertEqual(
            PromptTemplateLogic.currentTemplateID(promptTemplateID: nil, templates: templates),
            "a"
        )
    }

    func testStaleBindingFallsBackToDefault() {
        // 直绑的模板已被删(列表里找不到):回落默认,不指向幽灵。
        let templates = [template("a", isDefault: true)]
        XCTAssertEqual(
            PromptTemplateLogic.currentTemplateID(promptTemplateID: "ghost", templates: templates),
            "a"
        )
    }

    func testNoDefaultReturnsNil() {
        XCTAssertNil(PromptTemplateLogic.currentTemplateID(
            promptTemplateID: nil,
            templates: [template("b")]
        ))
        XCTAssertNil(PromptTemplateLogic.currentTemplateID(promptTemplateID: nil, templates: []))
    }

    // MARK: - movedBlockIDs

    func testMoveDown() {
        XCTAssertEqual(
            PromptTemplateLogic.movedBlockIDs(ids: ["a", "b", "c"], from: IndexSet(integer: 0), to: 3),
            ["b", "c", "a"]
        )
    }

    func testMoveUp() {
        XCTAssertEqual(
            PromptTemplateLogic.movedBlockIDs(ids: ["a", "b", "c"], from: IndexSet(integer: 2), to: 0),
            ["c", "a", "b"]
        )
    }

    func testMoveKeepsAllIDs() {
        let moved = PromptTemplateLogic.movedBlockIDs(ids: ["a", "b", "c", "d"], from: IndexSet([1, 2]), to: 0)
        XCTAssertEqual(Set(moved), Set(["a", "b", "c", "d"]))
        XCTAssertEqual(moved, ["b", "c", "a", "d"])
    }

    // MARK: - 展示名与变量占位

    func testScopeDisplayNames() {
        XCTAssertEqual(PromptTemplateLogic.scopeDisplayName("chat"), "聊天")
        XCTAssertEqual(PromptTemplateLogic.scopeDisplayName("diary"), "日记")
        XCTAssertEqual(PromptTemplateLogic.scopeDisplayName("moment"), "动态")
        XCTAssertEqual(PromptTemplateLogic.scopeDisplayName("unknown"), "unknown")
    }

    func testRoleDisplayNames() {
        XCTAssertEqual(PromptTemplateLogic.roleDisplayName("system"), "背景设定")
        XCTAssertEqual(PromptTemplateLogic.roleDisplayName("user"), "模拟我说")
        XCTAssertEqual(PromptTemplateLogic.roleDisplayName("assistant"), "模拟 TA 说")
        XCTAssertEqual(PromptTemplateLogic.roleDisplayName("custom"), "custom")
    }

    func testVariablePlaceholder() {
        XCTAssertEqual(PromptTemplateLogic.variablePlaceholder(fullKey: "character.name"), "{{character.name}}")
        XCTAssertEqual(PromptTemplateLogic.namespaceDisplayName("calendar"), "日历与纪念日")
        XCTAssertEqual(PromptTemplateLogic.variableDisplayName("calendar.today_anniversaries"), "今天的纪念日")
        XCTAssertEqual(PromptTemplateLogic.variableDisplayName("calendar.upcoming_anniversaries"), "即将到来的纪念日")
    }

    // MARK: - 块摘要

    func testBlockContentExcerptFlattensNewlines() {
        let block = PromptBlockSummary(id: "b1", title: "t", content: "第一行\n\n  第二行  \n第三行")
        XCTAssertEqual(block.contentExcerpt, "第一行 第二行 第三行")
    }
}
