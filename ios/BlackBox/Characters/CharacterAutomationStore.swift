import Foundation
import Networking

private enum AutomationRuleError: Error { case invalid(String) }

struct AutomationClockTime: Codable, Equatable {
    var minute: Int
    init(minute: Int) { self.minute = minute }
    init(from decoder: any Decoder) throws {
        let container = try decoder.singleValueContainer()
        let value = try container.decode(String.self)
        let bytes = Array(value.utf8)
        guard bytes.count == 5, bytes[2] == 58,
              [bytes[0], bytes[1], bytes[3], bytes[4]].allSatisfy({ (48...57).contains($0) }) else {
            throw DecodingError.dataCorruptedError(in: container, debugDescription: "Expected HH:MM")
        }
        let hour = Int(bytes[0] - 48) * 10 + Int(bytes[1] - 48)
        let minutes = Int(bytes[3] - 48) * 10 + Int(bytes[4] - 48)
        guard hour < 24, minutes < 60 else {
            throw DecodingError.dataCorruptedError(in: container, debugDescription: "Invalid clock time")
        }
        minute = hour * 60 + minutes
    }
    func encode(to encoder: any Encoder) throws {
        var container = encoder.singleValueContainer()
        try container.encode(String(format: "%02d:%02d", minute / 60, minute % 60))
    }
}

struct DiaryAutomationRule: Codable, Equatable {
    var time: AutomationClockTime
    static let initial = Self(time: .init(minute: 23 * 60))
}

struct MomentAutomationRule: Codable, Equatable {
    enum Mode: String, Codable, CaseIterable {
        case fixedTime = "fixed_time", probability, randomWindow = "random_window"
        var title: String {
            switch self { case .fixedTime: "定时"; case .probability: "概率"; case .randomWindow: "随机时间段" }
        }
    }
    struct Fixed: Codable, Equatable { var time: AutomationClockTime }
    struct Probability: Codable, Equatable {
        var interval_minutes: Int
        var probability: Double
    }
    struct Window: Codable, Equatable {
        var start_time: AutomationClockTime
        var end_time: AutomationClockTime
        var posts_per_day: Int
    }
    var mode: Mode
    var daily_max_posts: Int
    var fixed_time: Fixed?
    var probability: Probability?
    var random_window: Window?
    static let initial = Self(mode: .fixedTime, daily_max_posts: 1,
        fixed_time: .init(time: .init(minute: 20 * 60)),
        probability: .init(interval_minutes: 60, probability: 0.3),
        random_window: .init(start_time: .init(minute: 9 * 60), end_time: .init(minute: 22 * 60), posts_per_day: 1))

    var validationError: String? {
        if daily_max_posts <= 0 { return "每日上限必须大于 0" }
        if let probability, !(1...1440).contains(probability.interval_minutes) || !probability.probability.isFinite || !(0...1).contains(probability.probability) {
            return "发布频率须为 0–100%，检查间隔须为 1–1440 分钟"
        }
        if let random_window, random_window.start_time.minute >= random_window.end_time.minute || random_window.posts_per_day <= 0 || random_window.posts_per_day > daily_max_posts {
            return "结束时间须晚于开始时间，每天最多条数须大于 0 且不超过每日上限"
        }
        switch mode {
        case .fixedTime where fixed_time == nil: return "缺少定时设置"
        case .probability where probability == nil: return "缺少概率设置"
        case .randomWindow where random_window == nil: return "缺少随机时间段设置"
        default: return nil
        }
    }
}

private func validateRuleKeys(_ data: Data, keys: Set<String>, nested: [String: Set<String>] = [:]) throws {
    guard let object = try JSONSerialization.jsonObject(with: data) as? [String: Any], Set(object.keys).isSubset(of: keys) else {
        throw CocoaError(.coderReadCorrupt)
    }
    for (name, keys) in nested {
        guard let value = object[name], !(value is NSNull) else { continue }
        guard let fields = value as? [String: Any], Set(fields.keys).isSubset(of: keys) else { throw CocoaError(.coderReadCorrupt) }
    }
}

protocol CharacterAutomationTransporting: Sendable {
    func getCharacter(id: String) async throws -> Components.Schemas.CharacterResponse
    func updateCharacterAutomation(id: String, diaryEnabled: Bool, diaryRule: Data, momentEnabled: Bool, momentRule: Data,
                                   diaryTemplateId: String?, momentTemplateId: String?, diarySchemeId: String?, momentSchemeId: String?) async throws -> Components.Schemas.CharacterResponse
    func socialSchedules(characterId: String) async throws -> [Components.Schemas.ScheduleState]
    func listPromptTemplates(scope: String?, characterId: String?) async throws -> [Components.Schemas.PromptTemplateResponse]
}
extension BlackBoxClient: CharacterAutomationTransporting {}

enum AutomationTemplateSelection: Hashable {
    case serverDefault
    case template(String)
    case existingScheme(schemeId: String, templateId: String?)
    var templateId: String? {
        switch self { case .serverDefault: nil; case let .template(id): id; case let .existingScheme(_, id): id }
    }
    var schemeId: String? {
        if case let .existingScheme(id, _) = self { id } else { nil }
    }
    init(templateId: String?, schemeId: String?) {
        if let schemeId { self = .existingScheme(schemeId: schemeId, templateId: templateId) }
        else if let templateId { self = .template(templateId) }
        else { self = .serverDefault }
    }
}

@Observable
@MainActor
final class CharacterAutomationStore {
    private struct Draft: Equatable {
        let diaryEnabled: Bool
        let momentEnabled: Bool
        let diary: DiaryAutomationRule?
        let moment: MomentAutomationRule?
        let diaryTemplate: AutomationTemplateSelection
        let momentTemplate: AutomationTemplateSelection
    }
    private let client: any CharacterAutomationTransporting
    private let characterId: String
    private let onSessionExpired: () -> Void
    private var loadGeneration = 0
    private var initialDraft: Draft?
    private(set) var isLoaded = false
    private(set) var isSaving = false
    private(set) var loadError: String?
    private(set) var ruleError: String?
    private(set) var saveError: String?
    private(set) var scheduleError: String?
    private(set) var templateError: String?
    private(set) var templates: [Components.Schemas.PromptTemplateResponse] = []
    private(set) var schedules: [Components.Schemas.ScheduleState] = []
    var diaryEnabled = false
    var momentEnabled = false
    var diary: DiaryAutomationRule?
    var moment: MomentAutomationRule?
    var diaryTemplate: AutomationTemplateSelection = .serverDefault
    var momentTemplate: AutomationTemplateSelection = .serverDefault
    private var draft: Draft { Draft(diaryEnabled: diaryEnabled, momentEnabled: momentEnabled, diary: diary, moment: moment,
                                     diaryTemplate: diaryTemplate, momentTemplate: momentTemplate) }
    var hasChanges: Bool { initialDraft != nil && initialDraft != draft }

    init(characterId: String, client: any CharacterAutomationTransporting, onSessionExpired: @escaping () -> Void) {
        self.characterId = characterId
        self.client = client
        self.onSessionExpired = onSessionExpired
    }

    func load() async {
        loadGeneration += 1
        let generation = loadGeneration
        do {
            let response = try await client.getCharacter(id: characterId)
            guard generation == loadGeneration, !Task.isCancelled else { return }
            diaryEnabled = response.diaryEnabled
            momentEnabled = response.momentEnabled
            diaryTemplate = .init(templateId: response.diaryTemplateId, schemeId: response.diarySchemeId)
            momentTemplate = .init(templateId: response.momentTemplateId, schemeId: response.momentSchemeId)
            isLoaded = true
            loadError = nil
            do {
                let diaryData = try JSONEncoder().encode(response.diaryAutoRule)
                let momentData = try JSONEncoder().encode(response.momentAutoRule)
                try validateRuleKeys(diaryData, keys: ["time"])
                try validateRuleKeys(momentData, keys: ["mode", "daily_max_posts", "fixed_time", "probability", "random_window"],
                    nested: ["fixed_time": ["time"], "probability": ["interval_minutes", "probability"], "random_window": ["start_time", "end_time", "posts_per_day"]])
                let decodedDiary = try JSONDecoder().decode(DiaryAutomationRule.self, from: diaryData)
                let decodedMoment = try JSONDecoder().decode(MomentAutomationRule.self, from: momentData)
                if let error = decodedMoment.validationError { throw AutomationRuleError.invalid(error) }
                diary = decodedDiary
                moment = decodedMoment
                ruleError = nil
            } catch {
                diary = nil; moment = nil
                ruleError = "已保存的自动规则无效，请重新填写后保存"
            }
            initialDraft = draft
            await loadTemplates()
            await loadSchedules()
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard generation == loadGeneration else { return }
            onSessionExpired()
        } catch {
            guard generation == loadGeneration else { return }
            loadError = "自动设置未加载，请重试"
        }
    }

    func resetRules() {
        diary = .initial; moment = .initial; ruleError = nil
    }

    func selectMode(_ mode: MomentAutomationRule.Mode) {
        guard var rule = moment else { return }
        rule.mode = mode
        switch mode {
        case .fixedTime: if rule.fixed_time == nil { rule.fixed_time = MomentAutomationRule.initial.fixed_time }
        case .probability: if rule.probability == nil { rule.probability = MomentAutomationRule.initial.probability }
        case .randomWindow: if rule.random_window == nil { rule.random_window = MomentAutomationRule.initial.random_window }
        }
        moment = rule
    }

    /// 随机时间段模式下统一同步每天最多条数与每日上限，避免出现「期望条数 > 每日上限」的冲突。
    func setRandomWindowDailyCount(_ count: Int) {
        guard var rule = moment, rule.random_window != nil else { return }
        let clamped = max(1, count)
        rule.random_window?.posts_per_day = clamped
        rule.daily_max_posts = clamped
        moment = rule
    }

    /// 概率模式下调整每日上限；若隐藏的随机时段历史条数超出新上限则顺带收敛，避免不可见校验冲突。
    func setProbabilityDailyMaxPosts(_ count: Int) {
        guard var rule = moment else { return }
        let clamped = max(1, count)
        rule.daily_max_posts = clamped
        if let existing = rule.random_window, existing.posts_per_day > clamped {
            rule.random_window?.posts_per_day = clamped
        }
        moment = rule
    }

    func save() async -> CharacterSummary? {
        guard let diary, let moment, !isSaving else { return nil }
        if let error = moment.validationError { saveError = error; return nil }
        isSaving = true; saveError = nil
        defer { isSaving = false }
        do {
            let updated = try await client.updateCharacterAutomation(id: characterId, diaryEnabled: diaryEnabled,
                diaryRule: JSONEncoder().encode(diary), momentEnabled: momentEnabled, momentRule: JSONEncoder().encode(moment),
                diaryTemplateId: diaryTemplate.templateId, momentTemplateId: momentTemplate.templateId,
                diarySchemeId: diaryTemplate.schemeId, momentSchemeId: momentTemplate.schemeId)
            return CharacterSummary(updated)
        } catch APIError.unauthenticated { onSessionExpired() }
        catch { saveError = "自动设置未保存，请检查规则后重试" }
        return nil
    }

    func loadTemplates() async {
        do {
            let response = try await client.listPromptTemplates(scope: nil, characterId: nil)
            guard !Task.isCancelled else { return }
            templates = response; templateError = nil
        } catch is CancellationError { return }
        catch APIError.unauthenticated { onSessionExpired() }
        catch { templateError = "模板列表未加载" }
    }

    func loadSchedules() async {
        do {
            let response = try await client.socialSchedules(characterId: characterId)
            guard !Task.isCancelled else { return }
            schedules = response; scheduleError = nil
        }
        catch is CancellationError { return }
        catch APIError.unauthenticated { onSessionExpired() }
        catch { scheduleError = "最近运行记录未加载" }
    }
}
