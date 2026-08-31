import SwiftUI
import Networking
import DesignSystem

/// P1 登录页:邮箱 + 密码;错误行内提示;登录成功记住邮箱下次预填。
struct LoginView: View {
    /// F8:登录态失效被退回时顶部多一行说明。
    let sessionExpired: Bool

    @Environment(AppState.self) private var appState
    @State private var email: String
    @State private var password = ""
    @State private var isLoading = false
    @State private var errorMessage: String?
    @State private var showRegister = false

    init(sessionExpired: Bool, prefilledEmail: String? = nil) {
        self.sessionExpired = sessionExpired
        _email = State(initialValue: prefilledEmail ?? "")
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 20) {
                    if sessionExpired {
                        Label(
                            AuthErrorMapper.sessionExpiredMessage(revocationCode: appState.sessionRevocationCode),
                            systemImage: "info.circle"
                        )
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                            .padding(.top, 8)
                    }

                    Text("欢迎回来")
                        .font(.bbLargeTitle)
                        .foregroundStyle(Color.bbInk)
                        .padding(.top, sessionExpired ? 8 : 32)

                    VStack(spacing: 12) {
                        TextField("邮箱", text: $email)
                            .textContentType(.emailAddress)
                            .keyboardType(.emailAddress)
                            .textInputAutocapitalization(.never)
                            .autocorrectionDisabled()
                            .bbAuthField()
                        SecureField("密码", text: $password)
                            .textContentType(.password)
                            .bbAuthField()
                    }
                    // B1:加载中禁用整个表单(输入框也禁用),避免请求在飞时改动。
                    .disabled(isLoading)

                    if let errorMessage {
                        BBInlineError(errorMessage)
                    }

                    BBPrimaryButton("登录", isLoading: isLoading, isDisabled: !isFormValid) {
                        Task { await login() }
                    }

                    Button("没有账号?注册") { showRegister = true }
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbAccent)
                        .frame(maxWidth: .infinity)
                        .disabled(isLoading)
                }
                .padding(24)
            }
            .background(Color.bbBackground.ignoresSafeArea())
            .scrollDismissesKeyboard(.interactively)
            .navigationDestination(isPresented: $showRegister) {
                RegisterView()
            }
        }
    }

    private var isFormValid: Bool {
        isEmailValid && !password.isEmpty
    }

    private var isEmailValid: Bool {
        let trimmed = email.trimmingCharacters(in: .whitespacesAndNewlines)
        return trimmed.wholeMatch(of: /[^\s@]+@[^\s@]+\.[^\s@]+/) != nil
    }

    private func login() async {
        guard !isLoading else { return }
        isLoading = true
        errorMessage = nil
        defer { isLoading = false }

        let normalizedEmail = email.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        do {
            try await appState.client.login(email: normalizedEmail, password: password)
            appState.didLogin(email: normalizedEmail)
        } catch {
            errorMessage = AuthErrorMapper.loginMessage(for: error)
        }
    }
}

#Preview("浅色") {
    LoginView(sessionExpired: false)
        .environment(AppState())
        .preferredColorScheme(.light)
}

#Preview("深色 · 过期退回") {
    LoginView(sessionExpired: true, prefilledEmail: "someone@example.com")
        .environment(AppState())
        .preferredColorScheme(.dark)
}
