import SwiftUI
import Networking
import DesignSystem

/// P2 注册页:邮箱 + 密码 + 用户名一次填完;注册成功即登录(F1)。
struct RegisterView: View {
    /// 密码最短长度,对齐后端校验(rust/crates/api-shell/src/public_api/auth.rs:< 8 拒绝 422)。
    private static let minPasswordLength = 8

    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var email = ""
    @State private var password = ""
    @State private var username = ""
    @State private var isLoading = false
    @State private var errorMessage: String?
    /// 区块错落入场标记(首次出现时置真,减弱动效下瞬时到位)。
    private enum Field: Hashable {
        case email
        case password
        case username
    }

    @State private var appeared = false
    @FocusState private var focusedField: Field?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                // 品牌落款:顶部极淡 ✦(签名纪律:淡、小,不做主视觉)。
                Text("✦")
                    .font(.title2)
                    .foregroundStyle(Color.bbAccent.opacity(0.18))
                    .frame(maxWidth: .infinity)
                    .padding(.top, 8)
                    .accessibilityHidden(true)
                    .bbStaggeredEntrance(appeared: appeared, order: 0, reduceMotion: reduceMotion)

                Text("创建账号")
                    .font(.bbLargeTitle)
                    .foregroundStyle(Color.bbInk)
                    .accessibilityAddTraits(.isHeader)
                    .bbStaggeredEntrance(appeared: appeared, order: 1, reduceMotion: reduceMotion)

                VStack(alignment: .leading, spacing: 12) {
                    TextField("邮箱", text: $email)
                        .textContentType(.emailAddress)
                        .keyboardType(.emailAddress)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .focused($focusedField, equals: .email)
                        .submitLabel(.next)
                        .onSubmit { focusedField = .password }
                        .bbAuthField()
                    VStack(alignment: .leading, spacing: 6) {
                        BBPasswordField(
                            title: "密码",
                            text: $password,
                            contentType: .newPassword,
                            submitLabel: .next
                        ) {
                            focusedField = .username
                        }
                        .focused($focusedField, equals: .password)
                        Text("至少 \(Self.minPasswordLength) 位；请牢记密码，暂不支持找回")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                            .padding(.horizontal, 4)
                    }
                    TextField("你的称呼（TA 会这样叫你）", text: $username)
                        .textContentType(.nickname)
                        .focused($focusedField, equals: .username)
                        .submitLabel(.go)
                        .onSubmit {
                            if isFormFilled { Task { await register() } }
                        }
                        .bbAuthField()
                        .accessibilityLabel("你的称呼")
                }
                // B1:加载中禁用整个表单(输入框也禁用),避免请求在飞时改动。
                .disabled(isLoading)
                .bbStaggeredEntrance(appeared: appeared, order: 2, reduceMotion: reduceMotion)

                if let errorMessage {
                    BBInlineError(errorMessage)
                }

                BBPrimaryButton("注册", isLoading: isLoading, isDisabled: !isFormFilled) {
                    focusedField = nil
                    Task { await register() }
                }
                .bbStaggeredEntrance(appeared: appeared, order: 3, reduceMotion: reduceMotion)

                Button {
                    dismiss()
                } label: {
                    Text("已有账号？登录")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbAccent)
                        .frame(maxWidth: .infinity, minHeight: 44)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .disabled(isLoading)
                .bbStaggeredEntrance(appeared: appeared, order: 4, reduceMotion: reduceMotion)
            }
            .padding(24)
            .bbReadableWidth(520)
        }
        .bbPaperBackdrop()
        .scrollDismissesKeyboard(.interactively)
        .onAppear { appeared = true }
        .navigationBarTitleDisplayMode(.inline)
    }

    private var isFormFilled: Bool {
        !email.isEmpty && !password.isEmpty && !username.isEmpty
    }

    private var isEmailValid: Bool {
        let trimmed = email.trimmingCharacters(in: .whitespacesAndNewlines)
        return trimmed.wholeMatch(of: /[^\s@]+@[^\s@]+\.[^\s@]+/) != nil
    }

    private func register() async {
        guard !isLoading else { return }
        errorMessage = nil

        // 行内校验:邮箱格式 / 密码最短长度(具体规则)/ 用户名非空
        guard isEmailValid else {
            errorMessage = "邮箱格式好像不对"
            return
        }
        guard password.count >= Self.minPasswordLength else {
            errorMessage = "密码至少 \(Self.minPasswordLength) 位"
            return
        }
        let trimmedUsername = username.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmedUsername.isEmpty else {
            errorMessage = "给自己起个名字吧"
            return
        }

        isLoading = true
        defer { isLoading = false }

        let normalizedEmail = email.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        do {
            _ = try await appState.client.register(
                email: normalizedEmail,
                password: password,
                username: trimmedUsername
            )
            // F1:注册成功即登录,直接进主界面(按钮保持加载态，不闪启动页)。
            await appState.completeLogin(email: normalizedEmail)
        } catch {
            errorMessage = AuthErrorMapper.registerMessage(for: error)
        }
    }
}

#Preview("浅色") {
    NavigationStack {
        RegisterView()
            .environment(AppState())
    }
    .preferredColorScheme(.light)
}

#Preview("深色") {
    NavigationStack {
        RegisterView()
            .environment(AppState())
    }
    .preferredColorScheme(.dark)
}
