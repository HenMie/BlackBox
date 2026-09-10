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

/// A5 聊天页模型选择器(二期):输入栏上方的小药丸(当前模型名),点开是
/// 底部弹层列表;按会话切换(PATCH conversation,下一次发送即生效)。
/// 数据层:当前值来自 GET conversation(modelPresetId / presetName),可选列表
/// 来自 GET model-presets?preset_type=text。
///
/// 切换语义与前端 `conversation-model-controls.tsx` 对齐:改 `model_preset_id`
/// 时同请求携带**目标预设的默认生成配置**(而不是回带会话旧配置)。
/// 旧配置带着上一个模型调过的温度 / max_tokens,服务端会按目标预设的能力与
/// 输出上限逐项校验(`validate_generation_config_for_preset`)——回带旧值正是
/// “点了模型没反应”的来源(400 被弹层挡住)。
@Observable
@MainActor
final class ModelSelectorStore {
    enum Phase: Equatable {
        /// 尚未加载(药丸显示"默认")。
        case idle
        case loading
        case loaded
        /// 加载失败(弹层里"没加载出来,点这里重试")。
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
    /// 正在切换的 preset id(弹层里该行显示载入中;非 nil 期间禁用整列表)。
    private(set) var switchingPresetId: String?
    /// 切换失败的可见原因(在弹层里就地显示——底部弹层盖住了聊天页的 toast,
    /// 只发 toast 时用户看到的就是“点了没反应”)。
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

    /// 药丸文案:当前 preset 名 > 无可用模型"未配置" > "默认"。
    var pillTitle: String {
        if let currentPresetName { return currentPresetName }
        if phase == .loaded, presets.isEmpty { return "未配置" }
        return "默认"
    }

    /// 无可用模型时禁用选择(药丸不再可点)。
    var isSelectionDisabled: Bool {
        phase == .loaded && presets.isEmpty
    }

    /// 进聊天页时静默加载一次;失败态由弹层里的重试入口再走 load()。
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
            // 服务端已过滤启用+校验通过,这里再防御一层 is_enabled。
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

    /// 切换本会话模型(PATCH 同请求携带目标预设的默认生成配置)。
    /// 成功返回 true(由 UI 收弹层);失败留在弹层里就地说明。
    @discardableResult
    func select(_ preset: Components.Schemas.ModelPresetResponse) async -> Bool {
        // 点当前项 = 直接收起,不发请求。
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
            selectionError = "没切换成功,稍后再试"
            return false
        }
    }

    /// 目标预设的默认生成配置(与前端 `lib/generation-config.ts` 的
    /// `defaultGenerationConfig` 同语义):温度 / Top P / 推理强度留空、
    /// 思考模式回 auto、max_tokens 收在目标模型输出上限内(服务端按上限校验)。
    /// 服务端常量上限 65535 与前端一致。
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

/// A5 药丸入口:轻量胶囊(图标 + 当前模型名),不破坏输入栏的干净。
struct ModelSelectorPill: View {
    let title: String
    var isDisabled = false
    var action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack(spacing: 5) {
                Image(systemName: "cpu")
                    .font(.caption2)
                Text(title)
                    .font(.bbCaption)
                    .lineLimit(1)
            }
            .foregroundStyle(Color.bbSubtext)
            .padding(.horizontal, 10)
            .padding(.vertical, 5)
            .background(Color.bbCard, in: Capsule())
            .contentShape(Capsule())
        }
        .buttonStyle(.plain)
        .disabled(isDisabled)
        .opacity(isDisabled ? 0.6 : 1)
        .accessibilityLabel("当前模型:\(title)")
        .accessibilityHint(isDisabled ? "未配置可用模型" : "点按更换本会话使用的模型")
    }
}

/// 弹层列表条目(从 ModelPresetResponse 归一,纯值便于 Preview)。
struct ModelPresetItem: Identifiable, Equatable {
    let id: String
    let name: String
    /// "provider · model_name" 副标题。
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

/// 弹层列表(纯视图):选中回调带上条目;`isInteractionDisabled` 切换中禁用整列表,
/// `switchingId` 那一行行尾显示载入中。
struct ModelPresetList: View {
    let items: [ModelPresetItem]
    var isInteractionDisabled = false
    /// 正在切换的条目 id。
    var switchingId: String?
    var onSelect: (ModelPresetItem) -> Void

    var body: some View {
        ScrollView {
            VStack(spacing: 10) {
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
                                ProgressView().controlSize(.small)
                            } else if item.isCurrent {
                                Image(systemName: "checkmark")
                                    .font(.body.weight(.semibold))
                                    .foregroundStyle(Color.bbAccent)
                            }
                        }
                        .padding(.horizontal, 14)
                        .padding(.vertical, 12)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .background(
                        Color.bbCard,
                        in: RoundedRectangle(cornerRadius: 14, style: .continuous)
                    )
                }
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 16)
        }
        // 切换中禁用整列表,避免连点并发 PATCH。
        .disabled(isInteractionDisabled)
    }
}

/// A5 底部弹层:可选模型列表(三态:骨架 / 行内重试 / 空态 / 列表)。
struct ModelSelectorSheet: View {
    let store: ModelSelectorStore

    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            content
                .background(Color.bbBackground)
                .navigationTitle("这个对话用哪个模型")
                .navigationBarTitleDisplayMode(.inline)
        }
        .presentationDetents([.medium])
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
                    subtitle: "在服务端配置模型后,这里会出现可选列表"
                )
            } else {
                VStack(spacing: 0) {
                    // 切换失败就地说明:弹层盖住了聊天页 toast,只发 toast 等于没反馈。
                    if let error = store.selectionError {
                        HStack(spacing: 6) {
                            Image(systemName: "exclamationmark.circle")
                            Text(error)
                            Spacer(minLength: 0)
                        }
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbDanger)
                        .padding(.horizontal, 20)
                        .padding(.top, 12)
                    }
                    ModelPresetList(
                        items: store.presets.map { ModelPresetItem($0, currentPresetId: store.currentPresetId) },
                        isInteractionDisabled: store.isSwitching,
                        switchingId: store.switchingPresetId
                    ) { item in
                        guard let preset = store.presets.first(where: { $0.id == item.id }) else { return }
                        Task {
                            if await store.select(preset) { dismiss() }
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
        .accessibilityHidden(true)
    }
}

/// 弹层内的空态 / 失败占位(✦ 签名 + 一句话 + 可选重试)。
private struct ModelSelectorStatePlaceholder: View {
    let title: String
    var subtitle: String? = nil
    var actionTitle: String? = nil
    var action: (() -> Void)? = nil

    var body: some View {
        VStack(spacing: 12) {
            Spacer()
            Text("✦")
                .font(.system(size: 24))
                .foregroundStyle(Color.bbAccent.opacity(0.18))
            Text(title)
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
            if let subtitle {
                Text(subtitle)
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }
            if let actionTitle, let action {
                Button(action: action) {
                    Label(actionTitle, systemImage: "arrow.clockwise")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                }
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

#Preview("药丸 · 深色") {
    VStack(spacing: 12) {
        ModelSelectorPill(title: "GPT-5.6 Terra") {}
        ModelSelectorPill(title: "默认") {}
        ModelSelectorPill(title: "未配置", isDisabled: true) {}
    }
    .padding()
    .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .bottomLeading)
    .background(Color.bbBackground)
    .preferredColorScheme(.dark)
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

#Preview("列表 · 深色") {
    ModelPresetList(items: [
        ModelPresetItem(id: "1", name: "GPT-5.6 Terra", subtitle: "openai · gpt-5.6-terra", isCurrent: true),
        ModelPresetItem(id: "2", name: "Claude Sonnet", subtitle: "anthropic · claude-sonnet-4", isCurrent: false),
        ModelPresetItem(id: "3", name: "DeepSeek", subtitle: "deepseek · deepseek-chat", isCurrent: false),
    ]) { _ in }
    .background(Color.bbBackground)
    .preferredColorScheme(.dark)
}
