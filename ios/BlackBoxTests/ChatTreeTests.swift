import XCTest
@testable import BlackBox

/// ChatTree 分支树装配(F7):锚点、兄弟组、活跃路径(记住选择 > 通向 head > 最新兄弟)。
final class ChatTreeTests: XCTestCase {
    /// 固定时间戳构造消息(本地 init 的 .now 不可控,走 cached 通道)。
    private func message(_ id: String, parent: String?, order: Int) -> ChatMessage {
        ChatMessage(cached: CachedMessageLike(
            id: id,
            parentId: parent,
            role: order % 2 == 0 ? "assistant" : "user",
            text: id,
            createdAt: Date(timeIntervalSince1970: TimeInterval(order))
        ))
    }

    func testAnchorKeyUsesSentinelForRoot() {
        XCTAssertEqual(ChatTree.anchorKey(forParentId: nil), "__root__")
        XCTAssertEqual(ChatTree.anchorKey(forParentId: "m1"), "m1")
    }

    func testSiblingsGroupsByParentAndSortsByCreatedAt() {
        let messages = [
            message("b2", parent: "a", order: 3),
            message("a", parent: nil, order: 1),
            message("b1", parent: "a", order: 2),
            message("c", parent: "b1", order: 4),
        ]
        let target = messages[2] // b1
        let siblings = ChatTree.siblings(of: target, in: messages)
        XCTAssertEqual(siblings.map(\.id), ["b1", "b2"])
        // 根层兄弟:只有 a。
        XCTAssertEqual(ChatTree.siblings(of: messages[1], in: messages).map(\.id), ["a"])
    }

    func testActivePathLinearChain() {
        let messages = [
            message("m1", parent: nil, order: 1),
            message("m2", parent: "m1", order: 2),
            message("m3", parent: "m2", order: 3),
        ]
        let path = ChatTree.activePath(messages: messages, headId: "m3", choices: [:])
        XCTAssertEqual(path.map(\.id), ["m1", "m2", "m3"])
    }

    func testActivePathDefaultsToLatestSiblingWithoutHeadOrChoice() {
        // a 下两个兄弟 b1(旧) / b2(新):无 head 无选择时取最新。
        let messages = [
            message("a", parent: nil, order: 1),
            message("b1", parent: "a", order: 2),
            message("b2", parent: "a", order: 3),
        ]
        let path = ChatTree.activePath(messages: messages, headId: nil, choices: [:])
        XCTAssertEqual(path.map(\.id), ["a", "b2"])
    }

    func testActivePathFollowsHeadIntoOlderBranch() {
        // head 在旧分支 b1 的子节点 c:应沿 head 走,而不是取最新兄弟 b2。
        let messages = [
            message("a", parent: nil, order: 1),
            message("b1", parent: "a", order: 2),
            message("c", parent: "b1", order: 3),
            message("b2", parent: "a", order: 4),
        ]
        let path = ChatTree.activePath(messages: messages, headId: "c", choices: [:])
        XCTAssertEqual(path.map(\.id), ["a", "b1", "c"])
    }

    func testActivePathRemembersChoiceOverHead() {
        // 记住的选择优先于 head:锚点 a 选了 b2,即使 head 指向 b1 侧。
        let messages = [
            message("a", parent: nil, order: 1),
            message("b1", parent: "a", order: 2),
            message("c", parent: "b1", order: 3),
            message("b2", parent: "a", order: 4),
            message("d", parent: "b2", order: 5),
        ]
        let choices = [ChatTree.anchorKey(forParentId: "a"): "b2"]
        let path = ChatTree.activePath(messages: messages, headId: "c", choices: choices)
        XCTAssertEqual(path.map(\.id), ["a", "b2", "d"])
    }

    func testLatestHistoryWindowIsVisibleWithAnUnloadedParent() {
        let messages = [message("m50", parent: "m49", order: 50), message("m51", parent: "m50", order: 51)]
        XCTAssertEqual(ChatTree.activePath(messages: messages, headId: "m51", choices: [:]).map(\.id), ["m50", "m51"])
    }

    func testActivePathEmptyMessages() {
        XCTAssertTrue(ChatTree.activePath(messages: [], headId: nil, choices: [:]).isEmpty)
    }

    func testActivePathTerminatesOnDirectSelfCycle() {
        let messages = [
            message("m1", parent: "m1", order: 1),
        ]
        let path = ChatTree.activePath(messages: messages, headId: "m1", choices: [:])
        XCTAssertTrue(path.isEmpty)
    }

    func testActivePathTerminatesOnMutualCycle() {
        let messages = [
            message("m1", parent: "m2", order: 1),
            message("m2", parent: "m1", order: 2),
        ]
        let path = ChatTree.activePath(messages: messages, headId: "m2", choices: [:])
        XCTAssertTrue(path.isEmpty)
    }

    func testActivePathTerminatesOnDuplicateIdCycleFromRoot() {
        let messages = [
            message("r", parent: nil, order: 1),
            message("a", parent: "r", order: 2),
            message("b", parent: "a", order: 3),
            message("a", parent: "b", order: 4),
        ]
        let path = ChatTree.activePath(messages: messages, headId: "b", choices: [:])
        XCTAssertEqual(path.map(\.id), ["r", "a", "b"])
    }

    func testActivePathReturnsValidTreeWhenHeadPointsIntoDisconnectedCycle() {
        let messages = [
            message("r", parent: nil, order: 1),
            message("c", parent: "r", order: 2),
            message("x", parent: "y", order: 3),
            message("y", parent: "x", order: 4),
        ]
        let path = ChatTree.activePath(messages: messages, headId: "y", choices: [:])
        XCTAssertEqual(path.map(\.id), ["r", "c"])
    }
}
