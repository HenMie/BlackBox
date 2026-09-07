import SwiftUI
import DesignSystem

/// 「告诉 TA 要记住的事」提交弹层(P7 记忆页入口):
/// 多行输入 + trim 后非空且 ≤ 4000 字符才可提交;来源身份取当前身份,
/// retain 是异步的,受理后即 dismiss,列表延迟刷新由 MemoryListStore 负责。
struct ManualMemorySheet: View {
    static let maxLength = 4000

    /// 提交回调:参数为 trim 后的内容,返回是否已被受理(受理才 dismiss)。
    var onSubmit: (String) async -> Bool

    @Environment(\.dismiss) private var dismiss
    @State private var text = ""
    @State private var isSubmitting = false

    private var trimmed: String {
        text.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var isOverLimit: Bool {
        text.count > Self.maxLength
    }

    private var canSubmit: Bool {
        !trimmed.isEmpty && !isOverLimit && !isSubmitting
    }

    var body: some View {
        NavigationStack {
            VStack(spacing: 8) {
                TextEditor(text: $text)
                    .font(.bbMessage)
                    .padding(8)
                    .scrollContentBackground(.hidden)
                    .background(
                        Color.bbCard,
                        in: RoundedRectangle(cornerRadius: 12, style: .continuous)
                    )
                    .overlay {
                        // 暖白输入卡在纸面上的发丝线,与卡片同一笔法。
                        RoundedRectangle(cornerRadius: 12, style: .continuous)
                            .stroke(Color.bbSeparator, lineWidth: 0.5)
                    }
                    .overlay(alignment: .topLeading) {
                        if text.isEmpty {
                            Text("比如:我不吃香菜,生日是 3 月 12 日…")
                                .font(.bbMessage)
                                .foregroundStyle(Color.bbSubtext)
                                .padding(.horizontal, 13)
                                .padding(.vertical, 16)
                                .allowsHitTesting(false)
                        }
                    }
                // 字数提示保持轻:临近上限才出现,超限标红并禁提交。
                if text.count > Self.maxLength - 300 {
                    Text(isOverLimit ? "超出 \(text.count - Self.maxLength) 字" : "还可写 \(Self.maxLength - text.count) 字")
                        .font(.bbCaption)
                        .monospacedDigit()
                        .foregroundStyle(isOverLimit ? Color.bbDanger : Color.bbSubtext)
                        .frame(maxWidth: .infinity, alignment: .trailing)
                        .padding(.horizontal, 16)
                        .padding(.bottom, 8)
                }
            }
            .bbPaperBackdrop()
            .navigationTitle("告诉 TA 要记住的事")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("取消") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("告诉 TA") { submit() }
                        .foregroundStyle(Color.bbAccent)
                        .disabled(!canSubmit)
                }
            }
        }
    }

    private func submit() {
        guard canSubmit else { return }
        isSubmitting = true
        Task {
            let accepted = await onSubmit(trimmed)
            isSubmitting = false
            if accepted { dismiss() }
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
