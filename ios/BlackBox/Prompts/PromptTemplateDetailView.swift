import SwiftUI
import Networking
import DesignSystem

/// A4 第 3 层：表达模板详情页（编辑器本体）。
/// 段落列表（标题 + 生效方式 + 启用开关 + 内容摘要）；段落操作：查看 / 编辑 / 新增 /
/// 删除（二次确认）/ 开关即时生效 / 排序（「排序」进 edit 模式拖拽，全量提交）。
/// 默认模板只读：仍支持点按段落查看全文，顶部横幅提供「复制一份再改」或「复制并应用给 TA」出口。
/// 「预览」按钮 → 预览效果（只读弹层）。
struct PromptTemplateDetailView: View {
    @State var store: PromptTemplateDetailStore

    @Environment(\.dismiss) private var dismiss
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var editMode: EditMode = .inactive
    @State private var blockEditTarget: BlockEditTarget?
    @State private var deleteBlockTarget: PromptBlockSummary?
    @State private var showPreview = false
    @State private var isDuplicating = false
    @State private var showRenameTemplate = false
    @State private var renameDraft = ""
    @State private var renameError: String?
    @State private var isRenaming = false
    @State private var showDeleteTemplateConfirm = false
    @State private var isDeletingTemplate = false

    /// 段落弹层的目标：新增 / 编辑既有段落 / 只读查看默认模板段落。
    private enum BlockEditTarget: Identifiable {
        case new
        case edit(PromptBlockSummary)
        case view(PromptBlockSummary)

        var id: String {
            switch self {
            case .new: "new"
            case let .edit(block): "edit-\(block.id)"
            case let .view(block): "view-\(block.id)"
            }
        }

        var block: PromptBlockSummary? {
            switch self {
            case .new: nil
            case let .edit(block), let .view(block): block
            }
        }

        var isReadOnly: Bool {
            if case .view = self { return true }
            return false
        }
    }

    var body: some View {
        content
            .bbPaperBackdrop()
            .navigationTitle(store.template?.name ?? "表达模板")
            .navigationBarTitleDisplayMode(.inline)
            // 三级页：隐藏底部 Tab 栏。
            .toolbar(.hidden, for: .tabBar)
            .toolbar { toolbarContent }
            .task { await store.load() }
            .sheet(item: $blockEditTarget) { target in
                PromptBlockEditSheet(
                    editing: target.block,
                    variableGroups: store.variableGroups,
                    variablesFailed: store.variablesFailed,
                    isReadOnly: target.isReadOnly,
                    onRetryVariables: { Task { await store.retryVariables() } }
                ) { title, role, content in
                    await store.saveBlock(editing: target.block, title: title, role: role, content: content)
                }
                .task {
                    if !target.isReadOnly {
                        await store.loadVariablesIfNeeded()
                    }
                }
            }
            .sheet(isPresented: $showPreview) {
                RenderedPromptPreviewSheet(store: store)
            }
            .sheet(isPresented: $showRenameTemplate) {
                renameTemplateSheet
            }
            .alert("删除这个模板？", isPresented: $showDeleteTemplateConfirm) {
                Button("删除", role: .destructive) {
                    Task {
                        isDeletingTemplate = true
                        let deleted = await store.deleteTemplate()
                        isDeletingTemplate = false
                        if deleted { dismiss() }
                    }
                }
                Button("取消", role: .cancel) {}
            } message: {
                Text("删除「\(store.template?.name ?? "")」后无法恢复；若仍有伙伴绑定此模板，请先切换它们的表达风格。")
            }
            .alert("删除段落？", isPresented: Binding(
                get: { deleteBlockTarget != nil },
                set: { if !$0 { deleteBlockTarget = nil } }
            )) {
                Button("删除", role: .destructive) {
                    if let deleteBlockTarget {
                        Task { await store.delete(deleteBlockTarget) }
                    }
                    deleteBlockTarget = nil
                }
                Button("取消", role: .cancel) { deleteBlockTarget = nil }
            } message: {
                Text("「\(deleteBlockTarget?.title ?? "")」会从模板里移除，使用此模板的伙伴将不再包含这段内容。")
            }
            .bbToast(Binding(
                get: { store.toast },
                set: { store.toast = $0 }
            ))
    }

    @ViewBuilder
    private var content: some View {
        switch store.phase {
        case .loading:
            List(0 ..< 4, id: \.self) { _ in
                RoundedRectangle(cornerRadius: 6, style: .continuous)
                    .fill(Color.bbSeparator)
                    .frame(height: 18)
                    .listRowBackground(Color.clear)
                    .listRowSeparator(.hidden)
            }
            .listStyle(.plain)
            .scrollContentBackground(.hidden)
            .scrollDisabled(true)
            .bbReadableWidth(760)
            .accessibilityElement(children: .ignore)
            .accessibilityLabel("正在加载模板详情")
        case .failed:
            VStack {
                Spacer()
                Button {
                    Task { await store.load() }
                } label: {
                    Label("没加载出来，点这里重试", systemImage: "arrow.clockwise")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .frame(minHeight: 44)
                        .padding(.horizontal, 16)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                Spacer()
            }
            .bbReadableWidth(760)
        case .loaded:
            blockList
        }
    }

    private var blockList: some View {
        List {
            if store.isReadOnly {
                Section {
                    VStack(alignment: .leading, spacing: 8) {
                        Label("默认模板不可修改", systemImage: "lock")
                            .font(.bbCaption.weight(.medium))
                            .foregroundStyle(Color.bbSubtext)
                        Text(readOnlyBannerMessage)
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                        Button {
                            Task {
                                isDuplicating = true
                                defer { isDuplicating = false }
                                await store.duplicateAndSwitch()
                            }
                        } label: {
                            HStack(spacing: 6) {
                                if isDuplicating { ProgressView().controlSize(.mini) }
                                Text(duplicateButtonTitle)
                            }
                            .font(.bbCaption.weight(.medium))
                            .foregroundStyle(isDuplicating ? Color.bbSubtext : Color.bbAccent)
                            .frame(minHeight: 44, alignment: .leading)
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .disabled(isDuplicating)
                    }
                    .padding(.vertical, 4)
                }
                .listRowBackground(Color.bbCard)
                .listRowSeparatorTint(Color.bbSeparator)
            }

            Section {
                if store.blocks.isEmpty {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("还没有段落")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                        if !store.isReadOnly {
                            Button {
                                blockEditTarget = .new
                            } label: {
                                Label("新增段落", systemImage: "plus")
                                    .font(.bbCaption.weight(.medium))
                                    .foregroundStyle(Color.bbAccent)
                                    .frame(minHeight: 44, alignment: .leading)
                                    .contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)
                            .disabled(store.isMutating)
                        }
                    }
                    .padding(.vertical, 4)
                }
                ForEach(store.blocks) { block in
                    blockRow(block)
                }
                .onMove { source, destination in
                    guard !(store.isReadOnly || store.isMutating) else { return }
                    Task { await store.moveBlocks(from: source, to: destination) }
                }
                .onDelete { indexSet in
                    guard !(store.isReadOnly || store.isMutating) else { return }
                    if let index = indexSet.first {
                        deleteBlockTarget = store.blocks[index]
                    }
                }
            } header: {
                Text("段落 · 按顺序生效")
            } footer: {
                if let template = store.template, template.boundCharacterCount > 0 {
                    Text("\(template.boundCharacterCount) 个伙伴在用此模板")
                        .font(.bbCaption)
                        .monospacedDigit()
                        .foregroundStyle(Color.bbSubtext)
                }
            }
            .listRowBackground(Color.bbCard)
            .listRowSeparatorTint(Color.bbSeparator)
        }
        .listStyle(.insetGrouped)
        .scrollContentBackground(.hidden)
        .bbReadableWidth(760)
        .environment(\.editMode, $editMode)
        .refreshable {
            guard editMode == .inactive else { return }
            await store.load()
        }
    }

    private var readOnlyBannerMessage: String {
        if store.canApplyToCharacter {
            if let name = store.characterName, !name.isEmpty {
                return "想调整\(name)的表达风格，可一键复制并直接应用；也可以点按下方段落查看全文。"
            }
            return "想调整表达风格，可一键复制并直接应用；也可以点按下方段落查看全文。"
        }
        return "想调整表达风格，可以先复制一份副本再修改；点按下方段落可查看全文。"
    }

    private var duplicateButtonTitle: String {
        if store.canApplyToCharacter {
            if let name = store.characterName, !name.isEmpty {
                return "复制并应用给 \(name)"
            }
            return "复制并应用"
        }
        return "复制一份再改"
    }

    /// 段落行：开关（即时生效）+ 标题 / 生效方式 + 内容摘要；
    /// 编辑态点按进编辑器，默认只读模板点按以只读方式查看全文。
    private func blockRow(_ block: PromptBlockSummary) -> some View {
        HStack(alignment: .top, spacing: 10) {
            if editMode == .inactive, !store.isReadOnly {
                Toggle("", isOn: Binding(
                    get: { block.enabled },
                    set: { enabled in Task { await store.setEnabled(block, enabled) } }
                ))
                .labelsHidden()
                .disabled(store.isMutating)
                .tint(Color.bbAccent)
                .accessibilityLabel("启用段落「\(block.title)」")
            } else if !block.enabled {
                // 只读 / 排序模式下：停用状态用文字标记，不靠颜色单通道。
                Text("停用")
                    .font(.caption2)
                    .foregroundStyle(Color.bbSubtext)
                    .padding(.top, 4)
            }
            Button {
                guard !store.isMutating, editMode == .inactive else { return }
                blockEditTarget = store.isReadOnly ? .view(block) : .edit(block)
            } label: {
                HStack(spacing: 8) {
                    VStack(alignment: .leading, spacing: 4) {
                        HStack(spacing: 6) {
                            Text(block.title)
                                .font(.bbListTitle)
                                .foregroundStyle(block.enabled ? Color.bbInk : Color.bbSubtext)
                            Text(PromptTemplateLogic.roleDisplayName(block.role))
                                .font(.caption2)
                                .foregroundStyle(Color.bbSubtext)
                        }
                        if !block.contentExcerpt.isEmpty {
                            Text(block.contentExcerpt)
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbSubtext)
                                .lineLimit(2)
                                .multilineTextAlignment(.leading)
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    if editMode == .inactive {
                        Image(systemName: "chevron.right")
                            .font(.caption)
                            .foregroundStyle(Color.bbSubtext)
                            .accessibilityHidden(true)
                    }
                }
                .frame(minHeight: 44)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .disabled(store.isMutating || editMode == .active)
        }
        .deleteDisabled(store.isReadOnly || store.isMutating)
        .moveDisabled(store.isReadOnly || store.isMutating)
    }

    @ToolbarContentBuilder
    private var toolbarContent: some ToolbarContent {
        ToolbarItemGroup(placement: .topBarTrailing) {
            Button {
                showPreview = true
                Task { await store.loadPreview() }
            } label: {
                Image(systemName: "eye")
            }
            .accessibilityLabel("预览效果")

            if !store.isReadOnly {
                Button(editMode == .active ? "完成" : "排序") {
                    // 减弱动效时去掉弹簧，直接切换（设计基调 §5 硬要求）。
                    withAnimation(reduceMotion ? nil : .spring(duration: 0.25)) {
                        editMode = editMode == .active ? .inactive : .active
                    }
                }
                .disabled(store.isMutating)

                Button {
                    blockEditTarget = .new
                } label: {
                    Image(systemName: "plus")
                }
                .accessibilityLabel("新增段落")
                .disabled(store.isMutating)
                .keyboardShortcut("n", modifiers: .command)

                Menu {
                    Button {
                        renameDraft = store.template?.name ?? ""
                        renameError = nil
                        showRenameTemplate = true
                    } label: {
                        Label("重命名模板", systemImage: "pencil")
                    }
                    Button(role: .destructive) {
                        showDeleteTemplateConfirm = true
                    } label: {
                        Label("删除模板", systemImage: "trash")
                    }
                } label: {
                    if isDeletingTemplate {
                        ProgressView().controlSize(.small)
                    } else {
                        Image(systemName: "ellipsis.circle")
                    }
                }
                .accessibilityLabel("更多模板操作")
                .disabled(store.isMutating || isDeletingTemplate)
            }
        }
    }

    private var renameTemplateSheet: some View {
        let trimmed = renameDraft.trimmingCharacters(in: .whitespacesAndNewlines)
        let unchanged = trimmed == (store.template?.name ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        return NavigationStack {
            VStack(alignment: .leading, spacing: 16) {
                TextField("模板名称", text: $renameDraft)
                    .submitLabel(.done)
                    .disabled(isRenaming)
                    .font(.bbMessage)
                    .foregroundStyle(Color.bbInk)
                    .padding(.horizontal, 14)
                    .padding(.vertical, 12)
                    .frame(minHeight: 48)
                    .bbCardSurface(cornerRadius: 12)

                if let renameError {
                    BBInlineError(renameError)
                }

                Spacer()
            }
            .padding(20)
            .navigationTitle("重命名模板")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) { showRenameTemplate = false }
                        .disabled(isRenaming)
                        .accessibilityLabel("取消")
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        Task {
                            isRenaming = true
                            renameError = await store.renameTemplate(to: trimmed)
                            isRenaming = false
                            if renameError == nil {
                                showRenameTemplate = false
                            }
                        }
                    } label: {
                        if isRenaming {
                            ProgressView().controlSize(.small)
                        } else {
                            Text("保存").fontWeight(.semibold)
                        }
                    }
                    .disabled(trimmed.isEmpty || unchanged || isRenaming)
                }
            }
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .presentationDetents([.height(240), .medium])
        .interactiveDismissDisabled(isRenaming)
    }
}

#Preview("浅色") {
    NavigationStack {
        PromptTemplateDetailView(store: PromptTemplateDetailStore(
            templateId: "b3f6c8d2-0000-4000-8000-000000000010",
            client: AppState().client,
            onSessionExpired: {}
        ))
    }
    .preferredColorScheme(.light)
}

#Preview("深色") {
    NavigationStack {
        PromptTemplateDetailView(store: PromptTemplateDetailStore(
            templateId: "b3f6c8d2-0000-4000-8000-000000000010",
            client: AppState().client,
            onSessionExpired: {}
        ))
    }
    .preferredColorScheme(.dark)
}
