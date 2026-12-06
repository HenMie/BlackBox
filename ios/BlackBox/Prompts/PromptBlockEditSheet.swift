import SwiftUI
import DesignSystem

/// A4 段落编辑 / 只读查看弹层（新建 / 编辑 / 默认模板只读查看）：
/// 标题 + 生效方式（背景设定 / 模拟我说 / 模拟 TA 说）+
/// 多行内容编辑器 + 「插入变量」（变量目录按中文分组展示，点按插入真实 `{{namespace.key}}` 占位符）。
struct PromptBlockEditSheet: View {
    let editing: PromptBlockSummary?
    let variableGroups: [PromptVariableGroup]
    let variablesFailed: Bool
    let isReadOnly: Bool
    var onRetryVariables: () -> Void
    /// 保存（返回是否成功；失败由本页行内提示，弹层不关）。
    var onSave: (_ title: String, _ role: String, _ content: String) async -> Bool

    private enum Field: Hashable {
        case title
        case content
    }

    @Environment(\.dismiss) private var dismiss
    @State private var title: String
    @State private var role: String
    @State private var content: String
    @State private var isSaving = false
    @State private var saveError: String?
    @State private var confirmingDiscard = false
    @State private var showVariables = false
    @State private var savedFeedbackCount = 0
    @FocusState private var focusedField: Field?

    private static let roles = ["system", "user", "assistant"]

    init(
        editing: PromptBlockSummary?,
        variableGroups: [PromptVariableGroup],
        variablesFailed: Bool,
        isReadOnly: Bool = false,
        onRetryVariables: @escaping () -> Void,
        onSave: @escaping (_ title: String, _ role: String, _ content: String) async -> Bool
    ) {
        self.editing = editing
        self.variableGroups = variableGroups
        self.variablesFailed = variablesFailed
        self.isReadOnly = isReadOnly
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

    private var hasChanges: Bool {
        guard !isReadOnly else { return false }
        return title != (editing?.title ?? "")
            || role != (editing?.role ?? "system")
            || content != (editing?.content ?? "")
    }

    private var canSave: Bool {
        !isReadOnly && isValid && !isSaving
    }

    private var navigationTitleText: String {
        if isReadOnly { return "查看段落" }
        return editing == nil ? "新建段落" : "编辑段落"
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    if isReadOnly {
                        readOnlyContent
                    } else {
                        editableContent
                    }
                }
                .padding(.horizontal, 24)
                .padding(.top, 16)
                .padding(.bottom, 32)
                .bbReadableWidth(640)
            }
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle(navigationTitleText)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) {
                        if hasChanges {
                            confirmingDiscard = true
                        } else {
                            dismiss()
                        }
                    }
                    .accessibilityLabel(isReadOnly ? "关闭" : "取消")
                    .disabled(isSaving)
                }
                if !isReadOnly {
                    ToolbarItem(placement: .topBarTrailing) {
                        Button {
                            Task { await submit() }
                        } label: {
                            if isSaving {
                                ProgressView()
                                    .accessibilityLabel("正在保存")
                            } else {
                                Text(editing == nil ? "添加" : "保存").fontWeight(.semibold)
                            }
                        }
                        .foregroundStyle(canSave ? Color.bbAccent : Color.bbSubtext)
                        .disabled(!canSave)
                        .keyboardShortcut("s", modifiers: .command)
                    }
                }
            }
            .confirmationDialog("放弃未保存的修改？", isPresented: $confirmingDiscard, titleVisibility: .visible) {
                Button("放弃修改", role: .destructive) { dismiss() }
                Button("继续编辑", role: .cancel) {}
            }
            .sensoryFeedback(.success, trigger: savedFeedbackCount)
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .interactiveDismissDisabled(hasChanges || isSaving)
    }

    private var readOnlyContent: some View {
        VStack(alignment: .leading, spacing: 14) {
            VStack(alignment: .leading, spacing: 6) {
                Text(title)
                    .font(.headline)
                    .foregroundStyle(Color.bbInk)
                HStack(spacing: 8) {
                    Text("生效方式：\(PromptTemplateLogic.roleDisplayName(role))")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                    if editing?.enabled == false {
                        Text("已停用")
                            .font(.caption2)
                            .foregroundStyle(Color.bbSubtext)
                            .padding(.horizontal, 6)
                            .padding(.vertical, 2)
                            .background(Color.bbCard, in: Capsule())
                            .overlay {
                                Capsule().strokeBorder(Color.bbSeparator, lineWidth: 0.5)
                            }
                    }
                }
            }

            VStack(alignment: .leading, spacing: 6) {
                Text("段落内容")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                Text(content.isEmpty ? "（无内容）" : content)
                    .bbMessageTextStyle()
                    .foregroundStyle(content.isEmpty ? Color.bbSubtext : Color.bbInk)
                    .textSelection(.enabled)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(14)
                    .bbCardSurface(cornerRadius: 12)
            }
        }
    }

    @ViewBuilder
    private var editableContent: some View {
        TextField("段落标题", text: $title)
            .focused($focusedField, equals: .title)
            .submitLabel(.next)
            .onSubmit { focusedField = .content }
            .disabled(isSaving)
            .bbAuthField()
            .onChange(of: title) { _, _ in saveError = nil }

        VStack(alignment: .leading, spacing: 6) {
            Text("生效方式")
                .font(.bbCaption)
                .foregroundStyle(Color.bbSubtext)
            Picker("生效方式", selection: $role) {
                ForEach(Self.roles, id: \.self) { role in
                    Text(PromptTemplateLogic.roleDisplayName(role)).tag(role)
                }
            }
            .pickerStyle(.segmented)
            .disabled(isSaving)
        }

        VStack(alignment: .leading, spacing: 6) {
            Text("段落内容")
                .font(.bbCaption)
                .foregroundStyle(Color.bbSubtext)
            TextEditor(text: $content)
                .font(.bbMessage)
                .accessibilityLabel("段落内容")
                .focused($focusedField, equals: .content)
                .disabled(isSaving)
                .frame(minHeight: 180)
                .padding(8)
                .scrollContentBackground(.hidden)
                .bbCardSurface(cornerRadius: 12)
                .overlay(alignment: .topLeading) {
                    if content.isEmpty {
                        Text("写下这一段的设定或示例，也可以点下方「插入变量」引用动态信息…")
                            .font(.bbMessage)
                            .foregroundStyle(Color.bbSubtext)
                            .padding(.horizontal, 13)
                            .padding(.vertical, 16)
                            .allowsHitTesting(false)
                            .accessibilityHidden(true)
                    }
                }
                .onChange(of: content) { _, _ in saveError = nil }
        }

        if let saveError {
            BBInlineError(saveError)
        }

        variablesSection
    }

    private func submit() async {
        guard canSave else { return }
        focusedField = nil
        isSaving = true
        saveError = nil
        defer { isSaving = false }
        let saved = await onSave(
            title.trimmingCharacters(in: .whitespacesAndNewlines),
            role,
            content
        )
        if saved {
            savedFeedbackCount += 1
            dismiss()
        } else {
            saveError = "没保存成功，请稍后再试"
        }
    }

    // MARK: - 插入变量

    private var variablesSection: some View {
        DisclosureGroup(isExpanded: $showVariables) {
            VStack(alignment: .leading, spacing: 10) {
                if variablesFailed {
                    Button(action: onRetryVariables) {
                        Label("变量目录没加载出来，点这里重试", systemImage: "arrow.clockwise")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                            .frame(minHeight: 44, alignment: .leading)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                } else if variableGroups.isEmpty {
                    HStack(spacing: 6) {
                        ProgressView().controlSize(.mini)
                        Text("正在加载变量…")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                    }
                    .padding(.vertical, 6)
                } else {
                    ForEach(variableGroups) { group in
                        VStack(alignment: .leading, spacing: 6) {
                            Text(PromptTemplateLogic.namespaceDisplayName(group.namespace))
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbSubtext)
                            FlowLayout(spacing: 8) {
                                ForEach(group.keys, id: \.self) { key in
                                    let displayName = PromptTemplateLogic.variableDisplayName(key)
                                    Button {
                                        insertVariable(key)
                                    } label: {
                                        Text(displayName)
                                            .font(.bbCaption)
                                            .foregroundStyle(Color.bbInk)
                                            .padding(.horizontal, 12)
                                            .padding(.vertical, 10)
                                            .frame(minHeight: 44)
                                            .bbCardSurface(cornerRadius: 10)
                                    }
                                    .buttonStyle(.plain)
                                    .accessibilityLabel("插入变量 \(displayName)")
                                }
                            }
                        }
                    }
                }
            }
            .padding(.top, 8)
        } label: {
            Text("插入变量")
                .font(.bbCaption.weight(.medium))
                .foregroundStyle(Color.bbAccent)
                .frame(minHeight: 44, alignment: .leading)
        }
        .tint(Color.bbAccent)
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

/// 变量 chip 的简单流式布局(iOS 26 Layout 协议,自动折行并限制单项不溢出右边界)。
private struct FlowLayout: Layout {
    var spacing: CGFloat = 8

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let maxWidth = proposal.width ?? .infinity
        let childProposal = ProposedViewSize(width: maxWidth.isFinite ? maxWidth : nil, height: nil)
        var height: CGFloat = 0
        var rowWidth: CGFloat = 0
        var rowHeight: CGFloat = 0
        var widestRow: CGFloat = 0
        for subview in subviews {
            let size = subview.sizeThatFits(childProposal)
            let itemWidth = min(size.width, maxWidth)
            let neededWidth = rowWidth > 0 ? rowWidth + spacing + itemWidth : itemWidth
            if neededWidth > maxWidth, rowWidth > 0 {
                height += rowHeight + spacing
                widestRow = max(widestRow, rowWidth)
                rowWidth = itemWidth
                rowHeight = size.height
            } else {
                rowWidth = neededWidth
                rowHeight = max(rowHeight, size.height)
            }
        }
        height += rowHeight
        widestRow = max(widestRow, rowWidth)
        return CGSize(width: maxWidth.isFinite ? maxWidth : widestRow, height: height)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        let childProposal = ProposedViewSize(width: bounds.width, height: nil)
        var x = bounds.minX
        var y = bounds.minY
        var rowHeight: CGFloat = 0
        for subview in subviews {
            let size = subview.sizeThatFits(childProposal)
            let itemWidth = min(size.width, bounds.width)
            if x + itemWidth > bounds.maxX, x > bounds.minX {
                x = bounds.minX
                y += rowHeight + spacing
                rowHeight = 0
            }
            subview.place(
                at: CGPoint(x: x, y: y),
                proposal: ProposedViewSize(width: itemWidth, height: size.height)
            )
            x += itemWidth + spacing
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
            title: "表达基调",
            content: "你是{{character.name}}，一个温暖的人。",
            role: "system"
        ),
        variableGroups: [],
        variablesFailed: true,
        onRetryVariables: {}
    ) { _, _, _ in true }
    .preferredColorScheme(.dark)
}
