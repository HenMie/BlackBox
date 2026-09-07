import Foundation
import Networking

/// 智能贴纸推荐(贴纸域收尾波):按输入草稿实时匹配"我的贴纸"里最合适的一张。
/// 推荐失败保留明确状态，由聊天页显示轻量提示。
@Observable
@MainActor
final class StickerSuggestionStore {
    private let client: BlackBoxClient
    private let onSessionExpired: () -> Void
    /// 匹配防抖间隔(测试可注入 0)。
    private let debounce: Duration

    /// 当前推荐(非 nil 时展示推荐条)。
    private(set) var errorMessage: String?
    private(set) var suggestion: StickerPickerStore.StickerItem?
    /// 用户手动关掉推荐时的关键词;词不变不再打扰,词一变自动重置。
    private var dismissedKeyword: String?
    /// 最近一次发起匹配的关键词(dismiss 时记入黑名单用)。
    private var activeKeyword: String?

    private var matchTask: Task<Void, Never>?
    private var generation = 0

    init(
        client: BlackBoxClient,
        debounce: Duration = .milliseconds(400),
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.debounce = debounce
        self.onSessionExpired = onSessionExpired
    }

    /// 草稿变化时调用:trim 后 2–20 字才匹配;不满足条件立即清空推荐。
    func update(draft: String) {
        generation += 1
        let current = generation
        matchTask?.cancel()
        errorMessage = nil
        suggestion = nil
        let keyword = draft.trimmingCharacters(in: .whitespacesAndNewlines)
        guard keyword.count >= 2, keyword.count <= 20 else {
            activeKeyword = nil
            suggestion = nil
            return
        }
        activeKeyword = keyword
        // 同一关键词被关掉后不再出现;换了词就重新给机会。
        if dismissedKeyword == keyword {
            suggestion = nil
            return
        }
        matchTask = Task { [client, debounce, onSessionExpired] in
            do {
                try await Task.sleep(for: debounce)
            } catch {
                return
            }
            guard !Task.isCancelled else { return }
            do {
                let matched = try await client.matchSticker(keyword: keyword).map {
                    StickerPickerStore.StickerItem(id: $0.stickerId, mediaId: $0.mediaAssetId, tags: $0.tags)
                }
                guard !Task.isCancelled, generation == current else { return }
                suggestion = matched
            } catch APIError.unauthenticated {
                guard !Task.isCancelled, generation == current else { return }
                onSessionExpired()
            } catch {
                guard !Task.isCancelled, generation == current else { return }
                suggestion = nil
                errorMessage = "贴纸推荐暂时不可用"
            }
        }
    }

    /// 用户点了关闭:记住这个词,词不变不再推荐。
    func dismiss() {
        dismissedKeyword = activeKeyword
        suggestion = nil
        errorMessage = nil
        matchTask?.cancel()
        generation += 1
    }

    /// 推荐被采纳(发送):清空推荐,不记黑名单——同一个词用户可能还想再发。
    func notePicked() {
        suggestion = nil
        matchTask?.cancel()
        generation += 1
    }
}
