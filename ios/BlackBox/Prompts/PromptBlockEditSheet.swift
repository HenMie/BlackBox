import SwiftUI
import DesignSystem

/// A4 块编辑 sheet(新建 / 编辑):标题 + role(系统/用户/助手)+
/// 多行内容编辑器 + "插入变量"(变量目录按 namespace 分组,点按插入
/// `{{namespace.key}}` 占位,追加到内容末尾;目录失败不阻塞编辑)。
struct PromptBlockEditSheet: View {
    let editing: PromptBlockSummary?
    let variableGroups: [PromptVariableGroup]
    let variablesFailed: Bool
    var onRetryVariables: () -> Void
    /// 保存(返回是否成功;失败由 store toast,sheet 不关)。
    var onSave: (_ title: String, _ role: String, _ content: String) async -> Bool

    @Environment(\.dismiss) private var dismiss
    @State private var title: String
    @State private var role: String
    @State private var content: String
    @State private var isSaving = false
    @State private var showVariables = false

    private static let roles = ["system", "user", "assistant"]

    init(
        editing: PromptBlockSummary?,
        variableGroups: [PromptVariableGroup],
        variablesFailed: Bool,
        onRetryVariables: @escaping () -> Void,
        onSave: @escaping (_ title: String, _ role: String, _ content: String) async -> Bool
    ) {
        self.editing = editing
        self.variableGroups = variableGroups
        self.variablesFailed = variablesFailed
        self.onRetryVariables = onRetryVariables
        self.onSave = onSave
        _title = State(initialValue: editing?.title ?? "")
        _role = State(initialValue: editing?.role ?? "system")
        _content = State(initialValue: editing?.content ?? "")
    }

    private var isValid: Bool {
        !title.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
            && !content.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    TextField("块标题", text: $title)
                        .bbAuthField()
                        .overlay {
                            // 暖白输入卡在纸面上的发丝线,与卡片同一笔法。
                            RoundedRectangle(cornerRadius: 12, style: .continuous)
                                .stroke(Color.bbSeparator, lineWidth: 0.5)
                        }

                    Picker("角色", selection: $role) {
                        ForEach(Self.roles, id: \.self) { role in
                            Text(PromptTemplateLogic.roleDisplayName(role)).tag(role)
                        }
                    }
                    .pickerStyle(.segmented)

                    VStack(alignment: .leading, spacing: 6) {
                        Text("内容")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                        TextEditor(text: $content)
                            .font(.bbMessage)
                            .frame(minHeight: 180)
                            .padding(8)
                            .scrollContentBackground(.hidden)
                            .background(
                                Color.bbCard,
                                in: RoundedRectangle(cornerRadius: 12, style: .continuous)
                            )
                            .overlay {
                                // 暖白输入卡在纸面上的发丝线,与卡片同一笔法。
                                RoundedRectangle(cornerRadius: 12, style: .continuous)
                                    .stroke(Color.bbSeparator, lineWidth: 0.5)
                            }
                    }

                    variablesSection
                }
                .padding(.horizontal, 24)
                .padding(.top, 16)
                .padding(.bottom, 32)
            }
            .bbPaperBackdrop()
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle(editing == nil ? "新建块" : "编辑块")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("取消") { dismiss() }
                        .foregroundStyle(Color.bbSubtext)
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button(editing == nil ? "添加" : "保存") {
                        Task {
                            isSaving = true
                            defer { isSaving = false }
                            let saved = await onSave(
                                title.trimmingCharacters(in: .whitespacesAndNewlines),
                                role,
                                content
                            )
                            if saved { dismiss() }
                        }
                    }
                    .foregroundStyle(Color.bbAccent)
                    .disabled(!isValid || isSaving)
                }
            }
        }
        .interactiveDismissDisabled(isSaving)
    }

    // MARK: - 插入变量

    private var variablesSection: some View {
        VStack(alignment: .leading, spacing: 8) {
            Button {
                showVariables.toggle()
            } label: {
                HStack(spacing: 6) {
                    Image(systemName: showVariables ? "chevron.down" : "chevron.right")
                        .font(.caption)
                    Text("插入变量")
                        .font(.bbCaption.weight(.medium))
                }
                .foregroundStyle(Color.bbAccent)
            }
            .buttonStyle(.plain)

            if showVariables {
                if variablesFailed {
                    Button(action: onRetryVariables) {
                        Label("变量目录没加载出来,点这里重试", systemImage: "arrow.clockwise")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                    }
                    .buttonStyle(.plain)
                } else if variableGroups.isEmpty {
                    HStack(spacing: 6) {
                        ProgressView().controlSize(.mini)
                        Text("加载变量目录…")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                    }
                } else {
                    ForEach(variableGroups) { group in
                        VStack(alignment: .leading, spacing: 6) {
                            Text(group.namespace)
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbSubtext)
                            FlowLayout(spacing: 6) {
                                ForEach(group.keys, id: \.self) { key in
                                    Button {
                                        insertVariable(key)
                                    } label: {
                                        Text(key)
                                            .font(.caption.monospaced())
                                            .foregroundStyle(Color.bbInk)
                                            .padding(.horizontal, 8)
                                            .padding(.vertical, 5)
                                            .background(
                                                Color.bbCard,
                                                in: RoundedRectangle(cornerRadius: 8, style: .continuous)
                                            )
                                            .overlay {
                                                // 变量 chip 同为暖白表面,勾发丝线托边。
                                                RoundedRectangle(cornerRadius: 8, style: .continuous)
                                                    .stroke(Color.bbSeparator, lineWidth: 0.5)
                                            }
                                    }
                                    .buttonStyle(.plain)
                                    .accessibilityLabel("插入变量 \(key)")
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    private func insertVariable(_ fullKey: String) {
        let placeholder = PromptTemplateLogic.variablePlaceholder(fullKey: fullKey)
        if content.isEmpty || content.hasSuffix("\n") || content.hasSuffix(" ") {
            content += placeholder
        } else {
            content += " " + placeholder
        }
    }
}

/// 变量 chip 的简单流式布局(iOS 26 Layout 协议,自动折行)。
private struct FlowLayout: Layout {
    var spacing: CGFloat = 6

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let width = proposal.width ?? 0
        var height: CGFloat = 0
        var rowWidth: CGFloat = 0
        var rowHeight: CGFloat = 0
        for subview in subviews {
            let size = subview.sizeThatFits(.unspecified)
            if rowWidth + size.width > width, rowWidth > 0 {
                height += rowHeight + spacing
                rowWidth = 0
                rowHeight = 0
            }
            rowWidth += size.width + (rowWidth > 0 ? spacing : 0)
            rowHeight = max(rowHeight, size.height)
        }
        height += rowHeight
        return CGSize(width: width, height: height)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        var x = bounds.minX
        var y = bounds.minY
        var rowHeight: CGFloat = 0
        for subview in subviews {
            let size = subview.sizeThatFits(.unspecified)
            if x + size.width > bounds.maxX, x > bounds.minX {
                x = bounds.minX
                y += rowHeight + spacing
                rowHeight = 0
            }
            subview.place(at: CGPoint(x: x, y: y), proposal: ProposedViewSize(size))
            x += size.width + spacing
            rowHeight = max(rowHeight, size.height)
        }
    }
}

#Preview("浅色") {
    PromptBlockEditSheet(
        editing: nil,
        variableGroups: [
            PromptVariableGroup(namespace: "character", keys: ["character.name", "character.persona"]),
            PromptVariableGroup(namespace: "user", keys: ["user.username"]),
        ],
        variablesFailed: false,
        onRetryVariables: {}
    ) { _, _, _ in true }
    .preferredColorScheme(.light)
}

#Preview("深色 · 编辑") {
    PromptBlockEditSheet(
        editing: PromptBlockSummary(
            id: "b1",
            title: "人格基调",
            content: "你是{{character.name}},一个温暖的人。",
            role: "system"
        ),
        variableGroups: [],
        variablesFailed: true,
        onRetryVariables: {}
    ) { _, _, _ in true }
    .preferredColorScheme(.dark)
}
