import SwiftUI
import Networking
import DesignSystem

/// A4 第 3 层:模板详情页(编辑器本体)。
/// 块列表(title + role + enabled 开关 + 内容摘要);块操作:编辑 / 新建 /
/// 删除(二次确认)/ 开关即时生效 / 排序("排序"进 edit 模式拖拽,全量提交)。
/// 默认模板只读:顶部横幅说明 + "复制一份再改"出口(契约 §12,动块 403)。
/// "预览"按钮 → render-preview 渲染全文(只读弹层)。
struct PromptTemplateDetailView: View {
    @State var store: PromptTemplateDetailStore

    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var editMode: EditMode = .inactive
    @State private var blockEditTarget: BlockEditTarget?
    @State private var deleteBlockTarget: PromptBlockSummary?
    @State private var showPreview = false
    @State private var isDuplicating = false

    /// 块编辑 sheet 的目标:新建 / 编辑既有块。
    private enum BlockEditTarget: Identifiable {
        case new
        case edit(PromptBlockSummary)

        var id: String {
            switch self {
            case .new: "new"
            case let .edit(block): block.id
            }
        }

        var block: PromptBlockSummary? {
            if case let .edit(block) = self { return block }
            return nil
        }
    }

    var body: some View {
        content
            .bbPaperBackdrop()
            .navigationTitle(store.template?.name ?? "模板")
            .navigationBarTitleDisplayMode(.inline)
            // 三级页:隐藏底部 Tab 栏。
            .toolbar(.hidden, for: .tabBar)
            .toolbar { toolbarContent }
            .task { await store.load() }
            .sheet(item: $blockEditTarget) { target in
                PromptBlockEditSheet(
                    editing: target.block,
                    variableGroups: store.variableGroups,
                    variablesFailed: store.variablesFailed,
                    onRetryVariables: { Task { await store.retryVariables() } }
                ) { title, role, content in
                    await store.saveBlock(editing: target.block, title: title, role: role, content: content)
                }
                .task { await store.loadVariablesIfNeeded() }
            }
            .sheet(isPresented: $showPreview) {
                RenderedPromptPreviewSheet(store: store)
            }
            .alert("删除块?", isPresented: Binding(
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
                Text("「\(deleteBlockTarget?.title ?? "")」会从模板里移除,使用此模板的对话立即不再包含这段内容。")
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
                    .listRowSeparator(.hidden)
            }
            .listStyle(.plain)
            .scrollContentBackground(.hidden)
            .scrollDisabled(true)
            .accessibilityHidden(true)
        case .failed:
            VStack {
                Spacer()
                Button {
                    Task { await store.load() }
                } label: {
                    Label("没加载出来,点这里重试", systemImage: "arrow.clockwise")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                }
                Spacer()
            }
            .frame(maxWidth: .infinity)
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
                        Text("想调整人格,复制一份副本再改,伙伴那边切换过去即可。")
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
                                Text("复制一份再改")
                            }
                            .font(.bbCaption.weight(.medium))
                            .foregroundStyle(Color.bbAccent)
                        }
                        .buttonStyle(.plain)
                        .disabled(isDuplicating)
                    }
                    .padding(.vertical, 4)
                }
            }

            Section {
                if store.blocks.isEmpty {
                    Text("还没有块;点右上角 + 新建")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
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
                Text("块 · 按顺序渲染")
            } footer: {
                if let template = store.template, template.boundCharacterCount > 0 {
                    Text("\(template.boundCharacterCount) 个伙伴在用此模板")
                        .font(.bbCaption)
                        .monospacedDigit()
                        .foregroundStyle(Color.bbSubtext)
                }
            }
        }
        .listStyle(.insetGrouped)
        .listRowSeparatorTint(Color.bbSeparator)
        .scrollContentBackground(.hidden)
        .environment(\.editMode, $editMode)
        .refreshable {
            guard editMode == .inactive else { return }
            await store.load()
        }
    }

    /// 块行:开关(即时生效)+ 标题/角色 + 内容摘要;点文字区进编辑。
    private func blockRow(_ block: PromptBlockSummary) -> some View {
        HStack(alignment: .top, spacing: 10) {
            if editMode == .inactive, !(store.isReadOnly || store.isMutating) {
                Toggle("", isOn: Binding(
                    get: { block.enabled },
                    set: { enabled in Task { await store.setEnabled(block, enabled) } }
                ))
                .labelsHidden()
                .disabled(store.isMutating)
                .tint(Color.bbAccent)
                .accessibilityLabel("启用块「\(block.title)」")
            } else if !block.enabled {
                // 只读 / 排序模式下:停用状态用文字标记,不靠颜色单通道。
                Text("停用")
                    .font(.caption2)
                    .foregroundStyle(Color.bbSubtext)
                    .padding(.top, 4)
            }
            Button {
                guard !(store.isReadOnly || store.isMutating), editMode == .inactive else { return }
                blockEditTarget = .edit(block)
            } label: {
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
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .disabled((store.isReadOnly || store.isMutating) || editMode == .active)
        }
        .deleteDisabled((store.isReadOnly || store.isMutating))
        .moveDisabled((store.isReadOnly || store.isMutating))
    }

    @ToolbarContentBuilder
    private var toolbarContent: some ToolbarContent {
        ToolbarItem(placement: .topBarTrailing) {
            Button {
                showPreview = true
                Task { await store.loadPreview() }
            } label: {
                Image(systemName: "eye")
                    .foregroundStyle(Color.bbSubtext)
            }
            .accessibilityLabel("预览渲染结果")
        }
        if !(store.isReadOnly || store.isMutating) {
            ToolbarItem(placement: .topBarTrailing) {
                Button(editMode == .active ? "完成" : "排序") {
                    // 减弱动效时去掉弹簧,直接切换(设计基调 §5 硬要求)。
                    withAnimation(reduceMotion ? nil : .spring(duration: 0.25)) {
                        editMode = editMode == .active ? .inactive : .active
                    }
                }
                .foregroundStyle(Color.bbSubtext)
            }
            ToolbarItem(placement: .topBarTrailing) {
                Button {
                    blockEditTarget = .new
                } label: {
                    Image(systemName: "plus")
                        .foregroundStyle(Color.bbAccent)
                }
                .accessibilityLabel("新建块")
            }
        }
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
