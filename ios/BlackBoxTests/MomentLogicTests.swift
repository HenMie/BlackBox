import XCTest
@testable import BlackBox
import Networking

/// 动态(三期)纯逻辑单测:卡片映射(评论过滤/排序)、相对时间文本、
/// 评论校验闸门、红点已读标记。
final class MomentLogicTests: XCTestCase {

    // MARK: - MomentCard 映射

    private func interaction(
        id: String,
        type: String,
        actor: String,
        content: String? = nil,
        createdAt: Date,
        profileId: String? = nil,
        profileName: String? = nil
    ) -> Components.Schemas.MomentInteractionResponse {
        .init(
            actorType: actor,
            content: content,
            createdAt: createdAt,
            id: id,
            interactionType: type,
            momentId: "m1",
            userId: "u1",
            userProfileId: profileId,
            userProfileUsername: profileName
        )
    }

    private func momentResponse(
        interactions: [Components.Schemas.MomentInteractionResponse],
        likeCount: Int64 = 0,
        userLiked: Bool = false,
        triggerType: String = "manual",
        authorType: String = "character",
        media: [Components.Schemas.MomentMediaResponse] = []
    ) -> Components.Schemas.MomentResponse {
        .init(
            authorType: authorType,
            characterId: "c1",
            commentCount: Int64(interactions.filter { $0.interactionType == "comment" }.count),
            content: "正文",
            createdAt: .now,
            id: "m1",
            interactions: interactions,
            likeCount: likeCount,
            media: media,
            memorySyncStatus: "unconfirmed",
            publishedAt: .now,
            triggerType: triggerType,
            userId: "u1",
            userLiked: userLiked
        )
    }

    func testCardMapsAuthorTypeAndSortsMediaByDisplayOrder() {
        let userMoment = MomentCard(momentResponse(
            interactions: [],
            triggerType: "user",
            authorType: "user",
            media: [
                .init(displayOrder: 2, id: "mm2", mediaAssetId: "a2"),
                .init(displayOrder: 0, id: "mm0", mediaAssetId: "a0"),
                .init(displayOrder: 1, id: "mm1", mediaAssetId: "a1"),
            ]
        ))
        XCTAssertEqual(userMoment.authorType, .user)
        XCTAssertEqual(userMoment.media.map(\.mediaAssetId), ["a0", "a1", "a2"])
        XCTAssertEqual(MomentMediaValidation.maxCount, 9)

        let charMoment = MomentCard(momentResponse(interactions: [], triggerType: "manual", authorType: "character"))
        XCTAssertEqual(charMoment.authorType, .character)
        XCTAssertTrue(charMoment.media.isEmpty)
    }

    func testCardFiltersLikeInteractionsAndKeepsComments() {
        let card = MomentCard(momentResponse(interactions: [
            interaction(id: "i1", type: "like", actor: "user", createdAt: .now),
            interaction(id: "i2", type: "comment", actor: "user", content: "好看", createdAt: .now),
        ]))
        XCTAssertEqual(card.comments.count, 1)
        XCTAssertEqual(card.comments.first?.content, "好看")
    }

    func testCardSortsCommentsOldestFirst() {
        let base = Date.now
        let card = MomentCard(momentResponse(interactions: [
            interaction(id: "i3", type: "comment", actor: "ai", content: "后来", createdAt: base.addingTimeInterval(60)),
            interaction(id: "i2", type: "comment", actor: "user", content: "先说", createdAt: base),
        ]))
        XCTAssertEqual(card.comments.map(\.content), ["先说", "后来"])
        XCTAssertEqual(card.comments.first?.isFromCharacter, false)
        XCTAssertEqual(card.comments.last?.isFromCharacter, true)
    }

    func testCommentCarriesProfileAttribution() {
        let card = MomentCard(momentResponse(interactions: [
            interaction(id: "i1", type: "comment", actor: "user", content: "嗯", createdAt: .now, profileId: "p1", profileName: "小明"),
        ]))
        XCTAssertEqual(card.comments.first?.profileUsername, "小明")
    }

    // MARK: - 相对时间文本

    func testTimeTextBuckets() {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = TimeZone(secondsFromGMT: 0)!
        let now = calendar.date(from: .init(year: 2026, month: 8, day: 31, hour: 12))!
        let clock = now

        XCTAssertEqual(MomentTimeText.string(for: now.addingTimeInterval(-30), now: now, calendar: calendar), "刚刚")
        XCTAssertEqual(MomentTimeText.string(for: now.addingTimeInterval(-300), now: now, calendar: calendar), "5分钟前")
        XCTAssertEqual(MomentTimeText.string(for: now.addingTimeInterval(-2 * 3600), now: now, calendar: calendar), "2小时前")
        // 时钟漂移(未来时间)宽容为"刚刚"。
        XCTAssertEqual(MomentTimeText.string(for: now.addingTimeInterval(90), now: now, calendar: calendar), "刚刚")
        // 昨天同钟点(避免跨日边界)。
        let yesterday = calendar.date(byAdding: .day, value: -1, to: clock)
        if let yesterday {
            XCTAssertEqual(MomentTimeText.string(for: yesterday, now: clock, calendar: calendar), "昨天")
        }
        // 跨年走完整日期(含年份)。
        let lastYear = calendar.date(byAdding: .year, value: -1, to: clock)!
        XCTAssertTrue(MomentTimeText.string(for: lastYear, now: clock, calendar: calendar).contains(String(calendar.component(.year, from: lastYear))))
    }

    // MARK: - 评论校验

    func testCommentValidation() {
        XCTAssertTrue(MomentCommentValidation.isSubmittable("好看"))
        XCTAssertTrue(MomentCommentValidation.isSubmittable("  有空格包裹  "))
        XCTAssertFalse(MomentCommentValidation.isSubmittable("   "))
        XCTAssertFalse(MomentCommentValidation.isSubmittable("\n\n"))
        XCTAssertFalse(MomentCommentValidation.isSubmittable(""))
        XCTAssertFalse(MomentCommentValidation.isSubmittable(String(repeating: "字", count: MomentCommentValidation.maxLength + 1)))
        XCTAssertTrue(MomentCommentValidation.isSubmittable(String(repeating: "字", count: MomentCommentValidation.maxLength)))
    }

    // MARK: - 红点已读标记

    func testReadMarkerStorageKeyIsolatedByUser() {
        XCTAssertEqual(MomentsReadMarker.storageKey(userId: "u1"), "bb.moments.lastSeen.u1")
        XCTAssertNotEqual(MomentsReadMarker.storageKey(userId: "u1"), MomentsReadMarker.storageKey(userId: "u2"))
    }

    func testHasNewMatrix() {
        let base = Date.now
        // 没有动态:不亮。
        XCTAssertFalse(MomentsReadMarker.hasNew(lastSeen: nil, newestPublished: nil))
        XCTAssertFalse(MomentsReadMarker.hasNew(lastSeen: base, newestPublished: nil))
        // 首次(没看过)且有动态:亮。
        XCTAssertTrue(MomentsReadMarker.hasNew(lastSeen: nil, newestPublished: base))
        // 看过之后有新的:亮。
        XCTAssertTrue(MomentsReadMarker.hasNew(lastSeen: base, newestPublished: base.addingTimeInterval(60)))
        // 上次已读过最新一条:不亮。
        XCTAssertFalse(MomentsReadMarker.hasNew(lastSeen: base.addingTimeInterval(60), newestPublished: base.addingTimeInterval(60)))
        // 动态早于已读时间:不亮。
        XCTAssertFalse(MomentsReadMarker.hasNew(lastSeen: base.addingTimeInterval(60), newestPublished: base))
    }

    func testMarkSeenRoundTrip() {
        let defaults = UserDefaults(suiteName: "MomentLogicTests")!
        defer { defaults.removePersistentDomain(forName: "MomentLogicTests") }
        XCTAssertNil(MomentsReadMarker.lastSeen(userId: "u9", defaults: defaults))
        let stamp = Date.now.addingTimeInterval(-120)
        MomentsReadMarker.markSeen(userId: "u9", at: stamp, defaults: defaults)
        XCTAssertEqual(MomentsReadMarker.lastSeen(userId: "u9", defaults: defaults), stamp)
        XCTAssertNil(MomentsReadMarker.lastSeen(userId: "u8", defaults: defaults))
    }
}
