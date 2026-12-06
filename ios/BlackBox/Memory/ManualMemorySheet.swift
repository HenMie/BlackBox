import SwiftUI
import DesignSystem

/// 手动提交记忆的结果：区分受理与具体错误原因（避免身份未就绪时误报网络错误）。
enum ManualMemorySubmitResult: Equatable {
    case accepted
    case failed(String)
}

/// 「告诉 TA 要记住的事」提交弹层（P7 记忆页与伙伴主页共用）：
/// 保留系统 Liquid Glass 弹层材质 + 弹层内就地错误提示 + 未保存防误滑保护。
struct ManualMemorySheet: View {
    static let maxLength = 4000

    /// 提交回调：参数为 trim 后的内容，返回受理结果或具体错误信息。
    var onSubmitResult: (String) async -> ManualMemorySubmitResult

    init(onSubmitResult: @escaping (String) async -> ManualMemorySubmitResult) {
        self.onSubmitResult = onSubmitResult
    }

    /// 兼容旧布尔回调签名。
    init(onSubmit: @escaping (String) async -> Bool) {
        self.onSubmitResult = { content in
            let accepted = await onSubmit(content)
            return accepted ? .accepted : .failed("没记下来，请检查网络后再试")
        }
    }

    @Environment(\.dismiss) private var dismiss
    @State private var text = ""
    @State private var isSubmitting = false
    @State private var submitError: String?
    @State private var confirmingDiscard = false
    @State private var successHaptic = 0
    @FocusState private var isEditorFocused: Bool

    private var trimmed: String {
        text.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var isOverLimit: Bool {
        text.count > Self.maxLength
    }

    private var hasUnsavedText: Bool {
        !trimmed.isEmpty
    }

    private var canSubmit: Bool {
        hasUnsavedText && !isOverLimit && !isSubmitting
    }

    var body: some View {
        NavigationStack {
            VStack(spacing: 12) {
                if let submitError {
                    BBInlineError(submitError)
                }

                TextEditor(text: $text)
                    .focused($isEditorFocused)
                    .font(.bbMessage)
                    .foregroundStyle(Color.bbInk)
                    .padding(10)
                    .scrollContentBackground(.hidden)
                    .bbCardSurface(cornerRadius: 16)
                    .accessibilityLabel("要让 TA 记住的内容")
                    .overlay(alignment: .topLeading) {
                        if text.isEmpty {
                            Text("比如：我不吃香菜，生日是 3 月 12 日…")
                                .font(.bbMessage)
                                .foregroundStyle(Color.bbSubtext)
                                .padding(.horizontal, 15)
                                .padding(.vertical, 18)
                                .allowsHitTesting(false)
                                .accessibilityHidden(true)
                        }
                    }
                    .onChange(of: text) { _, _ in
                        if submitError != nil { submitError = nil }
                    }

                if text.count > Self.maxLength - 300 {
                    Text(isOverLimit ? "超出 \(text.count - Self.maxLength) 字" : "还可写 \(Self.maxLength - text.count) 字")
                        .font(.bbCaption)
                        .monospacedDigit()
                        .foregroundStyle(isOverLimit ? Color.bbDanger : Color.bbSubtext)
                        .frame(maxWidth: .infinity, alignment: .trailing)
                }
            }
            .padding(16)
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle("告诉 TA 要记住的事")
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
                    .disabled(isSubmitting)
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        submit()
                    } label: {
                        if isSubmitting {
                            ProgressView()
                                .accessibilityLabel("正在提交")
                        } else {
                            Text("告诉 TA")
                                .fontWeight(.semibold)
                        }
                    }
                    .disabled(!canSubmit)
                    .keyboardShortcut(.return, modifiers: .command)
                }
            }
            .confirmationDialog("放弃这条还未发出的记忆？", isPresented: $confirmingDiscard, titleVisibility: .visible) {
                Button("放弃输入", role: .destructive) { dismiss() }
                Button("继续编辑", role: .cancel) {}
            }
            .onAppear { isEditorFocused = true }
            .sensoryFeedback(.success, trigger: successHaptic)
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .presentationDetents([.medium, .large])
        .interactiveDismissDisabled(hasUnsavedText || isSubmitting)
    }

    private func submit() {
        guard canSubmit else { return }
        submitError = nil
        isSubmitting = true
        Task {
            let result = await onSubmitResult(trimmed)
            isSubmitting = false
            switch result {
            case .accepted:
                successHaptic += 1
                dismiss()
            case let .failed(message):
                submitError = message
            }
        }
    }
}

/// 修改/纠偏已有事实记忆的弹层：复刻 Liquid Glass 材质、弹层内错误与未保存保护。
struct EditMemorySheet: View {
    let originalText: String
    var onSaveResult: (String) async -> ManualMemorySubmitResult

    @Environment(\.dismiss) private var dismiss
    @State private var text: String
    @State private var isSaving = false
    @State private var saveError: String?
    @State private var confirmingDiscard = false
    @State private var successHaptic = 0
    @FocusState private var isEditorFocused: Bool

    init(
        originalText: String,
        onSaveResult: @escaping (String) async -> ManualMemorySubmitResult
    ) {
        self.originalText = originalText
        self.onSaveResult = onSaveResult
        _text = State(initialValue: originalText)
    }

    private var trimmed: String {
        text.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var originalTrimmed: String {
        originalText.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var hasChanges: Bool {
        trimmed != originalTrimmed
    }

    private var isOverLimit: Bool {
        text.count > ManualMemorySheet.maxLength
    }

    private var canSave: Bool {
        !trimmed.isEmpty && hasChanges && !isOverLimit && !isSaving
    }

    var body: some View {
        NavigationStack {
            VStack(spacing: 12) {
                if let saveError {
                    BBInlineError(saveError)
                }

                TextEditor(text: $text)
                    .focused($isEditorFocused)
                    .font(.bbMessage)
                    .foregroundStyle(Color.bbInk)
                    .padding(10)
                    .scrollContentBackground(.hidden)
                    .bbCardSurface(cornerRadius: 16)
                    .accessibilityLabel("记忆内容")
                    .onChange(of: text) { _, _ in
                        if saveError != nil { saveError = nil }
                    }

                if text.count > ManualMemorySheet.maxLength - 300 {
                    Text(
                        isOverLimit
                            ? "超出 \(text.count - ManualMemorySheet.maxLength) 字"
                            : "还可写 \(ManualMemorySheet.maxLength - text.count) 字"
                    )
                    .font(.bbCaption)
                    .monospacedDigit()
                    .foregroundStyle(isOverLimit ? Color.bbDanger : Color.bbSubtext)
                    .frame(maxWidth: .infinity, alignment: .trailing)
                }
            }
            .padding(16)
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle("修改这条记忆")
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
                    .accessibilityLabel("取消")
                    .disabled(isSaving)
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        save()
                    } label: {
                        if isSaving {
                            ProgressView()
                                .accessibilityLabel("正在保存")
                        } else {
                            Text("保存")
                                .fontWeight(.semibold)
                        }
                    }
                    .disabled(!canSave)
                    .keyboardShortcut(.return, modifiers: .command)
                }
            }
            .confirmationDialog("放弃对这条记忆的修改？", isPresented: $confirmingDiscard, titleVisibility: .visible) {
                Button("放弃修改", role: .destructive) { dismiss() }
                Button("继续编辑", role: .cancel) {}
            }
            .onAppear { isEditorFocused = true }
            .sensoryFeedback(.success, trigger: successHaptic)
        }
        .tint(Color.bbAccent)
        .presentationSizing(.form)
        .presentationDetents([.medium, .large])
        .interactiveDismissDisabled(hasChanges || isSaving)
    }

    private func save() {
        guard canSave else { return }
        saveError = nil
        isSaving = true
        Task {
            let result = await onSaveResult(trimmed)
            isSaving = false
            switch result {
            case .accepted:
                successHaptic += 1
                dismiss()
            case let .failed(message):
                saveError = message
            }
        }
    }
}

#Preview("浅色") {
    ManualMemorySheet { _ in true }
        .preferredColorScheme(.light)
}

#Preview("深色") {
    ManualMemorySheet { _ in true }
        .preferredColorScheme(.dark)
}
