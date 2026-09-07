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

/// 意见反馈表单(P8 关于 / P9 帮助与反馈):问题描述必填,
/// 自动附版本 / 系统 / 设备信息,提交到 error-reports 端点,成功 toast(P10 轻量反馈)。
struct FeedbackFormView: View {
    /// 提交成功后回调(父级弹 toast)。
    var onSubmitted: () -> Void = {}

    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss

    @State private var text = ""
    @State private var isSending = false
    @State private var toast: BBToastMessage?

    private var trimmed: String {
        text.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    /// 后端限制 message ≤ 2000 字符。
    private var isTooLong: Bool { trimmed.count > 2000 }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                TextEditor(text: $text)
                    .frame(minHeight: 160)
                    .padding(12)
                    .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                    .overlay {
                        // 暖白输入卡落在纸面上的发丝线(勾边与阴影二选一)。
                        RoundedRectangle(cornerRadius: 12, style: .continuous)
                            .stroke(Color.bbSeparator, lineWidth: 0.5)
                    }
                    .overlay(alignment: .topLeading) {
                        if text.isEmpty {
                            Text("遇到什么问题?写下来告诉我们")
                                .font(.bbMessage)
                                .foregroundStyle(Color.bbSubtext)
                                .padding(.horizontal, 17)
                                .padding(.vertical, 20)
                                .allowsHitTesting(false)
                        }
                    }
                if isTooLong {
                    Text("有点太长了,控制在 2000 字以内")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbDanger)
                }
                Text("会自动附上:版本 \(AppVersion.display) · iOS \(UIDevice.current.systemVersion) · \(UIDevice.current.model)")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)

                BBPrimaryButton(
                    "提交",
                    isLoading: isSending,
                    isDisabled: trimmed.isEmpty || isTooLong
                ) {
                    Task { await submit() }
                }
            }
            .padding(20)
        }
        .bbPaperBackdrop()
        .scrollDismissesKeyboard(.interactively)
        .navigationTitle("意见反馈")
        .navigationBarTitleDisplayMode(.inline)
        // 二级页:push 进来时隐藏底部 Tab 栏(返回时 SwiftUI 自动恢复)。
        .toolbar(.hidden, for: .tabBar)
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
                    "os": "iOS \(UIDevice.current.systemVersion)",
                    "device": UIDevice.current.model,
                ]
            )
            onSubmitted()
            dismiss()
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("没提交成功,稍后再试", isError: true)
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
