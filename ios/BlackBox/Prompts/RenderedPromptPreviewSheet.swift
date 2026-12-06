import SwiftUI
import DesignSystem

/// A4 预览效果弹层（编辑器「预览」按钮）：变量代换后的段落全文（停用段落不参与）
/// + 合计字符数 + 预估消耗（仅在后端返回估算时展示）。
struct RenderedPromptPreviewSheet: View {
    @Bindable var store: PromptTemplateDetailStore
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            content
                .navigationTitle("预览效果")
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(role: .close) { dismiss() }
                            .accessibilityLabel("关闭")
                    }
                }
        }
        .tint(Color.bbAccent)
        .presentationDetents([.medium, .large])
        .presentationSizing(.form)
    }

    @ViewBuilder
    private var content: some View {
        switch store.previewPhase {
        case .idle, .loading:
            VStack {
                Spacer()
                ProgressView()
                Text("正在生成预览…")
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
                    Label("预览没生成出来，点这里重试", systemImage: "arrow.clockwise")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .frame(minHeight: 44)
                        .padding(.horizontal, 16)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                Spacer()
            }
            .frame(maxWidth: .infinity)
        case .loaded:
            if let preview = store.preview {
                List {
                    Section {
                        if preview.blocks.isEmpty {
                            Text("当前没有已启用的段落")
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbSubtext)
                        } else {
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
                        }
                    } header: {
                        Text("已启用段落 · 按顺序生效")
                    }
                    .listRowBackground(Color.bbCard)
                    .listRowSeparatorTint(Color.bbSeparator)

                    Section {
                        LabeledContent("合计", value: "约 \(preview.totalChars) 字符")
                            .font(.bbCaption)
                        if let estimate = preview.tokenEstimate {
                            LabeledContent("预估消耗", value: "\(estimate) Token")
                                .font(.bbCaption)
                        }
                    }
                    .monospacedDigit()
                    .listRowBackground(Color.bbCard)
                    .listRowSeparatorTint(Color.bbSeparator)
                }
                .listStyle(.insetGrouped)
                .scrollContentBackground(.hidden)
            }
        }
    }
}
