import SwiftUI
import Networking
import DesignSystem

/// A5 聊天页模型选择器(二期):输入栏上方的小药丸(当前模型名),点开是
/// 底部弹层列表;按会话切换(PATCH conversation,下一次发送即生效)。
/// 数据层:当前值来自 GET conversation(modelPresetId / presetName /
/// generationConfig),可选列表来自 GET model-presets?preset_type=text。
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

    private let client: BlackBoxClient
    private let conversationId: String
    private let onSessionExpired: () -> Void
    private let onToast: (BBToastMessage) -> Void

    private(set) var phase: Phase = .idle
    private(set) var presets: [Components.Schemas.ModelPresetResponse] = []
    private(set) var currentPresetId: String?
    private(set) var currentPresetName: String?
    private(set) var isSwitching = false
    /// 会话当前生成配置(切换 preset 时按契约要求同请求回带)。
    private var generationConfig: Components.Schemas.GenerationConfigRequest?

    init(
        client: BlackBoxClient,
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
            generationConfig = conversation.generationConfig
            phase = .loaded
        } catch APIError.unauthenticated {
            onSessionExpired()
        } catch {
            phase = .failed
        }
    }

    /// 切换本会话模型(PATCH 回带当前 generation_config)。成功返回 true(由 UI 收弹层)。
    @discardableResult
    func select(_ preset: Components.Schemas.ModelPresetResponse) async -> Bool {
        // 点当前项 = 直接收起,不发请求。
        guard preset.id != currentPresetId else { return true }
        guard !isSwitching else { return false }
        guard let generationConfig else {
            // 会话详情缺失(理论上 load 成功必有),按失败处理。
            onToast(BBToastMessage("没切换成功,稍后再试", isError: true))
            return false
        }
        isSwitching = true
        defer { isSwitching = false }
        do {
            let updated = try await client.updateConversationModel(
                id: conversationId,
                modelPresetId: preset.id,
                generationConfig: generationConfig
            )
            currentPresetId = updated.modelPresetId
            currentPresetName = updated.presetName
            self.generationConfig = updated.generationConfig
            onToast(BBToastMessage("已切换到 \(preset.name)"))
            return true
        } catch APIError.unauthenticated {
            onSessionExpired()
            return false
        } catch {
            onToast(BBToastMessage("没切换成功,稍后再试", isError: true))
            return false
        }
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

/// 弹层列表(纯视图):选中回调带上条目;`isInteractionDisabled` 切换中禁用整列表。
struct ModelPresetList: View {
    let items: [ModelPresetItem]
    var isInteractionDisabled = false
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
                            if item.isCurrent {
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
                ModelPresetList(
                    items: store.presets.map { ModelPresetItem($0, currentPresetId: store.currentPresetId) },
                    isInteractionDisabled: store.isSwitching
                ) { item in
                    guard let preset = store.presets.first(where: { $0.id == item.id }) else { return }
                    Task {
                        if await store.select(preset) { dismiss() }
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
