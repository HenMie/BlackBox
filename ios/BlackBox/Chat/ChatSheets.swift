import SwiftUI
import Networking
import DesignSystem

/// P4 图片发送预览(相册选图后):看缩略 + 可配一句话,再发送。
struct ImagePreviewSheet: View {
    let image: ChatStore.PendingImage
    var onSend: (String) -> Void
    var onCancel: () -> Void

    @State private var caption = ""

    var body: some View {
        NavigationStack {
            VStack(spacing: 16) {
                if let uiImage = UIImage(data: image.data) {
                    Image(uiImage: uiImage)
                        .resizable()
                        .scaledToFit()
                        .frame(maxHeight: 360)
                        .clipShape(RoundedRectangle(cornerRadius: 16, style: .continuous))
                        .padding(.horizontal)
                }
                TextField("配一句话(可不写)", text: $caption)
                    .font(.bbMessage)
                    .padding(.horizontal, 14)
                    .padding(.vertical, 10)
                    .background(
                        Color.bbCard,
                        in: RoundedRectangle(cornerRadius: 12, style: .continuous)
                    )
                    .padding(.horizontal)
                Spacer()
            }
            .padding(.top, 16)
            .background(Color.bbBackground)
            .navigationTitle("发送图片")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("取消", action: onCancel)
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("发送") { onSend(caption) }
                        .foregroundStyle(Color.bbAccent)
                }
            }
        }
    }
}

/// 图片全屏查看(P4 接收侧):媒体端点需鉴权,走 AvatarImageStore 缓存。
struct FullscreenImageView: View {
    let image: ChatMessage.ImageRef
    var onDismiss: () -> Void

    @Environment(AvatarImageStore.self) private var avatarImages

    var body: some View {
        ZStack(alignment: .topTrailing) {
            Color.black.ignoresSafeArea()
            if let uiImage = avatarImages.image(forAvatarUrl: image.url) {
                Image(uiImage: uiImage)
                    .resizable()
                    .scaledToFit()
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                ProgressView()
                    .tint(.white)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            }
            Button(action: onDismiss) {
                Image(systemName: "xmark")
                    .font(.body.weight(.semibold))
                    .foregroundStyle(.white)
                    .frame(width: 36, height: 36)
                    .background(.black.opacity(0.4), in: Circle())
                    .padding()
            }
            .accessibilityLabel("关闭")
        }
        .onTapGesture(perform: onDismiss)
    }
}

/// 编辑并重新生成(F7):就地改我的消息,再长出新的 TA 分支。
struct EditMessageSheet: View {
    let originalText: String
    var onSubmit: (String) -> Void
    var onCancel: () -> Void

    @State private var text: String

    init(originalText: String, onSubmit: @escaping (String) -> Void, onCancel: @escaping () -> Void) {
        self.originalText = originalText
        self.onSubmit = onSubmit
        self.onCancel = onCancel
        _text = State(initialValue: originalText)
    }

    var body: some View {
        NavigationStack {
            TextEditor(text: $text)
                .font(.bbMessage)
                .padding(8)
                .scrollContentBackground(.hidden)
                .background(Color.bbBackground)
            .navigationTitle("编辑并重新生成")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("取消", action: onCancel)
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("发送") { onSubmit(text) }
                        .foregroundStyle(Color.bbAccent)
                        .disabled(text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                }
            }
        }
    }
}

/// 长按"查看设定与消耗"(P4 弹层,A4 升级为完整 prompt 查看):
/// 模型 + 消耗(SSE / 消息 metadata)+ 本次对话生效的人格模板
/// (模板名 + 块列表含启用状态 + 内容摘要 + 估算字符数,只读)。
/// prompt 区独立三态,加载失败只影响该区,模型/消耗照常。
struct MessageDetailSheet: View {
    let isMine: Bool
    let promptInspect: PromptInspectSummary?
    let tokenUsage: (prompt: Int, completion: Int)?
    /// A4:本次对话的 prompt 上下文( nil = 无伙伴上下文,不显示该区)。
    var promptContext: ConversationPromptStore? = nil

    var body: some View {
        NavigationStack {
            List {
                if let promptInspect, promptInspect.model != nil || promptInspect.provider != nil {
                    Section("模型") {
                        if let model = promptInspect.model {
                            LabeledContent("模型", value: model)
                        }
                        if let provider = promptInspect.provider {
                            LabeledContent("提供方", value: provider)
                        }
                        if let baseURL = promptInspect.baseURL {
                            LabeledContent("地址", value: baseURL)
                        }
                    }
                }
                if let tokenUsage {
                    Section("本次消耗") {
                        LabeledContent("输入", value: "\(tokenUsage.prompt) tokens")
                        LabeledContent("输出", value: "\(tokenUsage.completion) tokens")
                        LabeledContent("合计", value: "\(tokenUsage.prompt + tokenUsage.completion) tokens")
                    }
                } else if let estimate = promptInspect?.totalTokenEstimate {
                    Section("消耗") {
                        LabeledContent("prompt 估算", value: "\(estimate) tokens")
                    }
                }
                if let promptContext {
                    promptSection(promptContext)
                }
                if promptInspect == nil, tokenUsage == nil, promptContext == nil {
                    Text(isMine ? "我的消息没有生成设定;TA 的回复才有模型与消耗信息。" : "这条消息没有留下设定与消耗信息。")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                }
            }
            .navigationTitle("设定与消耗")
            .navigationBarTitleDisplayMode(.inline)
        }
        .presentationDetents([.medium, .large])
        .task { await promptContext?.loadIfNeeded() }
    }

    // MARK: - 本次对话的 Prompt(A4)

    @ViewBuilder
    private func promptSection(_ store: ConversationPromptStore) -> some View {
        Section {
            switch store.phase {
            case .idle, .loading:
                ForEach(0 ..< 3, id: \.self) { _ in
                    RoundedRectangle(cornerRadius: 6, style: .continuous)
                        .fill(Color.bbSeparator)
                        .frame(height: 15)
                }
            case .failed:
                Button {
                    Task { await store.load() }
                } label: {
                    Label("prompt 没加载出来,点这里重试", systemImage: "arrow.clockwise")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                }
                .buttonStyle(.plain)
            case .loaded:
                if store.templateName.isEmpty {
                    Text("没有找到可用的模板")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                } else {
                    ForEach(store.blocks) { block in
                        VStack(alignment: .leading, spacing: 4) {
                            HStack(spacing: 6) {
                                Text(block.title)
                                    .font(.bbCaption.weight(.medium))
                                    .foregroundStyle(block.enabled ? Color.bbInk : Color.bbSubtext)
                                if !block.enabled {
                                    Text("已停用")
                                        .font(.caption2)
                                        .foregroundStyle(Color.bbSubtext)
                                }
                                Spacer()
                            }
                            if !block.contentExcerpt.isEmpty {
                                Text(block.contentExcerpt)
                                    .font(.caption)
                                    .foregroundStyle(Color.bbSubtext)
                                    .lineLimit(2)
                            }
                        }
                        .padding(.vertical, 2)
                    }
                    if let totalChars = store.totalChars {
                        Text("合计约 \(totalChars) 字符")
                            .font(.caption)
                            .monospacedDigit()
                            .foregroundStyle(Color.bbSubtext)
                    }
                    if let estimate = store.tokenEstimate {
                        Text("prompt 估算 \(estimate) tokens")
                            .font(.caption)
                            .monospacedDigit()
                            .foregroundStyle(Color.bbSubtext)
                    }
                }
            }
        } header: {
            Text(store.templateName.isEmpty
                 ? "本次对话的 Prompt"
                 : "本次对话的 Prompt · \(store.templateName)\(store.isDefaultTemplate ? "(默认)" : "")")
        }
    }
}

/// ✦ 记忆召回明细(一期从简:SSE 只带回条数,不带内容):
/// 告诉用户 TA 这次想起几条,完整记忆在伙伴主页(波 4)。
struct MemoryRecallSheet: View {
    let count: Int

    var body: some View {
        NavigationStack {
            VStack(spacing: 16) {
                Text("✦")
                    .font(.system(size: 30))
                    .foregroundStyle(Color.bbAccent.opacity(0.6))
                Text("TA 想起了 \(count) 条记忆")
                    .font(.bbListTitle)
                    .foregroundStyle(Color.bbInk)
                Text("这些记忆来自你们之前的对话,帮助 TA 更懂你。完整记忆可以在伙伴主页查看和管理。")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .multilineTextAlignment(.center)
                    .padding(.horizontal, 32)
                Spacer()
            }
            .padding(.top, 40)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(Color.bbBackground)
            .navigationTitle("TA 的记忆")
            .navigationBarTitleDisplayMode(.inline)
        }
        .presentationDetents([.medium])
    }
}

#Preview("浅色") {
    MessageDetailSheet(
        isMine: false,
        promptInspect: PromptInspectSummary(provider: "openai", model: "gpt-5.6-terra", baseURL: nil, totalTokenEstimate: 1024),
        tokenUsage: (prompt: 980, completion: 128)
    )
    .preferredColorScheme(.light)
}

#Preview("深色") {
    MemoryRecallSheet(count: 2)
        .preferredColorScheme(.dark)
}
