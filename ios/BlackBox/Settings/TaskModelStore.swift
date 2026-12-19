import Foundation
import Networking

enum SocialModelTask: String, Identifiable, CaseIterable, Sendable {
    case chat = "main_chat"
    case diary
    case moment
    case vision

    var id: String { rawValue }
    var title: String {
        switch self {
        case .chat: "默认对话模型"
        case .diary: "日记模型"
        case .moment: "动态模型"
        case .vision: "识图模型"
        }
    }

    var helperDescription: String? {
        switch self {
        case .vision: "用于贴纸自动打标与图片理解"
        default: nil
        }
    }
}

struct TaskModelCapabilities: Decodable {
    let temperature: Bool?
    let top_p: Bool?
    let top_k: Bool?
    let reasoning: Bool?
    let thinking: Bool?
    let reasoning_efforts: [String]?
}

struct TaskModelDraft: Equatable {
    enum Selection: Hashable { case followAdmin, preset(String), unavailable }
    var selection: Selection
    var temperature: String
    var topP: String
    var maxTokens: String
    var reasoningEffort: String
    var thinkingMode: String

    init(_ response: Components.Schemas.SettingsModelResponse) {
        selection = response.assignmentMode == "follow_admin" ? .followAdmin
            : response.effectivePresetId.map { .preset($0) } ?? .unavailable
        temperature = response.generationConfig.temperature.map { String($0) } ?? ""
        topP = response.generationConfig.topP.map { String($0) } ?? ""
        maxTokens = response.generationConfig.maxTokens > 0 ? String(response.generationConfig.maxTokens) : ""
        reasoningEffort = response.generationConfig.reasoningEffort ?? ""
        thinkingMode = response.generationConfig.thinkingMode
    }
}

protocol TaskModelTransporting: Sendable {
    func listTaskModels() async throws -> [Components.Schemas.SettingsModelResponse]
    func taskModel(taskType: String) async throws -> Components.Schemas.SettingsModelResponse
    func listModelPresets(presetType: String?) async throws -> [Components.Schemas.ModelPresetResponse]
    func updateTaskModel(taskType: String, assignmentMode: String, modelPresetId: String?,
                         generationConfig: Components.Schemas.SettingsGenerationConfig) async throws -> Components.Schemas.SettingsModelResponse
}
extension BlackBoxClient: TaskModelTransporting {}

private struct TaskModelInputError: Error { let message: String }

@Observable
@MainActor
final class TaskModelStore {
    let task: SocialModelTask
    private let client: any TaskModelTransporting
    private let onSessionExpired: () -> Void
    private var initialDraft: TaskModelDraft?
    private var loadGeneration = 0
    private var capabilitiesById: [String: TaskModelCapabilities] = [:]
    private(set) var settings: Components.Schemas.SettingsModelResponse?
    private(set) var presets: [Components.Schemas.ModelPresetResponse] = []
    private(set) var loadError: String?
    private(set) var saveError: String?
    private(set) var isSaving = false
    var draft: TaskModelDraft?
    var hasChanges: Bool { draft != initialDraft }

    var selectedPreset: Components.Schemas.ModelPresetResponse? {
        let id: String?
        switch draft?.selection {
        case .followAdmin: id = settings?.adminPresetId
        case let .preset(value): id = value
        default: id = nil
        }
        return presets.first { $0.id == id }
    }
    var capabilities: TaskModelCapabilities? { selectedPreset.flatMap { capabilitiesById[$0.id] } }

    static func defaultMaxTokens(for preset: Components.Schemas.ModelPresetResponse) -> Int32 {
        max(1, min(preset.maxOutputTokens, 4096))
    }

    static func reasoningEffortLabel(_ raw: String) -> String {
        switch raw.lowercased() {
        case "minimal": "极简"
        case "low": "低"
        case "medium": "中"
        case "high": "高"
        case "xhigh": "极高"
        default: raw
        }
    }

    init(task: SocialModelTask, client: any TaskModelTransporting, onSessionExpired: @escaping () -> Void) {
        self.task = task; self.client = client; self.onSessionExpired = onSessionExpired
    }

    func fillDefaultMaxTokensIfEmpty() {
        guard var current = draft,
              current.maxTokens.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
              let preset = selectedPreset
        else { return }
        current.maxTokens = String(Self.defaultMaxTokens(for: preset))
        draft = current
    }

    /// 通过批量端点 `GET /api/v1/settings/models` 一次拉取全部任务模型摘要，兼容缺失的可选任务。
    static func loadAllSummaries(
        using client: any TaskModelTransporting
    ) async throws -> [SocialModelTask: String] {
        let items = try await client.listTaskModels()
        let byTask = Dictionary(uniqueKeysWithValues: items.map { ($0.taskType, $0) })
        var summaries: [SocialModelTask: String] = [:]
        for task in SocialModelTask.allCases {
            if let settings = byTask[task.rawValue] {
                summaries[task] = settings.effectivePresetName ?? settings.model ?? "未配置"
            } else {
                summaries[task] = "未配置"
            }
        }
        return summaries
    }

    static func emptySettings(for task: SocialModelTask) -> Components.Schemas.SettingsModelResponse {
        .init(
            assignmentMode: "follow_admin",
            generationConfig: .init(maxTokens: 4096, thinkingMode: "auto"),
            isAdminDefaultConfigured: false,
            taskType: task.rawValue
        )
    }

    func load() async {
        loadGeneration += 1
        let generation = loadGeneration
        do {
            async let settingsListResult = client.listTaskModels()
            async let presetsResult = client.listModelPresets(presetType: "text")
            let (settingsList, models) = try await (settingsListResult, presetsResult)
            let response = settingsList.first(where: { $0.taskType == task.rawValue })
                ?? Self.emptySettings(for: task)
            guard generation == loadGeneration, !Task.isCancelled else { return }
            guard ["custom", "follow_admin"].contains(response.assignmentMode) else {
                throw TaskModelInputError(message: "当前模型配置无法读取，请刷新后重试")
            }
            let enabledModels = models.filter(\.isEnabled)
            let capabilities = try Dictionary(uniqueKeysWithValues: enabledModels.map {
                ($0.id, try JSONDecoder().decode(TaskModelCapabilities.self, from: JSONEncoder().encode($0.capabilities)))
            })
            settings = response; presets = enabledModels; capabilitiesById = capabilities
            var loadedDraft = TaskModelDraft(response)
            if case let .preset(id) = loadedDraft.selection,
               !enabledModels.contains(where: { $0.id == id }) {
                loadedDraft.selection = .unavailable
            }
            if loadedDraft.maxTokens.isEmpty {
                let resolvedId: String? = switch loadedDraft.selection {
                case .followAdmin: response.adminPresetId
                case let .preset(value): value
                case .unavailable: nil
                }
                if let preset = enabledModels.first(where: { $0.id == resolvedId }) {
                    loadedDraft.maxTokens = String(Self.defaultMaxTokens(for: preset))
                }
            }
            draft = loadedDraft; initialDraft = loadedDraft; loadError = nil
        } catch is CancellationError { return }
        catch APIError.unauthenticated {
            guard generation == loadGeneration else { return }
            onSessionExpired()
        }
        catch {
            guard generation == loadGeneration else { return }
            loadError = (error as? TaskModelInputError)?.message ?? "模型设置没加载出来，请重试"
        }
    }

    func configuration() throws -> Components.Schemas.SettingsGenerationConfig {
        guard let draft, let preset = selectedPreset, let capabilities else {
            throw TaskModelInputError(message: "请选择一个可用模型，或等待系统默认模型就绪")
        }
        func optionalNumber(
            _ value: String,
            range: ClosedRange<Double>,
            rangeLabel: String,
            supported: Bool,
            label: String
        ) throws -> Double? {
            let trimmed = value.trimmingCharacters(in: .whitespacesAndNewlines)
            if trimmed.isEmpty { return nil }
            guard supported else { throw TaskModelInputError(message: "所选模型不支持\(label)，请清空该参数") }
            guard let number = Double(trimmed), number.isFinite, range.contains(number) else {
                throw TaskModelInputError(message: "\(label)须为 \(rangeLabel) 之间的数字")
            }
            return number
        }
        let temperature = try optionalNumber(
            draft.temperature,
            range: 0...2,
            rangeLabel: "0–2",
            supported: capabilities.temperature == true,
            label: "创意度（温度）"
        )
        let topP = try optionalNumber(
            draft.topP,
            range: 0...1,
            rangeLabel: "0–1",
            supported: capabilities.top_p == true,
            label: "采样范围"
        )
        let trimmedMaxTokens = draft.maxTokens.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let maxTokens = Int32(trimmedMaxTokens), maxTokens > 0, maxTokens <= preset.maxOutputTokens else {
            throw TaskModelInputError(message: "最大回复长度须为 1–\(preset.maxOutputTokens) 之间的整数")
        }
        if !draft.reasoningEffort.isEmpty {
            guard capabilities.reasoning == true else { throw TaskModelInputError(message: "所选模型不支持思考深度，请设为自动") }
            if let efforts = capabilities.reasoning_efforts, !efforts.isEmpty, !efforts.contains(draft.reasoningEffort) {
                throw TaskModelInputError(message: "所选模型不支持该思考深度，请重新选择")
            }
        }
        guard ["auto", "enabled", "disabled"].contains(draft.thinkingMode), draft.thinkingMode == "auto" || capabilities.thinking == true else {
            throw TaskModelInputError(message: "所选模型不支持深度思考设置，请设为自动")
        }
        return .init(maxTokens: maxTokens, reasoningEffort: draft.reasoningEffort.isEmpty ? nil : draft.reasoningEffort,
                     temperature: temperature, thinkingMode: draft.thinkingMode, topP: topP)
    }

    func save() async -> Bool {
        guard let draft, !isSaving else { return false }
        isSaving = true; saveError = nil
        defer { isSaving = false }
        do {
            let config = try configuration()
            let presetId: String?
            if case let .preset(id) = draft.selection { presetId = id } else { presetId = nil }
            let response = try await client.updateTaskModel(taskType: task.rawValue,
                assignmentMode: draft.selection == .followAdmin ? "follow_admin" : "custom",
                modelPresetId: presetId, generationConfig: config)
            settings = response; self.draft = TaskModelDraft(response); initialDraft = self.draft
            return true
        } catch APIError.unauthenticated { onSessionExpired() }
        catch { saveError = (error as? TaskModelInputError)?.message ?? "模型设置没保存成功，请刷新后重试" }
        return false
    }
}
