import SwiftUI
import Networking
import DesignSystem

/// 聊天页模型选择器实际需要的网络面(便于单测注入测试替身)。
protocol ConversationModelTransporting: Sendable {
    func getConversation(id: String) async throws -> Components.Schemas.ConversationResponse
    func listModelPresets(presetType: String?) async throws -> [Components.Schemas.ModelPresetResponse]
    func updateConversationModel(
        id: String,
        modelPresetId: String,
        generationConfig: Components.Schemas.GenerationConfigRequest
    ) async throws -> Components.Schemas.ConversationResponse
}

extension BlackBoxClient: ConversationModelTransporting {}

@Observable
@MainActor
final class ModelSelectorStore {
    enum Phase: Equatable {
        case idle
        case loading
        case loaded
        case failed
    }

    private let client: any ConversationModelTransporting
    private let conversationId: String
    private let onSessionExpired: () -> Void
    private let onToast: (BBToastMessage) -> Void

    private(set) var phase: Phase = .idle
    private(set) var presets: [Components.Schemas.ModelPresetResponse] = []
    private(set) var currentPresetId: String?
    private(set) var currentPresetName: String?
    private(set) var switchingPresetId: String?
    private(set) var selectionError: String?

    var isSwitching: Bool { switchingPresetId != nil }

    init(
        client: any ConversationModelTransporting,
        conversationId: String,
        onSessionExpired: @escaping () -> Void,
        onToast: @escaping (BBToastMessage) -> Void
    ) {
        self.client = client
        self.conversationId = conversationId
        self.onSessionExpired = onSessionExpired
        self.onToast = onToast
    }

    var pillTitle: String {
        if let currentPresetName { return currentPresetName }
        if phase == .loaded, presets.isEmpty { return "未配置" }
        return "默认"
    }

    var isSelectionDisabled: Bool {
        phase == .loaded && presets.isEmpty
    }

    func loadIfNeeded() async {
        guard phase == .idle else { return }
        await load()
    }

    func load() async {
        phase = .loading
        do {
            async let conversationResult = client.getConversation(id: conversationId)
            async let presetsResult = client.listModelPresets(presetType: "text")
            let (conversation, presets) = try await (conversationResult, presetsResult)
            self.presets = presets.filter(\.isEnabled)
            currentPresetId = conversation.modelPresetId
            currentPresetName = conversation.presetName
            phase = .loaded
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            phase = .failed
        }
    }

    @discardableResult
    func select(_ preset: Components.Schemas.ModelPresetResponse) async -> Bool {
        guard preset.id != currentPresetId else { return true }
        guard switchingPresetId == nil else { return false }
        selectionError = nil
        switchingPresetId = preset.id
        defer { switchingPresetId = nil }
        do {
            let updated = try await client.updateConversationModel(
                id: conversationId,
                modelPresetId: preset.id,
                generationConfig: Self.defaultGenerationConfig(for: preset)
            )
            currentPresetId = updated.modelPresetId
            currentPresetName = updated.presetName
            onToast(BBToastMessage("已切换到 \(preset.name)"))
            return true
        } catch APIError.unauthenticated {
            onSessionExpired()
            return false
        } catch {
            selectionError = "没切换成功，稍后再试"
            return false
        }
    }

    static func defaultGenerationConfig(
        for preset: Components.Schemas.ModelPresetResponse
    ) -> Components.Schemas.GenerationConfigRequest {
        Components.Schemas.GenerationConfigRequest(
            maxTokens: min(max(preset.maxOutputTokens, 1), 65_535),
            reasoningEffort: nil,
            temperature: nil,
            thinkingMode: "auto",
            topP: nil
        )
    }
}

/// A5 药丸入口:轻量胶囊外观 + 44pt 触控高度。
struct ModelSelectorPill: View {
    let title: String
    var isDisabled = false
    var action: () -> Void

    var body: some View {
        Button(action: action) {
            Text(title)
                .font(.bbCaption)
                .lineLimit(1)
                .foregroundStyle(Color.bbSubtext)
                .padding(.horizontal, 11)
                .padding(.vertical, 6)
                .background(Color.bbBackground.opacity(0.85), in: Capsule())
                .overlay {
                    Capsule().strokeBorder(Color.bbSeparator, lineWidth: 0.5)
                }
                .frame(minHeight: 44)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .disabled(isDisabled)
        .opacity(isDisabled ? 0.6 : 1)
        .accessibilityLabel("当前模型：\(title)")
        .accessibilityHint(isDisabled ? "未配置可用模型" : "点按更换本对话使用的模型")
    }
}

struct ModelPresetItem: Identifiable, Equatable {
    let id: String
    let name: String
    let subtitle: String
    let isCurrent: Bool

    init(_ preset: Components.Schemas.ModelPresetResponse, currentPresetId: String?) {
        id = preset.id
        name = preset.name
        subtitle = [preset.provider, preset.modelName].joined(separator: " · ")
        isCurrent = preset.id == currentPresetId
    }

    init(id: String, name: String, subtitle: String, isCurrent: Bool) {
        self.id = id
        self.name = name
        self.subtitle = subtitle
        self.isCurrent = isCurrent
    }
}

/// 原生 `.insetGrouped` 列表 + 选中无障碍语义。
struct ModelPresetList: View {
    let items: [ModelPresetItem]
    var isInteractionDisabled = false
    var switchingId: String?
    var onSelect: (ModelPresetItem) -> Void

    var body: some View {
        List {
            Section {
                ForEach(items) { item in
                    Button {
                        onSelect(item)
                    } label: {
                        HStack(spacing: 12) {
                            VStack(alignment: .leading, spacing: 3) {
                                Text(item.name)
                                    .font(.bbListTitle)
                                    .foregroundStyle(Color.bbInk)
                                Text(item.subtitle)
                                    .font(.bbCaption)
                                    .foregroundStyle(Color.bbSubtext)
                                    .lineLimit(1)
                            }
                            Spacer()
                            if item.id == switchingId {
                                ProgressView()
                                    .controlSize(.small)
                                    .accessibilityLabel("正在切换")
                            } else if item.isCurrent {
                                Image(systemName: "checkmark")
                                    .font(.body.weight(.semibold))
                                    .foregroundStyle(Color.bbAccent)
                                    .accessibilityHidden(true)
                            }
                        }
                        .padding(.vertical, 4)
                        .frame(minHeight: 44)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityAddTraits(item.isCurrent ? .isSelected : [])
                    .listRowBackground(Color.bbCard)
                    .listRowSeparatorTint(Color.bbSeparator)
                }
            }
        }
        .listStyle(.insetGrouped)
        .scrollContentBackground(.hidden)
        .disabled(isInteractionDisabled)
    }
}

/// A5 底部弹层:保留原生 Liquid Glass 弹层表面 + 显式关闭按钮 + `[.medium, .large]` 弹性高度。
struct ModelSelectorSheet: View {
    let store: ModelSelectorStore

    @Environment(\.dismiss) private var dismiss
    @State private var selectionHaptic = 0

    var body: some View {
        NavigationStack {
            content
                .navigationTitle("这个对话用哪个模型")
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(role: .close) { dismiss() }
                            .accessibilityLabel("关闭")
                    }
                }
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .presentationDetents([.medium, .large])
        .sensoryFeedback(.selection, trigger: selectionHaptic)
    }

    @ViewBuilder
    private var content: some View {
        switch store.phase {
        case .idle, .loading:
            skeletonRows
        case .failed:
            ModelSelectorStatePlaceholder(
                title: "没加载出来",
                actionTitle: "点这里重试"
            ) {
                Task { await store.load() }
            }
        case .loaded:
            if store.presets.isEmpty {
                ModelSelectorStatePlaceholder(
                    title: "还没有可用模型",
                    subtitle: "在服务器配置模型后，这里会出现可选列表"
                )
            } else {
                VStack(spacing: 0) {
                    if let error = store.selectionError {
                        BBInlineError(error)
                            .padding(.horizontal, 16)
                            .padding(.top, 12)
                    }
                    ModelPresetList(
                        items: store.presets.map { ModelPresetItem($0, currentPresetId: store.currentPresetId) },
                        isInteractionDisabled: store.isSwitching,
                        switchingId: store.switchingPresetId
                    ) { item in
                        guard let preset = store.presets.first(where: { $0.id == item.id }) else { return }
                        Task {
                            if await store.select(preset) {
                                selectionHaptic += 1
                                dismiss()
                            }
                        }
                    }
                }
            }
        }
    }

    private var skeletonRows: some View {
        VStack(spacing: 10) {
            ForEach(0 ..< 3, id: \.self) { _ in
                RoundedRectangle(cornerRadius: 14, style: .continuous)
                    .fill(Color.bbSeparator)
                    .frame(height: 56)
            }
            Spacer()
        }
        .padding(.horizontal, 16)
        .padding(.top, 16)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("正在加载可选模型")
    }
}

private struct ModelSelectorStatePlaceholder: View {
    let title: String
    var subtitle: String? = nil
    var actionTitle: String? = nil
    var action: (() -> Void)? = nil

    var body: some View {
        VStack(spacing: 12) {
            Spacer()
            Text("✦")
                .font(.title2)
                .foregroundStyle(Color.bbAccent.opacity(0.18))
                .accessibilityHidden(true)
            Text(title)
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
            if let subtitle {
                Text(subtitle)
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .multilineTextAlignment(.center)
                    .padding(.horizontal, 24)
            }
            if let actionTitle, let action {
                Button(action: action) {
                    Label(actionTitle, systemImage: "arrow.clockwise")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbAccent)
                        .padding(.horizontal, 16)
                        .frame(minHeight: 44)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
            }
            Spacer()
        }
        .frame(maxWidth: .infinity)
    }
}

#Preview("药丸 · 浅色") {
    VStack(spacing: 12) {
        ModelSelectorPill(title: "GPT-5.6 Terra") {}
        ModelSelectorPill(title: "默认") {}
        ModelSelectorPill(title: "未配置", isDisabled: true) {}
    }
    .padding()
    .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .bottomLeading)
    .background(Color.bbBackground)
    .preferredColorScheme(.light)
}

#Preview("列表 · 浅色") {
    ModelPresetList(items: [
        ModelPresetItem(id: "1", name: "GPT-5.6 Terra", subtitle: "openai · gpt-5.6-terra", isCurrent: true),
        ModelPresetItem(id: "2", name: "Claude Sonnet", subtitle: "anthropic · claude-sonnet-4", isCurrent: false),
        ModelPresetItem(id: "3", name: "DeepSeek", subtitle: "deepseek · deepseek-chat", isCurrent: false),
    ]) { _ in }
    .background(Color.bbBackground)
    .preferredColorScheme(.light)
}
