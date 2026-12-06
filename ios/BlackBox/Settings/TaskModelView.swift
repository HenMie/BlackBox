import SwiftUI
import Networking
import DesignSystem

struct TaskModelView: View {
    @Environment(\.dismiss) private var dismiss
    @State private var store: TaskModelStore
    @State private var confirmingDiscard = false
    @FocusState private var focusedParameter: Parameter?

    private enum Parameter: Hashable { case temperature, topP, maxTokens }

    init(task: SocialModelTask, client: any TaskModelTransporting, onSessionExpired: @escaping () -> Void) {
        _store = State(initialValue: TaskModelStore(task: task, client: client, onSessionExpired: onSessionExpired))
    }

    var body: some View {
        NavigationStack {
            ScrollViewReader { scroll in
                Form {
                    if let error = store.loadError {
                        Section {
                            Label(error, systemImage: "exclamationmark.triangle").foregroundStyle(Color.bbDanger)
                            Button("重试") { Task { await store.load() } }
                        }
                    } else if store.draft == nil {
                        ProgressView("正在读取模型设置")
                    } else {
                        assignmentSection
                        parametersSection
                        if let error = store.saveError {
                            Section {
                                Label(error, systemImage: "exclamationmark.triangle")
                                    .foregroundStyle(Color.bbDanger)
                                    .fixedSize(horizontal: false, vertical: true)
                                    .id("task-model-save-error")
                            }
                        }
                    }
                }
                .foregroundStyle(Color.bbInk, Color.bbSubtext)
                .listRowBackground(Color.bbCard)
                .listRowSeparatorTint(Color.bbSeparator)
                .scrollContentBackground(.hidden)
                .scrollEdgeEffectHidden(true, for: .top)
                .contentMargins(.top, 30, for: .scrollContent)
                .background(Color.bbBackground.ignoresSafeArea())
                .disabled(store.isSaving)
                .scrollDismissesKeyboard(.interactively)
                .navigationTitle(store.task.title)
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button {
                            if store.hasChanges { confirmingDiscard = true } else { dismiss() }
                        } label: { Image(systemName: "xmark") }
                        .accessibilityLabel("取消")
                        .disabled(store.isSaving)
                    }
                    ToolbarItem(placement: .topBarTrailing) {
                        Button {
                            focusedParameter = nil
                            Task { if await store.save() { dismiss() } }
                        } label: {
                            if store.isSaving { ProgressView() } else { Text("保存").fontWeight(.semibold) }
                        }
                        .foregroundStyle(Color.bbAccent)
                        .disabled(store.draft == nil || store.loadError != nil || store.isSaving)
                    }
                }
                .confirmationDialog("放弃未保存的修改？", isPresented: $confirmingDiscard, titleVisibility: .visible) {
                    Button("放弃修改", role: .destructive) { dismiss() }
                    Button("继续编辑", role: .cancel) {}
                }
                .task { if store.draft == nil { await store.load() } }
                .onChange(of: store.saveError) { _, error in
                    if error != nil { scroll.scrollTo("task-model-save-error", anchor: .bottom) }
                }
            }
        }
        .tint(Color.bbAccent)
        .presentationSizing(.page)
        .interactiveDismissDisabled(store.hasChanges || store.isSaving)
    }

    private var assignmentSection: some View {
        Section {
            Picker("使用模型", selection: Binding(get: { store.draft!.selection }, set: { store.draft!.selection = $0 })) {
                Text("跟随管理员默认").tag(TaskModelDraft.Selection.followAdmin)
                if store.draft?.selection == .unavailable {
                    Text("原模型已不可用").tag(TaskModelDraft.Selection.unavailable)
                }
                ForEach(store.presets, id: \.id) { preset in
                    Text(preset.name).tag(TaskModelDraft.Selection.preset(preset.id))
                }
            }
            .pickerStyle(.navigationLink)
            if let preset = store.selectedPreset {
                LabeledContent("供应商", value: preset.provider)
                LabeledContent("模型", value: preset.modelName)
            } else {
                HStack(alignment: .top, spacing: 8) {
                    Image(systemName: "exclamationmark.triangle")
                        .accessibilityHidden(true)
                    Text("当前选择没有可用模型")
                        .fixedSize(horizontal: false, vertical: true)
                }
                .foregroundStyle(Color.bbDanger)
                .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                .padding(.vertical, 4)
            }
            if let settings = store.settings {
                LabeledContent("已生效模型", value: settings.effectivePresetName ?? settings.model ?? "未配置")
                LabeledContent("配置来源", value: settings.assignmentMode == "follow_admin" ? "管理员默认" : "个人设置")
                if settings.warning != nil {
                    Label("服务器报告配置异常，请重新选择模型后保存", systemImage: "exclamationmark.triangle")
                        .font(.footnote).foregroundStyle(Color.bbDanger)
                }
            }
        } header: { Text("模型配置").foregroundStyle(Color.bbSubtext) }
    }

    private func binding(_ path: WritableKeyPath<TaskModelDraft, String>) -> Binding<String> {
        Binding(get: { store.draft![keyPath: path] }, set: { store.draft![keyPath: path] = $0 })
    }

    private var parametersSection: some View {
        Section {
            if store.capabilities?.temperature == true || store.draft?.temperature.isEmpty == false {
                LabeledContent("温度") {
                    TextField("模型默认", text: binding(\.temperature), prompt: Text("模型默认").foregroundStyle(Color.bbSubtext))
                        .keyboardType(.decimalPad).multilineTextAlignment(.trailing)
                        .frame(maxWidth: .infinity, alignment: .trailing)
                        .focused($focusedParameter, equals: .temperature)
                }
                .contentShape(Rectangle())
                .onTapGesture { focusedParameter = .temperature }
            }
            if store.capabilities?.top_p == true || store.draft?.topP.isEmpty == false {
                LabeledContent("Top P") {
                    TextField("模型默认", text: binding(\.topP), prompt: Text("模型默认").foregroundStyle(Color.bbSubtext))
                        .keyboardType(.decimalPad).multilineTextAlignment(.trailing)
                        .frame(maxWidth: .infinity, alignment: .trailing)
                        .focused($focusedParameter, equals: .topP)
                }
                .contentShape(Rectangle())
                .onTapGesture { focusedParameter = .topP }
            }
            LabeledContent("最大输出 Token") {
                TextField("必填", text: binding(\.maxTokens), prompt: Text("必填").foregroundStyle(Color.bbSubtext))
                    .keyboardType(.numberPad).multilineTextAlignment(.trailing)
                    .frame(maxWidth: .infinity, alignment: .trailing)
                    .focused($focusedParameter, equals: .maxTokens)
            }
            .contentShape(Rectangle())
            .onTapGesture { focusedParameter = .maxTokens }
            if let preset = store.selectedPreset {
                LabeledContent("模型输出上限", value: String(preset.maxOutputTokens)).foregroundStyle(Color.bbSubtext)
            }
            if store.capabilities?.reasoning == true || store.draft?.reasoningEffort.isEmpty == false {
                Picker("推理强度", selection: binding(\.reasoningEffort)) {
                    Text("自动").tag("")
                    ForEach(store.capabilities?.reasoning_efforts ?? [], id: \.self) { Text($0).tag($0) }
                    if let effort = store.draft?.reasoningEffort, !effort.isEmpty,
                       !(store.capabilities?.reasoning_efforts ?? []).contains(effort) {
                        Text("\(effort)（当前值）").tag(effort)
                    }
                }
            }
            if store.capabilities?.thinking == true || store.draft?.thinkingMode != "auto" {
                Picker("思考模式", selection: binding(\.thinkingMode)) {
                    Text("自动").tag("auto")
                    Text("开启").tag("enabled")
                    Text("关闭").tag("disabled")
                    if let mode = store.draft?.thinkingMode, !["auto", "enabled", "disabled"].contains(mode) {
                        Text("\(mode)（无法识别）").tag(mode)
                    }
                }
            }
        } header: { Text("生成参数").foregroundStyle(Color.bbSubtext) }
    }
}
