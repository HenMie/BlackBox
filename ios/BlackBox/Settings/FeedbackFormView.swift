import SwiftUI
import UIKit
import Networking
import DesignSystem

/// App 版本信息(关于页 / 意见反馈自动附加)。
enum AppVersion {
    static var short: String {
        Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "-"
    }

    static var build: String {
        Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "-"
    }

    static var display: String { "\(short) (\(build))" }
}

/// 意见反馈表单：问题描述必填，自动附带版本号与设备系统信息，支持未提交放弃确认与字数提示。
struct FeedbackFormView: View {
    /// 提交成功后回调（父级弹 toast）。
    var onSubmitted: () -> Void = {}

    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss

    @State private var text = ""
    @State private var isSending = false
    @State private var confirmingDiscard = false
    @State private var submitFeedbackCount = 0
    @State private var toast: BBToastMessage?
    @FocusState private var editorFocused: Bool

    private var trimmed: String {
        text.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var hasChanges: Bool {
        !trimmed.isEmpty
    }

    /// 后端限制 message ≤ 2000 字符。
    private var isTooLong: Bool { trimmed.count > 2000 }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                TextEditor(text: $text)
                    .font(.bbMessage)
                    .scrollContentBackground(.hidden)
                    .accessibilityLabel("反馈内容")
                    .focused($editorFocused)
                    .disabled(isSending)
                    .frame(minHeight: 160)
                    .padding(12)
                    .bbCardSurface(cornerRadius: 12)
                    .overlay(alignment: .topLeading) {
                        if text.isEmpty {
                            Text("遇到什么问题？写下来告诉我们")
                                .font(.bbMessage)
                                .foregroundStyle(Color.bbSubtext)
                                .padding(.horizontal, 17)
                                .padding(.vertical, 20)
                                .allowsHitTesting(false)
                                .accessibilityHidden(true)
                        }
                    }

                if trimmed.count >= 1500 {
                    Text("已输入 \(trimmed.count) / 2000 字")
                        .font(.bbCaption)
                        .monospacedDigit()
                        .foregroundStyle(isTooLong ? Color.bbDanger : Color.bbSubtext)
                        .frame(maxWidth: .infinity, alignment: .trailing)
                }

                if isTooLong {
                    BBInlineError("有点太长了，控制在 2000 字以内")
                }

                Text("提交时会自动附带版本号与设备系统信息，便于排查问题。")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)

                BBPrimaryButton(
                    "提交",
                    isLoading: isSending,
                    isDisabled: trimmed.isEmpty || isTooLong
                ) {
                    editorFocused = false
                    Task { await submit() }
                }
            }
            .padding(20)
            .bbReadableWidth(760)
        }
        .bbPaperBackdrop()
        .scrollDismissesKeyboard(.interactively)
        .navigationTitle("意见反馈")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar(.hidden, for: .tabBar)
        .navigationBarBackButtonHidden(hasChanges || isSending)
        .toolbar {
            if hasChanges || isSending {
                ToolbarItem(placement: .topBarLeading) {
                    Button {
                        if hasChanges {
                            confirmingDiscard = true
                        } else {
                            dismiss()
                        }
                    } label: {
                        Label("返回", systemImage: "chevron.backward")
                    }
                    .disabled(isSending)
                    .accessibilityLabel("返回")
                }
            }
        }
        .confirmationDialog("放弃未提交的反馈？", isPresented: $confirmingDiscard, titleVisibility: .visible) {
            Button("放弃", role: .destructive) { dismiss() }
            Button("继续编辑", role: .cancel) {}
        }
        .interactiveDismissDisabled(hasChanges || isSending)
        .sensoryFeedback(.success, trigger: submitFeedbackCount)
        .bbToast($toast)
    }

    private func submit() async {
        guard !isSending else { return }
        isSending = true
        defer { isSending = false }
        do {
            try await appState.client.createErrorReport(
                message: trimmed,
                path: "ios://feedback",
                context: [
                    "kind": "user-feedback",
                    "app_version": AppVersion.short,
                    "build": AppVersion.build,
                    "os": "\(UIDevice.current.systemName) \(UIDevice.current.systemVersion)",
                    "device": UIDevice.current.model,
                ],
                source: "ios"
            )
            text = ""
            submitFeedbackCount += 1
            onSubmitted()
            dismiss()
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("没提交成功，稍后再试", isError: true)
        }
    }
}

#Preview("浅色") {
    NavigationStack {
        FeedbackFormView()
    }
    .environment(AppState())
    .preferredColorScheme(.light)
}

#Preview("深色") {
    NavigationStack {
        FeedbackFormView()
    }
    .environment(AppState())
    .preferredColorScheme(.dark)
}
