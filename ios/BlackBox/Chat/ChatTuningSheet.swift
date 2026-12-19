import SwiftUI
import Networking
import DesignSystem

/// 对话参数微调校验错误（与后端 `conversations.rs` 校验规则对齐）。
enum ChatTuningValidationError: LocalizedError, Equatable, Sendable {
    case invalidTemperature
    case invalidTopP
    case invalidMaxTokens(limit: Int32)
    case unsupportedThinkingMode
    case unsupportedReasoningEffort
    case reasoningBudgetConflict

    var errorDescription: String? {
        switch self {
        case .invalidTemperature:
            "温度需要在 0 到 2 之间"
        case .invalidTopP:
            "Top-P 需要在 0 到 1 之间"
        case let .invalidMaxTokens(limit):
            "最大输出需在 1 到 \(limit) Token 之间"
        case .unsupportedThinkingMode:
            "当前模型不支持思考模式切换"
        case .unsupportedReasoningEffort:
            "当前模型不支持所选推理强度"
        case .reasoningBudgetConflict:
            "关闭思考时不能保留正数推理预算"
        }
    }
}

private struct ChatTuningCapabilities: Decodable {
    let temperature: Bool?
    let top_p: Bool?
    let top_k: Bool?
    let reasoning: Bool?
    let thinking: Bool?
    let reasoning_efforts: [String]?
    let structured_output: Bool?
    let tool_call: Bool?
}

/// 纯值草稿：按当前模型预设的能力门控参数字段，并校验冲突后构建 `GenerationConfigRequest`。
@MainActor
struct ChatTuningDraft: Equatable, Sendable {
    let supportsTemperature: Bool
    let supportsTopP: Bool
    let supportsTopK: Bool
    let supportsThinking: Bool
    let supportsReasoning: Bool
    let supportsStructuredOutput: Bool
    let supportsToolCall: Bool
    let allowedReasoningEfforts: [String]
    let maxOutputTokens: Int32
    let presetName: String?

    var thinkingMode: String
    var reasoningEffort: String
    var useCustomTemperature: Bool
    var temperature: Double
    var useCustomTopP: Bool
    var topP: Double
    var maxTokens: Int32

    init(
        preset: Components.Schemas.ModelPresetResponse?,
        existing: Components.Schemas.GenerationConfigRequest?
    ) {
        let capabilities = Self.decodeCapabilities(for: preset)
        supportsTemperature = capabilities?.temperature == true
        supportsTopP = capabilities?.top_p == true
        supportsTopK = capabilities?.top_k == true
        supportsThinking = capabilities?.thinking == true
        supportsReasoning = capabilities?.reasoning == true
        supportsStructuredOutput = capabilities?.structured_output == true
        supportsToolCall = capabilities?.tool_call == true
        allowedReasoningEfforts = capabilities?.reasoning_efforts ?? []
        let rawMax = preset?.maxOutputTokens ?? 65_535
        maxOutputTokens = max(1, min(rawMax, 65_535))
        presetName = preset?.name

        if supportsThinking,
           let mode = existing?.thinkingMode,
           ["auto", "enabled", "disabled"].contains(mode) {
            thinkingMode = mode
        } else {
            thinkingMode = "auto"
        }

        if supportsReasoning,
           let effort = existing?.reasoningEffort?.trimmingCharacters(in: .whitespacesAndNewlines),
           !effort.isEmpty,
           (allowedReasoningEfforts.isEmpty || allowedReasoningEfforts.contains(effort)) {
            reasoningEffort = effort
        } else {
            reasoningEffort = ""
        }

        if supportsTemperature, let temp = existing?.temperature {
            useCustomTemperature = true
            temperature = min(max(temp, 0), 2)
        } else {
            useCustomTemperature = false
            temperature = 0.7
        }

        if supportsTopP, let p = existing?.topP {
            useCustomTopP = true
            topP = min(max(p, 0), 1)
        } else {
            useCustomTopP = false
            topP = 0.9
        }

        if let existingMax = existing?.maxTokens, existingMax > 0 {
            maxTokens = min(existingMax, maxOutputTokens)
        } else if let preset {
            maxTokens = min(TaskModelStore.defaultMaxTokens(for: preset), maxOutputTokens)
        } else {
            maxTokens = min(4096, maxOutputTokens)
        }
    }

    func buildRequest(
        preserving existing: Components.Schemas.GenerationConfigRequest?
    ) -> Result<Components.Schemas.GenerationConfigRequest, ChatTuningValidationError> {
        let clampedMax = maxTokens
        guard clampedMax >= 1 && clampedMax <= maxOutputTokens else {
            return .failure(.invalidMaxTokens(limit: maxOutputTokens))
        }

        let finalTemp: Double?
        if supportsTemperature && useCustomTemperature {
            guard (0.0 ... 2.0).contains(temperature) else {
                return .failure(.invalidTemperature)
            }
            finalTemp = (temperature * 100).rounded() / 100
        } else {
            finalTemp = nil
        }

        let finalTopP: Double?
        if supportsTopP && useCustomTopP {
            guard (0.0 ... 1.0).contains(topP) else {
                return .failure(.invalidTopP)
            }
            finalTopP = (topP * 100).rounded() / 100
        } else {
            finalTopP = nil
        }

        let finalThinkingMode: String
        if thinkingMode != "auto" {
            guard supportsThinking else {
                return .failure(.unsupportedThinkingMode)
            }
            finalThinkingMode = thinkingMode
        } else {
            finalThinkingMode = "auto"
        }

        let trimmedEffort = reasoningEffort.trimmingCharacters(in: .whitespacesAndNewlines)
        let finalEffort: String?
        if !trimmedEffort.isEmpty {
            guard supportsReasoning else {
                return .failure(.unsupportedReasoningEffort)
            }
            if !allowedReasoningEfforts.isEmpty && !allowedReasoningEfforts.contains(trimmedEffort) {
                return .failure(.unsupportedReasoningEffort)
            }
            finalEffort = trimmedEffort
        } else {
            finalEffort = nil
        }

        // 对齐后端冲突校验：disabled 思考时不得携带 reasoning_enabled=true 或正数 reasoning_budget。
        let preservedReasoningEnabled: Bool?
        if supportsReasoning {
            if finalThinkingMode == "disabled" && existing?.reasoningEnabled == true {
                preservedReasoningEnabled = false
            } else if finalThinkingMode == "enabled" && existing?.reasoningEnabled == false {
                preservedReasoningEnabled = true
            } else {
                preservedReasoningEnabled = existing?.reasoningEnabled
            }
        } else {
            preservedReasoningEnabled = nil
        }

        let preservedReasoningBudget: Int32?
        if supportsReasoning {
            if finalThinkingMode == "disabled" || preservedReasoningEnabled == false {
                preservedReasoningBudget = nil
            } else {
                preservedReasoningBudget = existing?.reasoningBudget
            }
        } else {
            preservedReasoningBudget = nil
        }

        if (finalThinkingMode == "disabled" || preservedReasoningEnabled == false),
           let budget = preservedReasoningBudget, budget > 0 {
            return .failure(.reasoningBudgetConflict)
        }

        return .success(Components.Schemas.GenerationConfigRequest(
            frequencyPenalty: existing?.frequencyPenalty,
            maxTokens: clampedMax,
            parallelToolCalls: supportsToolCall ? existing?.parallelToolCalls : nil,
            presencePenalty: existing?.presencePenalty,
            reasoningBudget: preservedReasoningBudget,
            reasoningEffort: finalEffort,
            reasoningEnabled: preservedReasoningEnabled,
            responseFormat: supportsStructuredOutput ? existing?.responseFormat : nil,
            seed: existing?.seed,
            temperature: finalTemp,
            thinkingMode: finalThinkingMode,
            topK: supportsTopK ? existing?.topK : nil,
            topP: finalTopP
        ))
    }

    private static func decodeCapabilities(
        for preset: Components.Schemas.ModelPresetResponse?
    ) -> ChatTuningCapabilities? {
        guard let preset, let data = try? JSONEncoder().encode(preset.capabilities) else { return nil }
        return try? JSONDecoder().decode(ChatTuningCapabilities.self, from: data)
    }
}

/// P4 单会话参数微调弹层：按模型能力门控思考模式、推理强度、采样与最大输出。
struct ChatTuningSheet: View {
    let preset: Components.Schemas.ModelPresetResponse?
    let existingConfig: Components.Schemas.GenerationConfigRequest?
    var onSave: (Components.Schemas.GenerationConfigRequest) async -> String?

    @Environment(\.dismiss) private var dismiss
    @State private var draft: ChatTuningDraft
    private let initialDraft: ChatTuningDraft
    @State private var maxTokensText: String
    @State private var isSaving = false
    @State private var errorMessage: String?

    init(
        preset: Components.Schemas.ModelPresetResponse?,
        existingConfig: Components.Schemas.GenerationConfigRequest?,
        onSave: @escaping (Components.Schemas.GenerationConfigRequest) async -> String?
    ) {
        let initial = ChatTuningDraft(preset: preset, existing: existingConfig)
        self.preset = preset
        self.existingConfig = existingConfig
        self.onSave = onSave
        self.initialDraft = initial
        _draft = State(initialValue: initial)
        _maxTokensText = State(initialValue: String(initial.maxTokens))
    }

    private var hasChanges: Bool {
        draft != initialDraft
    }

    private static let thinkingOptions: [(value: String, label: String)] = [
        ("auto", "自动"),
        ("enabled", "开启"),
        ("disabled", "关闭"),
    ]

    var body: some View {
        NavigationStack {
            List {
                if let errorMessage {
                    BBInlineError(errorMessage)
                        .listRowBackground(Color.clear)
                        .listRowSeparator(.hidden)
                }

                Section("当前模型") {
                    LabeledContent("模型预设", value: draft.presetName ?? "默认")
                        .listRowBackground(Color.bbCard)
                        .listRowSeparatorTint(Color.bbSeparator)
                    LabeledContent("输出上限") {
                        Text("\(draft.maxOutputTokens) Token")
                            .monospacedDigit()
                            .foregroundStyle(Color.bbSubtext)
                    }
                    .listRowBackground(Color.bbCard)
                    .listRowSeparatorTint(Color.bbSeparator)
                }

                if draft.supportsThinking || draft.supportsReasoning {
                    Section("思考与推理") {
                        if draft.supportsThinking {
                            Picker("思考模式", selection: $draft.thinkingMode) {
                                ForEach(Self.thinkingOptions, id: \.value) { option in
                                    Text(option.label).tag(option.value)
                                }
                            }
                            .pickerStyle(.segmented)
                            .disabled(isSaving)
                            .listRowBackground(Color.bbCard)
                            .listRowSeparatorTint(Color.bbSeparator)
                        }

                        if draft.supportsReasoning {
                            let effortOptions = draft.allowedReasoningEfforts.isEmpty
                                ? ["low", "medium", "high"]
                                : draft.allowedReasoningEfforts
                            Picker("推理强度", selection: $draft.reasoningEffort) {
                                Text("默认").tag("")
                                ForEach(effortOptions, id: \.self) { effort in
                                    Text(effortLabel(effort)).tag(effort)
                                }
                            }
                            .disabled(isSaving)
                            .listRowBackground(Color.bbCard)
                            .listRowSeparatorTint(Color.bbSeparator)
                        }
                    }
                } else {
                    Section("思考与推理") {
                        Text("当前模型不支持思考模式或推理强度覆盖。")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                            .listRowBackground(Color.bbCard)
                    }
                }

                Section("采样参数") {
                    if draft.supportsTemperature {
                        Toggle("自定义温度", isOn: $draft.useCustomTemperature)
                            .disabled(isSaving)
                            .listRowBackground(Color.bbCard)
                            .listRowSeparatorTint(Color.bbSeparator)
                        if draft.useCustomTemperature {
                            VStack(alignment: .leading, spacing: 6) {
                                HStack {
                                    Text("温度")
                                        .font(.bbMessage)
                                    Spacer()
                                    Text(String(format: "%.2f", draft.temperature))
                                        .font(.bbCaption)
                                        .monospacedDigit()
                                        .foregroundStyle(Color.bbSubtext)
                                }
                                Slider(value: $draft.temperature, in: 0 ... 2, step: 0.05)
                                    .disabled(isSaving)
                                    .accessibilityLabel("温度")
                            }
                            .listRowBackground(Color.bbCard)
                            .listRowSeparatorTint(Color.bbSeparator)
                        }
                    } else {
                        Text("当前模型不支持自定义温度。")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                            .listRowBackground(Color.bbCard)
                            .listRowSeparatorTint(Color.bbSeparator)
                    }

                    if draft.supportsTopP {
                        Toggle("自定义 Top-P", isOn: $draft.useCustomTopP)
                            .disabled(isSaving)
                            .listRowBackground(Color.bbCard)
                            .listRowSeparatorTint(Color.bbSeparator)
                        if draft.useCustomTopP {
                            VStack(alignment: .leading, spacing: 6) {
                                HStack {
                                    Text("Top-P")
                                        .font(.bbMessage)
                                    Spacer()
                                    Text(String(format: "%.2f", draft.topP))
                                        .font(.bbCaption)
                                        .monospacedDigit()
                                        .foregroundStyle(Color.bbSubtext)
                                }
                                Slider(value: $draft.topP, in: 0 ... 1, step: 0.05)
                                    .disabled(isSaving)
                                    .accessibilityLabel("Top-P")
                            }
                            .listRowBackground(Color.bbCard)
                            .listRowSeparatorTint(Color.bbSeparator)
                        }
                    }
                }

                Section("回复长度上限") {
                    HStack {
                        Text("最大输出 Token")
                            .font(.bbMessage)
                        Spacer()
                        TextField("例如 4096", text: $maxTokensText)
                            .keyboardType(.numberPad)
                            .multilineTextAlignment(.trailing)
                            .monospacedDigit()
                            .frame(minWidth: 96, minHeight: 44)
                            .disabled(isSaving)
                            .onChange(of: maxTokensText) { _, newValue in
                                let digitsOnly = newValue.filter(\.isNumber)
                                if digitsOnly != newValue {
                                    maxTokensText = digitsOnly
                                }
                                if let parsed = Int32(digitsOnly), parsed > 0 {
                                    draft.maxTokens = min(parsed, draft.maxOutputTokens)
                                }
                            }
                    }
                    .listRowBackground(Color.bbCard)
                    .listRowSeparatorTint(Color.bbSeparator)

                    Text("取值范围 1 到 \(draft.maxOutputTokens) Token，切换模型时会自动按新模型上限适配。")
                        .font(.bbCaption)
                        .monospacedDigit()
                        .foregroundStyle(Color.bbSubtext)
                        .listRowBackground(Color.clear)
                        .listRowSeparator(.hidden)
                }
            }
            .listStyle(.insetGrouped)
            .scrollContentBackground(.hidden)
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle("对话参数微调")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) { dismiss() }
                        .disabled(isSaving)
                        .accessibilityLabel("取消")
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        Task { await submit() }
                    } label: {
                        if isSaving {
                            ProgressView().controlSize(.small)
                        } else {
                            Text("保存").fontWeight(.semibold)
                        }
                    }
                    .disabled(isSaving || preset == nil || !hasChanges)
                }
            }
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .presentationDetents([.medium, .large])
        .interactiveDismissDisabled(hasChanges || isSaving)
    }

    private func effortLabel(_ value: String) -> String {
        switch value.lowercased() {
        case "low": "轻度"
        case "medium": "均衡"
        case "high": "深入"
        case "xhigh": "极致"
        default: value
        }
    }

    private func submit() async {
        guard !isSaving else { return }
        guard let parsed = Int32(maxTokensText), parsed >= 1 && parsed <= draft.maxOutputTokens else {
            errorMessage = ChatTuningValidationError.invalidMaxTokens(limit: draft.maxOutputTokens).errorDescription
            return
        }
        draft.maxTokens = parsed
        let request: Components.Schemas.GenerationConfigRequest
        switch draft.buildRequest(preserving: existingConfig) {
        case let .success(valid):
            request = valid
        case let .failure(validationError):
            errorMessage = validationError.errorDescription
            return
        }

        isSaving = true
        errorMessage = nil
        defer { isSaving = false }
        if let error = await onSave(request) {
            errorMessage = error
        } else {
            dismiss()
        }
    }
}
