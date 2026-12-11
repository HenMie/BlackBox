import SwiftUI
import Networking
import DesignSystem

/// 自助修改密码页：校验当前密码与新密码后换发新会话并退出其他设备。
struct ChangePasswordView: View {
    private static let minPasswordLength = 8

    var onChanged: () -> Void = {}

    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss

    private enum Field: Hashable {
        case current
        case next
        case confirm
    }

    @State private var currentPassword = ""
    @State private var newPassword = ""
    @State private var confirmPassword = ""
    @State private var isSubmitting = false
    @State private var errorMessage: String?
    @State private var savedFeedbackCount = 0
    @FocusState private var focusedField: Field?

    private var isFormFilled: Bool {
        !currentPassword.isEmpty && !newPassword.isEmpty && !confirmPassword.isEmpty
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                Text("修改密码后，其他已登录设备会自动退出，本机将继续保持登录。")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)

                VStack(alignment: .leading, spacing: 12) {
                    BBPasswordField(
                        title: "当前密码",
                        text: $currentPassword,
                        contentType: .password,
                        submitLabel: .next
                    ) {
                        focusedField = .next
                    }
                    .focused($focusedField, equals: .current)

                    VStack(alignment: .leading, spacing: 6) {
                        BBPasswordField(
                            title: "新密码",
                            text: $newPassword,
                            contentType: .newPassword,
                            submitLabel: .next
                        ) {
                            focusedField = .confirm
                        }
                        .focused($focusedField, equals: .next)

                        Text("至少 \(Self.minPasswordLength) 位；请妥善保管新密码")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                            .padding(.horizontal, 4)
                    }

                    BBPasswordField(
                        title: "确认新密码",
                        text: $confirmPassword,
                        contentType: .newPassword,
                        submitLabel: .go
                    ) {
                        if isFormFilled { Task { await submit() } }
                    }
                    .focused($focusedField, equals: .confirm)
                }
                .disabled(isSubmitting)

                if let errorMessage {
                    BBInlineError(errorMessage)
                }

                BBPrimaryButton(
                    "确认修改",
                    isLoading: isSubmitting,
                    isDisabled: !isFormFilled
                ) {
                    focusedField = nil
                    Task { await submit() }
                }
            }
            .padding(24)
            .bbReadableWidth(520)
        }
        .bbPaperBackdrop()
        .scrollDismissesKeyboard(.interactively)
        .navigationTitle("修改密码")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar(.hidden, for: .tabBar)
        .interactiveDismissDisabled(isSubmitting)
        .sensoryFeedback(.success, trigger: savedFeedbackCount)
    }

    private func submit() async {
        guard !isSubmitting else { return }
        errorMessage = nil

        guard newPassword.count >= Self.minPasswordLength else {
            errorMessage = "新密码至少 \(Self.minPasswordLength) 位"
            return
        }
        guard newPassword == confirmPassword else {
            errorMessage = "两次输入的新密码不一致"
            return
        }
        guard newPassword != currentPassword else {
            errorMessage = "新密码不能与当前密码相同"
            return
        }

        isSubmitting = true
        defer { isSubmitting = false }

        do {
            try await appState.client.changePassword(
                currentPassword: currentPassword,
                newPassword: newPassword
            )
            savedFeedbackCount += 1
            onChanged()
            dismiss()
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch let apiError as APIError {
            errorMessage = apiError.userFacingMessage
        } catch {
            errorMessage = "修改密码未成功，请稍后再试"
        }
    }
}

#Preview("浅色") {
    NavigationStack {
        ChangePasswordView()
    }
    .environment(AppState())
    .preferredColorScheme(.light)
}

#Preview("深色") {
    NavigationStack {
        ChangePasswordView()
    }
    .environment(AppState())
    .preferredColorScheme(.dark)
}
