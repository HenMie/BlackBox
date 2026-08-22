import Foundation
import Networking
import DesignSystem

/// 记忆条目(P7):Hindsight 代理透传,字段宽容解析(契约回源时已核实:
/// 上游无硬删除,"删除"= PATCH 置 invalidated,由客户端过滤;observation
/// 派生记忆上游不允许作废,删除会被 400 拒绝)。
/// 身份归因(§6):写入时后端打 `profile:{id}` tag,宽容解析;解析不到就不显示。
struct MemoryItem: Identifiable, Equatable {
    let id: String
    let text: String
    /// 形成时间:created_at → updated_at → mentioned_at 依次退化。
    let formedAt: Date?
    /// 派生印象(observation):删除会被上游拒绝,UI 不展示删除入口。
    let isObservation: Bool
    /// 来源身份 id(tags 里的 `profile:{id}`);缺 tag / 解析不到为 nil。
    let profileId: String?

    init?(_ raw: Components.Schemas.MemoryListItem) {
        guard let id = raw.id, !id.isEmpty else { return nil }
        // 上游列表默认夹带已作废条目,客户端过滤。
        guard raw.state != "invalidated" else { return nil }
        let text = (raw.text ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty else { return nil }
        self.id = id
        self.text = text
        self.formedAt = Self.parseDate(raw.createdAt)
            ?? Self.parseDate(raw.updatedAt)
            ?? Self.parseDate(raw.mentionedAt)
        self.isObservation = raw.factType == "observation"
        self.profileId = Self.parseProfileId(from: raw.tags)
    }

    init(id: String, text: String, formedAt: Date?, isObservation: Bool = false, profileId: String? = nil) {
        self.id = id
        self.text = text
        self.formedAt = formedAt
        self.isObservation = isObservation
        self.profileId = profileId
    }

    /// 取 tags 里第一个 `profile:{id}`(后端记忆写入的归因 tag)。
    private static func parseProfileId(from tags: [String]?) -> String? {
        guard let raw = tags?.first(where: { $0.hasPrefix("profile:") })?
            .dropFirst("profile:".count),
            !raw.isEmpty else { return nil }
        return String(raw)
    }

    /// 上游时间字段保持字符串形态(RFC3339,可能带小数秒/时区偏移),宽容解析。
    private static func parseDate(_ raw: String?) -> Date? {
        guard let raw, !raw.isEmpty else { return nil }
        let withFractional = ISO8601DateFormatter()
        withFractional.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let date = withFractional.date(from: raw) { return date }
        let plain = ISO8601DateFormatter()
        plain.formatOptions = [.withInternetDateTime]
        return plain.date(from: raw)
    }
}

/// 记忆数据层(P6 预览 + P7 列表共用)。
/// 三态:骨架 / 列表 / "记忆暂时不可用"(记忆是独立服务,可单独故障,F8);
/// 角色记忆开关关闭是第四种正常态(disabled),不算错误。
@Observable
@MainActor
final class MemoryListStore {
    enum Phase: Equatable {
        case loading
        case loaded
        /// 记忆服务单独故障(Hindsight 不可用 / 网络错误)。
        case unavailable
    }

    private let client: BlackBoxClient
    private let characterId: String
    private let pageLimit: Int32?
    private let onSessionExpired: () -> Void

    private(set) var phase: Phase = .loading
    private(set) var items: [MemoryItem] = []
    /// 共同记忆总数(overview 计数,供 P6 资料卡"共同记忆 X 条")。
    private(set) var totalCount: Int = 0
    /// 角色记忆开关已关闭(P5 编辑页可关):正常态,不报错。
    private(set) var isMemoryDisabled = false
    var toast: BBToastMessage?

    init(
        client: BlackBoxClient,
        characterId: String,
        pageLimit: Int32? = nil,
        onSessionExpired: @escaping () -> Void
    ) {
        self.client = client
        self.characterId = characterId
        self.pageLimit = pageLimit
        self.onSessionExpired = onSessionExpired
    }

    func load() async {
        phase = .loading
        do {
            let overview = try await client.memoryOverview(characterId: characterId)
            totalCount = Int(overview.counts.memories)
            guard overview.memoryEnabled else {
                isMemoryDisabled = true
                items = []
                phase = .loaded
                return
            }
            isMemoryDisabled = false
            let page = try await client.listMemories(characterId: characterId, limit: pageLimit ?? 100)
            items = page.items.compactMap(MemoryItem.init)
            if pageLimit == nil { totalCount = Int(page.total) }
            phase = .loaded
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch let error as APIError {
            // 409 = 该角色记忆已关闭(与 overview 双保险)。
            if case .http(409, _, _, _) = error {
                isMemoryDisabled = true
                items = []
                phase = .loaded
            } else {
                phase = .unavailable
            }
        } catch {
            phase = .unavailable
        }
    }

    /// 删除(P7:二次确认后执行):PATCH 作废,本地即时移除 + toast。
    func delete(_ item: MemoryItem) async {
        do {
            try await client.invalidateMemory(characterId: characterId, memoryId: item.id)
            items.removeAll { $0.id == item.id }
            totalCount = max(0, totalCount - 1)
            toast = BBToastMessage("已删除")
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            toast = BBToastMessage("没删掉,稍后再试", isError: true)
        }
    }
}
