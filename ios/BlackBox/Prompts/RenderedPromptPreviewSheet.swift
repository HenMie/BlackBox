import SwiftUI
import DesignSystem

/// A4 渲染预览弹层(编辑器"预览"按钮):render-preview 结果只读展示——
/// 变量已代换的块全文(停用块不参与渲染,契约 §12)+ 合计字符数 +
/// token 启发估算(仅在有可用模型上下文时给出)。
struct RenderedPromptPreviewSheet: View {
    @Bindable var store: PromptTemplateDetailStore

    var body: some View {
        NavigationStack {
            content
                .bbPaperBackdrop()
                .navigationTitle("预览渲染结果")
                .navigationBarTitleDisplayMode(.inline)
        }
        .presentationDetents([.medium, .large])
    }

    @ViewBuilder
    private var content: some View {
        switch store.previewPhase {
        case .idle, .loading:
            VStack {
                Spacer()
                ProgressView()
                Text("渲染中…")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .padding(.top, 8)
                Spacer()
            }
            .frame(maxWidth: .infinity)
        case .failed:
            VStack {
                Spacer()
                Button {
                    Task { await store.loadPreview() }
                } label: {
                    Label("没渲染出来,点这里重试", systemImage: "arrow.clockwise")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                }
                Spacer()
            }
            .frame(maxWidth: .infinity)
        case .loaded:
            if let preview = store.preview {
                List {
                    Section {
                        ForEach(preview.blocks) { block in
                            VStack(alignment: .leading, spacing: 4) {
                                HStack(spacing: 6) {
                                    Text(block.title)
                                        .font(.bbCaption.weight(.medium))
                                        .foregroundStyle(Color.bbInk)
                                    Text(PromptTemplateLogic.roleDisplayName(block.role))
                                        .font(.caption2)
                                        .foregroundStyle(Color.bbSubtext)
                                }
                                Text(block.content)
                                    .font(.bbCaption)
                                    .foregroundStyle(Color.bbSubtext)
                                    .textSelection(.enabled)
                            }
                            .padding(.vertical, 2)
                        }
                    } header: {
                        Text("启用块按顺序渲染")
                    }
                    Section {
                        LabeledContent("合计", value: "约 \(preview.totalChars) 字符")
                            .font(.bbCaption)
                        if let estimate = preview.tokenEstimate {
                            LabeledContent("token 估算", value: "\(estimate) tokens")
                                .font(.bbCaption)
                        } else {
                            Text("token 估算需要可用的模型上下文,这次没有给出")
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbSubtext)
                        }
                    }
                    .monospacedDigit()
                }
                .listStyle(.insetGrouped)
                .listRowSeparatorTint(Color.bbSeparator)
                .scrollContentBackground(.hidden)
            }
        }
    }
}
