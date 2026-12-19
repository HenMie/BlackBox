import SwiftUI
import Networking
import DesignSystem

struct TaskModelView: View {
    @Environment(\.dismiss) private var dismiss
    @State private var store: TaskModelStore
    @State private var showAdvancedParameters = false
    @State private var confirmingDiscard = false
    @State private var savedFeedbackCount = 0
    @FocusState private var focusedParameter: Parameter?

    private enum Parameter: Hashable { case temperature, topP, maxTokens }

    private var canSave: Bool {
        store.draft != nil && store.loadError == nil && store.hasChanges && !store.isSaving
    }

    init(task: SocialModelTask, client: any TaskModelTransporting, onSessionExpired: @escaping () -> Void) {
        _store = State(initialValue: TaskModelStore(task: task, client: client, onSessionExpired: onSessionExpired))
    }

    var body: some View {
        NavigationStack {
            ScrollViewReader { scroll in
                Form {
                    if let error = store.loadError {
                        Section {
                            BBInlineError(error)
                            Button("重试") { Task { await store.load() } }
                                .frame(minHeight: 44)
                        }
                        .listRowBackground(Color.bbCard)
                        .listRowSeparatorTint(Color.bbSeparator)
                    } else if store.draft == nil {
                        Section {
                            ProgressView("正在读取模型设置")
                        }
                        .listRowBackground(Color.bbCard)
                        .listRowSeparatorTint(Color.bbSeparator)
                    } else {
                        assignmentSection
                        parametersSection
                        if let error = store.saveError {
                            Section {
                                BBInlineError(error)
                                    .id("task-model-save-error")
                            }
                            .listRowBackground(Color.bbCard)
                            .listRowSeparatorTint(Color.bbSeparator)
                        }
                    }
                }
                .foregroundStyle(Color.bbInk, Color.bbSubtext)
                .scrollContentBackground(.hidden)
                .disabled(store.isSaving)
                .scrollDismissesKeyboard(.interactively)
                .navigationTitle(store.task.title)
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(role: .close) {
                            if store.hasChanges { confirmingDiscard = true } else { dismiss() }
                        }
                        .accessibilityLabel("取消")
                        .disabled(store.isSaving)
                    }
                    ToolbarItem(placement: .topBarTrailing) {
                        Button {
                            focusedParameter = nil
                            store.fillDefaultMaxTokensIfEmpty()
                            Task {
                                if await store.save() {
                                    savedFeedbackCount += 1
                                    dismiss()
                                }
                            }
                        } label: {
                            if store.isSaving {
                                ProgressView()
                                    .accessibilityLabel("正在保存")
                            } else {
                                Text("保存").fontWeight(.semibold)
                            }
                        }
                        .foregroundStyle(canSave ? Color.bbAccent : Color.bbSubtext)
                        .disabled(!canSave)
                        .keyboardShortcut("s", modifiers: .command)
                    }
                    ToolbarItemGroup(placement: .keyboard) {
                        Spacer()
                        Button("完成") { focusedParameter = nil }
                    }
                }
                .confirmationDialog("放弃未保存的修改？", isPresented: $confirmingDiscard, titleVisibility: .visible) {
                    Button("放弃修改", role: .destructive) { dismiss() }
                    Button("继续编辑", role: .cancel) {}
                }
                .sensoryFeedback(.success, trigger: savedFeedbackCount)
                .task { if store.draft == nil { await store.load() } }
                .onChange(of: store.draft?.selection) { _, _ in
                    store.fillDefaultMaxTokensIfEmpty()
                }
                .onChange(of: store.saveError) { _, error in
                    if error != nil {
                        if store.selectedPreset != nil {
                            showAdvancedParameters = true
                        }
                        scroll.scrollTo("task-model-save-error", anchor: .bottom)
                    }
                }
            }
        }
        .tint(Color.bbAccent)
        .presentationSizing(.page)
        .interactiveDismissDisabled(store.hasChanges || store.isSaving)
    }

    private var assignmentSection: some View {
        Section {
            Picker("使用模型", selection: Binding(
                get: { store.draft?.selection ?? .followAdmin },
                set: { store.draft?.selection = $0 }
            )) {
                Text("跟随系统默认").tag(TaskModelDraft.Selection.followAdmin)
                if store.draft?.selection == .unavailable {
                    Text("原模型已不可用").tag(TaskModelDraft.Selection.unavailable)
                }
                ForEach(store.presets, id: \.id) { preset in
                    Text(preset.name).tag(TaskModelDraft.Selection.preset(preset.id))
                }
            }
            .pickerStyle(.navigationLink)

            if store.selectedPreset == nil {
                BBInlineError("当前没有可用模型，请重新选择")
            }
            if store.settings?.warning != nil {
                BBInlineError("当前模型配置存在异常，请重新选择后保存")
            }
        } header: {
            Text("模型").foregroundStyle(Color.bbSubtext)
        } footer: {
            if let description = store.task.helperDescription {
                Text(description)
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }
        }
        .listRowBackground(Color.bbCard)
        .listRowSeparatorTint(Color.bbSeparator)
    }

    private func binding(_ path: WritableKeyPath<TaskModelDraft, String>) -> Binding<String> {
        Binding(
            get: { store.draft?[keyPath: path] ?? "" },
            set: { store.draft?[keyPath: path] = $0 }
        )
    }

    private var maxTokensPlaceholder: String {
        if let preset = store.selectedPreset {
            return "默认 \(TaskModelStore.defaultMaxTokens(for: preset))"
        }
        return "默认"
    }

    private var parametersSection: some View {
        Section {
            DisclosureGroup("高级参数", isExpanded: $showAdvancedParameters) {
                if store.capabilities?.temperature == true || store.draft?.temperature.isEmpty == false {
                    LabeledContent("创意度（温度）") {
                        TextField("默认", text: binding(\.temperature), prompt: Text("默认").foregroundStyle(Color.bbSubtext))
                            .keyboardType(.decimalPad)
                            .monospacedDigit()
                            .multilineTextAlignment(.trailing)
                            .frame(maxWidth: .infinity, alignment: .trailing)
                            .focused($focusedParameter, equals: .temperature)
                            .accessibilityLabel("创意度（温度）")
                    }
                    .frame(minHeight: 44)
                    .contentShape(Rectangle())
                    .onTapGesture { focusedParameter = .temperature }
                }

                if store.capabilities?.top_p == true || store.draft?.topP.isEmpty == false {
                    LabeledContent("采样范围") {
                        TextField("默认", text: binding(\.topP), prompt: Text("默认").foregroundStyle(Color.bbSubtext))
                            .keyboardType(.decimalPad)
                            .monospacedDigit()
                            .multilineTextAlignment(.trailing)
                            .frame(maxWidth: .infinity, alignment: .trailing)
                            .focused($focusedParameter, equals: .topP)
                            .accessibilityLabel("采样范围")
                    }
                    .frame(minHeight: 44)
                    .contentShape(Rectangle())
                    .onTapGesture { focusedParameter = .topP }
                }

                LabeledContent("最大回复长度") {
                    TextField(
                        maxTokensPlaceholder,
                        text: binding(\.maxTokens),
                        prompt: Text(maxTokensPlaceholder).foregroundStyle(Color.bbSubtext)
                    )
                    .keyboardType(.numberPad)
                    .monospacedDigit()
                    .multilineTextAlignment(.trailing)
                    .frame(maxWidth: .infinity, alignment: .trailing)
                    .focused($focusedParameter, equals: .maxTokens)
                    .accessibilityLabel("最大回复长度")
                }
                .frame(minHeight: 44)
                .contentShape(Rectangle())
                .onTapGesture { focusedParameter = .maxTokens }

                if store.capabilities?.thinking == true || store.draft?.thinkingMode != "auto" {
                    Picker("深度思考", selection: binding(\.thinkingMode)) {
                        Text("自动").tag("auto")
                        Text("开启").tag("enabled")
                        Text("关闭").tag("disabled")
                        if let mode = store.draft?.thinkingMode, !["auto", "enabled", "disabled"].contains(mode) {
                            Text("\(mode)（当前值）").tag(mode)
                        }
                    }
                    .frame(minHeight: 44)
                }

                if store.capabilities?.reasoning == true || store.draft?.reasoningEffort.isEmpty == false {
                    Picker("思考深度", selection: binding(\.reasoningEffort)) {
                        Text("自动").tag("")
                        ForEach(store.capabilities?.reasoning_efforts ?? [], id: \.self) { effort in
                            Text(TaskModelStore.reasoningEffortLabel(effort)).tag(effort)
                        }
                        if let effort = store.draft?.reasoningEffort, !effort.isEmpty,
                           !(store.capabilities?.reasoning_efforts ?? []).contains(effort) {
                            Text("\(TaskModelStore.reasoningEffortLabel(effort))（当前值）").tag(effort)
                        }
                    }
                    .frame(minHeight: 44)
                }
            }
        }
        .listRowBackground(Color.bbCard)
        .listRowSeparatorTint(Color.bbSeparator)
    }
}
