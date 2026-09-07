import SwiftUI
import Networking
import DesignSystem

/// A4 第 3 层:模板列表页(入口 = 我的 → 人格模板;切换器内"管理模板"也到这里)。
/// scope 分段(聊天/日记/动态,默认聊天);行 = 名字 + 默认标记 + 绑定伙伴数。
/// 契约说明:list 响应不含块数,块数进详情页看;默认模板不可删(行内说明),
/// 绑定中的模板删除前先告知后果(二次确认),被拒时行内给原因,不弹窗。
struct PromptTemplateListView: View {
    @State var store: PromptTemplateListStore

    @State private var showCreate = false
    @State private var detailTarget: PromptTemplateSummary?
    @State private var deleteTarget: PromptTemplateSummary?

    private static let scopes = ["chat", "diary", "moment"]

    var body: some View {
        VStack(spacing: 0) {
            Picker("用途", selection: Binding(
                get: { store.scope },
                set: { scope in Task { await store.setScope(scope) } }
            )) {
                ForEach(Self.scopes, id: \.self) { scope in
                    Text(PromptTemplateLogic.scopeDisplayName(scope)).tag(scope)
                }
            }
            .pickerStyle(.segmented)
            .padding(.horizontal, 16)
            .padding(.vertical, 10)

            content
        }
        .bbPaperBackdrop()
        .navigationTitle("人格模板")
        .navigationBarTitleDisplayMode(.inline)
        // 二级页:push 进来时隐藏底部 Tab 栏(返回时 SwiftUI 自动恢复)。
        .toolbar(.hidden, for: .tabBar)
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Button {
                    showCreate = true
                } label: {
                    Image(systemName: "plus")
                        .foregroundStyle(Color.bbAccent)
                }
                .accessibilityLabel("新建模板")
            }
        }
        .task { await store.load() }
        .refreshable { await store.load() }
        .sheet(isPresented: $showCreate) {
            PromptTemplateCreateSheet(initialScope: store.scope) { name, scope in
                await store.create(name: name, scope: scope)
            }
        }
        .navigationDestination(item: $detailTarget) { template in
            PromptTemplateDetailView(store: PromptTemplateDetailStore(
                templateId: template.id,
                client: store.client,
                onSessionExpired: store.onSessionExpired
            ))
        }
        .alert("删除模板?", isPresented: Binding(
            get: { deleteTarget != nil },
            set: { if !$0 { deleteTarget = nil } }
        )) {
            Button("删除", role: .destructive) {
                if let deleteTarget {
                    Task { await store.delete(deleteTarget) }
                }
                deleteTarget = nil
            }
            Button("取消", role: .cancel) { deleteTarget = nil }
        } message: {
            if let deleteTarget, deleteTarget.boundCharacterCount > 0 {
                Text("「\(deleteTarget.name)」正在被 \(deleteTarget.boundCharacterCount) 个伙伴使用;删除后这些伙伴恢复默认模板,且不可撤销。")
            } else {
                Text("「\(deleteTarget?.name ?? "")」删除后不可恢复。")
            }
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
            if store.items.isEmpty {
                BBEmptyState(
                    title: "还没有\(PromptTemplateLogic.scopeDisplayName(store.scope))模板",
                    message: "新建一个,或从默认模板复制一份再改",
                    actionTitle: "新建模板"
                ) {
                    showCreate = true
                }
            } else {
                List {
                    ForEach(store.items) { template in
                        row(template)
                    }
                }
                .listStyle(.insetGrouped)
                .listRowSeparatorTint(Color.bbSeparator)
                .scrollContentBackground(.hidden)
            }
        }
    }

    private func row(_ template: PromptTemplateSummary) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Button {
                detailTarget = template
            } label: {
                HStack(spacing: 10) {
                    VStack(alignment: .leading, spacing: 3) {
                        HStack(spacing: 6) {
                            Text(template.name)
                                .font(.bbListTitle)
                                .foregroundStyle(Color.bbInk)
                            if template.isDefault {
                                Text("默认")
                                    .font(.caption2)
                                    .foregroundStyle(Color.bbSubtext)
                            }
                        }
                        Text(template.isDefault
                             ? "\(template.boundCharacterCount) 个伙伴在用 · 默认模板不可删除"
                             : "\(template.boundCharacterCount) 个伙伴在用")
                            .font(.bbCaption)
                            .monospacedDigit()
                            .foregroundStyle(Color.bbSubtext)
                    }
                    Spacer()
                    Image(systemName: "chevron.right")
                        .font(.caption)
                        .foregroundStyle(Color.bbSubtext)
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)

            // 删除被拒的行内原因(默认 403 / 绑定中 409),不弹窗。
            if let reason = store.rowErrors[template.id] {
                BBInlineError(reason)
            }
        }
        .swipeActions(edge: .trailing, allowsFullSwipe: false) {
            if !template.isDefault {
                Button(role: .destructive) {
                    deleteTarget = template
                } label: {
                    Label("删除", systemImage: "trash")
                }
            }
            Button {
                Task { await store.duplicate(template) }
            } label: {
                Label("复制", systemImage: "doc.on.doc")
            }
            .tint(Color.bbAccent)
        }
    }
}

/// 新建模板:名字 + scope(默认跟随列表当前分段)。
private struct PromptTemplateCreateSheet: View {
    let initialScope: String
    /// 返回创建结果(失败为 nil,store 已 toast)。
    var onCreate: (String, String) async -> PromptTemplateSummary?

    @Environment(\.dismiss) private var dismiss
    @State private var name = ""
    @State private var scope: String
    @State private var isSaving = false

    init(initialScope: String, onCreate: @escaping (String, String) async -> PromptTemplateSummary?) {
        self.initialScope = initialScope
        self.onCreate = onCreate
        _scope = State(initialValue: initialScope)
    }

    var body: some View {
        NavigationStack {
            Form {
                TextField("模板名字", text: $name)
                Picker("用途", selection: $scope) {
                    ForEach(["chat", "diary", "moment"], id: \.self) { scope in
                        Text(PromptTemplateLogic.scopeDisplayName(scope)).tag(scope)
                    }
                }
            }
            // 朴素表单:隐去系统 grouped 底,透出纸面。
            .scrollContentBackground(.hidden)
            .bbPaperBackdrop()
            .navigationTitle("新建模板")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("取消") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("创建") {
                        Task {
                            isSaving = true
                            defer { isSaving = false }
                            if await onCreate(name.trimmingCharacters(in: .whitespacesAndNewlines), scope) != nil {
                                dismiss()
                            }
                        }
                    }
                    .foregroundStyle(Color.bbAccent)
                    .disabled(name.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || isSaving)
                }
            }
        }
        .presentationDetents([.medium])
    }
}

#Preview("浅色") {
    NavigationStack {
        PromptTemplateListView(store: PromptTemplateListStore(
            client: AppState().client,
            onSessionExpired: {}
        ))
    }
    .preferredColorScheme(.light)
}

#Preview("深色") {
    NavigationStack {
        PromptTemplateListView(store: PromptTemplateListStore(
            client: AppState().client,
            onSessionExpired: {}
        ))
    }
    .preferredColorScheme(.dark)
}
