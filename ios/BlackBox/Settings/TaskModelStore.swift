import Foundation
import Networking

enum SocialModelTask: String, Identifiable, CaseIterable {
    case diary, moment
    var id: String { rawValue }
    var title: String { self == .diary ? "日记模型" : "动态模型" }
}

struct TaskModelCapabilities: Decodable {
    let temperature: Bool?
    let top_p: Bool?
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
        maxTokens = String(response.generationConfig.maxTokens)
        reasoningEffort = response.generationConfig.reasoningEffort ?? ""
        thinkingMode = response.generationConfig.thinkingMode
    }
}

protocol TaskModelTransporting: Sendable {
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

    init(task: SocialModelTask, client: any TaskModelTransporting, onSessionExpired: @escaping () -> Void) {
        self.task = task; self.client = client; self.onSessionExpired = onSessionExpired
    }

    func load() async {
        loadGeneration += 1
        let generation = loadGeneration
        do {
            async let settingsResult = client.taskModel(taskType: task.rawValue)
            async let presetsResult = client.listModelPresets(presetType: "text")
            let (response, models) = try await (settingsResult, presetsResult)
            guard generation == loadGeneration, !Task.isCancelled else { return }
            guard ["custom", "follow_admin"].contains(response.assignmentMode) else {
                throw TaskModelInputError(message: "模型指派状态无法识别，请刷新设置")
            }
            let capabilities = try Dictionary(uniqueKeysWithValues: models.map {
                ($0.id, try JSONDecoder().decode(TaskModelCapabilities.self, from: JSONEncoder().encode($0.capabilities)))
            })
            settings = response; presets = models; capabilitiesById = capabilities
            draft = TaskModelDraft(response); initialDraft = draft; loadError = nil
        } catch is CancellationError { return }
        catch APIError.unauthenticated { onSessionExpired() }
        catch {
            guard generation == loadGeneration else { return }
            loadError = (error as? TaskModelInputError)?.message ?? "模型设置未加载，请重试"
        }
    }

    func configuration() throws -> Components.Schemas.SettingsGenerationConfig {
        guard let draft, let preset = selectedPreset, let capabilities else {
            throw TaskModelInputError(message: "请选择可用模型，或配置有效的管理员默认模型")
        }
        func optionalNumber(_ value: String, range: ClosedRange<Double>, supported: Bool, label: String) throws -> Double? {
            if value.trimmingCharacters(in: .whitespaces).isEmpty { return nil }
            guard supported else { throw TaskModelInputError(message: "所选模型不支持\(label)，请清空该参数") }
            guard let number = Double(value), number.isFinite, range.contains(number) else {
                throw TaskModelInputError(message: "\(label)须为 \(range.lowerBound)–\(range.upperBound) 之间的数字")
            }
            return number
        }
        let temperature = try optionalNumber(draft.temperature, range: 0...2, supported: capabilities.temperature == true, label: "温度")
        let topP = try optionalNumber(draft.topP, range: 0...1, supported: capabilities.top_p == true, label: "Top P")
        guard let maxTokens = Int32(draft.maxTokens), maxTokens > 0, maxTokens <= preset.maxOutputTokens else {
            throw TaskModelInputError(message: "最大输出须为 1–\(preset.maxOutputTokens) 之间的整数")
        }
        if !draft.reasoningEffort.isEmpty {
            guard capabilities.reasoning == true else { throw TaskModelInputError(message: "所选模型不支持推理强度，请恢复自动") }
            if let efforts = capabilities.reasoning_efforts, !efforts.isEmpty, !efforts.contains(draft.reasoningEffort) {
                throw TaskModelInputError(message: "所选模型不支持此推理强度，请重新选择")
            }
        }
        guard ["auto", "enabled", "disabled"].contains(draft.thinkingMode), draft.thinkingMode == "auto" || capabilities.thinking == true else {
            throw TaskModelInputError(message: "所选模型不支持此思考模式，请恢复自动")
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
        catch { saveError = (error as? TaskModelInputError)?.message ?? "模型设置未保存，请刷新模型列表后重试" }
        return false
    }
}
