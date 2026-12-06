import SwiftUI
import Networking
import DesignSystem

/// A4 第 3 层：表达模板列表页（入口 = 我的 → 表达模板；切换器内「管理模板」也到这里）。
/// scope 分段（聊天 / 日记 / 动态，默认聊天）；行 = 名字 + 默认标记 + 绑定伙伴数。
/// 默认模板不可删；仍有伙伴在用的模板删除前会查询绑定伙伴并如实阻止删除。
struct PromptTemplateListView: View {
    @State var store: PromptTemplateListStore

    @State private var showCreate = false
    @State private var detailTarget: PromptTemplateSummary?
    @State private var deleteTarget: PromptTemplateSummary?
    @State private var blockedDeleteAlert: BlockedDeleteInfo?
    @State private var checkingDeleteTemplateId: String?

    private struct BlockedDeleteInfo: Equatable {
        let templateName: String
        let boundCount: Int
        let characterNames: [String]

        var message: String {
            if characterNames.isEmpty {
                return "「\(templateName)」正被 \(boundCount) 个伙伴使用，请先在伙伴编辑页更换其他模板后再删除。"
            }
            let displayed = characterNames.prefix(3).joined(separator: "、")
            let suffix = characterNames.count > 3 ? " 等 \(characterNames.count) 个伙伴" : ""
            return "「\(templateName)」正被 \(displayed)\(suffix) 使用，请先在伙伴编辑页更换其他模板后再删除。"
        }
    }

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
            .bbReadableWidth(760)

            content
        }
        .bbPaperBackdrop()
        .navigationTitle("表达模板")
        .navigationBarTitleDisplayMode(.inline)
        // 二级页:push 进来时隐藏底部 Tab 栏(返回时 SwiftUI 自动恢复)。
        .toolbar(.hidden, for: .tabBar)
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Button {
                    showCreate = true
                } label: {
                    Image(systemName: "plus")
                }
                .accessibilityLabel("新建模板")
                .keyboardShortcut("n", modifiers: .command)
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
                characterId: store.characterId,
                characterName: store.characterName,
                onAppliedToCharacter: store.onAppliedToCharacter,
                onSessionExpired: store.onSessionExpired
            ))
        }
        .onChange(of: detailTarget) { oldValue, newValue in
            if oldValue != nil, newValue == nil {
                Task { await store.load() }
            }
        }
        .alert("删除模板？", isPresented: Binding(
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
            Text("「\(deleteTarget?.name ?? "")」删除后不可恢复。")
        }
        .alert("无法删除模板", isPresented: Binding(
            get: { blockedDeleteAlert != nil },
            set: { if !$0 { blockedDeleteAlert = nil } }
        )) {
            Button("知道了", role: .cancel) { blockedDeleteAlert = nil }
        } message: {
            Text(blockedDeleteAlert?.message ?? "")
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
            .accessibilityLabel("正在加载模板")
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
            if store.items.isEmpty {
                ScrollView {
                    BBEmptyState(
                        title: "还没有\(PromptTemplateLogic.scopeDisplayName(store.scope))模板",
                        message: "新建一个，或从默认模板复制一份再改",
                        actionTitle: "新建模板"
                    ) {
                        showCreate = true
                    }
                    .containerRelativeFrame(.vertical)
                }
            } else {
                List {
                    Section {
                        ForEach(store.items) { template in
                            row(template)
                        }
                    }
                    .listRowBackground(Color.bbCard)
                    .listRowSeparatorTint(Color.bbSeparator)
                }
                .listStyle(.insetGrouped)
                .scrollContentBackground(.hidden)
                .bbReadableWidth(760)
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
                        .accessibilityHidden(true)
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
                    requestDelete(template)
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

    private func requestDelete(_ template: PromptTemplateSummary) {
        if template.boundCharacterCount > 0 {
            guard checkingDeleteTemplateId == nil else { return }
            checkingDeleteTemplateId = template.id
            Task {
                defer { checkingDeleteTemplateId = nil }
                let names = await store.fetchBoundCharacterNames(for: template)
                blockedDeleteAlert = BlockedDeleteInfo(
                    templateName: template.name,
                    boundCount: max(template.boundCharacterCount, names.count),
                    characterNames: names
                )
            }
        } else {
            deleteTarget = template
        }
    }
}

/// 新建模板:名字 + scope(默认跟随列表当前分段)。
private struct PromptTemplateCreateSheet: View {
    let initialScope: String
    /// 返回创建结果(失败为 nil,由本页行内展示错误,不挡在 sheet 后面)。
    var onCreate: (String, String) async -> PromptTemplateSummary?

    @Environment(\.dismiss) private var dismiss
    @State private var name = ""
    @State private var scope: String
    @State private var isSaving = false
    @State private var errorMessage: String?
    @State private var confirmingDiscard = false
    @State private var createFeedbackCount = 0
    @FocusState private var nameFocused: Bool

    init(initialScope: String, onCreate: @escaping (String, String) async -> PromptTemplateSummary?) {
        self.initialScope = initialScope
        self.onCreate = onCreate
        _scope = State(initialValue: initialScope)
    }

    private var trimmedName: String {
        name.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var hasUnsavedText: Bool {
        !trimmedName.isEmpty
    }

    private var canCreate: Bool {
        !trimmedName.isEmpty && !isSaving
    }

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    TextField("模板名字", text: $name)
                        .focused($nameFocused)
                        .submitLabel(.done)
                        .onSubmit {
                            if canCreate { Task { await submit() } }
                        }
                        .onChange(of: name) { _, _ in errorMessage = nil }
                    Picker("用途", selection: $scope) {
                        ForEach(["chat", "diary", "moment"], id: \.self) { scope in
                            Text(PromptTemplateLogic.scopeDisplayName(scope)).tag(scope)
                        }
                    }
                }
                .listRowBackground(Color.bbCard)
                .listRowSeparatorTint(Color.bbSeparator)

                if let errorMessage {
                    Section {
                        BBInlineError(errorMessage)
                    }
                    .listRowBackground(Color.clear)
                }
            }
            .scrollContentBackground(.hidden)
            .scrollDismissesKeyboard(.interactively)
            .disabled(isSaving)
            .navigationTitle("新建模板")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) {
                        if hasUnsavedText {
                            confirmingDiscard = true
                        } else {
                            dismiss()
                        }
                    }
                    .accessibilityLabel("取消")
                    .disabled(isSaving)
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        Task { await submit() }
                    } label: {
                        if isSaving {
                            ProgressView()
                                .accessibilityLabel("正在创建")
                        } else {
                            Text("创建").fontWeight(.semibold)
                        }
                    }
                    .foregroundStyle(canCreate ? Color.bbAccent : Color.bbSubtext)
                    .disabled(!canCreate)
                }
            }
            .confirmationDialog("放弃未保存的内容？", isPresented: $confirmingDiscard, titleVisibility: .visible) {
                Button("放弃", role: .destructive) { dismiss() }
                Button("继续编辑", role: .cancel) {}
            }
            .sensoryFeedback(.success, trigger: createFeedbackCount)
        }
        .tint(Color.bbAccent)
        .presentationDetents([.medium, .large])
        .presentationSizing(.form)
        .interactiveDismissDisabled(hasUnsavedText || isSaving)
    }

    private func submit() async {
        guard canCreate else { return }
        nameFocused = false
        isSaving = true
        errorMessage = nil
        defer { isSaving = false }
        if await onCreate(trimmedName, scope) != nil {
            createFeedbackCount += 1
            dismiss()
        } else {
            errorMessage = "没创建成功，请稍后再试"
        }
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
