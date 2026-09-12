import SwiftUI
import Networking
import DesignSystem

/// P1 登录页:邮箱 + 密码;错误行内提示;登录成功记住邮箱下次预填。
struct LoginView: View {
    /// F8:登录态失效被退回时顶部多一行说明。
    let sessionExpired: Bool

    @Environment(AppState.self) private var appState
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var email: String
    @State private var password = ""
    @State private var isLoading = false
    @State private var errorMessage: String?
    @State private var showRegister = false
    /// 服务器地址弹层(Dev 真机联调改地址;Prod 里日常入口在设置页)。
    @State private var showServerSheet = false
    /// 登录页改服务器地址前的已保存值(弹层预填用,与 RootView 同一存储键)。
    @AppStorage(ServerEndpointStore.lane.savedURLKey) private var savedServerURL: String?
    /// 区块错落入场标记(首次出现时置真,减弱动效下瞬时到位)。
    @State private var appeared = false

    init(sessionExpired: Bool, prefilledEmail: String? = nil) {
        self.sessionExpired = sessionExpired
        _email = State(initialValue: prefilledEmail ?? "")
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 20) {
                    // 品牌落款:顶部极淡 ✦(签名纪律:淡、小,不做主视觉)。
                    Text("✦")
                        .font(.system(size: 22))
                        .foregroundStyle(Color.bbAccent.opacity(0.18))
                        .frame(maxWidth: .infinity)
                        .padding(.top, 24)
                        .accessibilityHidden(true)
                        .bbStaggeredEntrance(appeared: appeared, order: 0, reduceMotion: reduceMotion)

                    if sessionExpired {
                        Label(
                            AuthErrorMapper.sessionExpiredMessage(revocationCode: appState.sessionRevocationCode),
                            systemImage: "info.circle"
                        )
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                    }

                    Text("欢迎回来")
                        .font(.bbLargeTitle)
                        .foregroundStyle(Color.bbInk)
                        .bbStaggeredEntrance(appeared: appeared, order: 1, reduceMotion: reduceMotion)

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
                    .bbStaggeredEntrance(appeared: appeared, order: 2, reduceMotion: reduceMotion)

                    if let errorMessage {
                        BBInlineError(errorMessage)
                    }

                    BBPrimaryButton("登录", isLoading: isLoading, isDisabled: !isFormValid) {
                        Task { await login() }
                    }
                    .bbStaggeredEntrance(appeared: appeared, order: 3, reduceMotion: reduceMotion)

                    Button("没有账号?注册") { showRegister = true }
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbAccent)
                        .frame(maxWidth: .infinity)
                        .disabled(isLoading)
                        .bbStaggeredEntrance(appeared: appeared, order: 4, reduceMotion: reduceMotion)

                    // 自定义服务器地址:显示当前生效地址,点按修改(保存后重建 AppState 即时生效)。
                    Button { showServerSheet = true } label: {
                        HStack(spacing: 4) {
                            Image(systemName: "server.rack")
                                .font(.caption)
                            Text("服务器:\(appState.client.baseURL.host() ?? appState.client.baseURL.absoluteString)")
                                .font(.bbCaption)
                                .fixedSize(horizontal: false, vertical: true)
                        }
                        .foregroundStyle(Color.bbInk)
                    }
                    .buttonStyle(.plain)
                    .frame(maxWidth: .infinity)
                    .padding(.top, 4)
                    .bbStaggeredEntrance(appeared: appeared, order: 5, reduceMotion: reduceMotion)
                    .accessibilityLabel("自定义服务器地址,点按修改")
                }
                .padding(24)
            }
            .bbPaperBackdrop()
            .scrollDismissesKeyboard(.interactively)
            .onAppear { appeared = true }
            .navigationDestination(isPresented: $showRegister) {
                RegisterView()
            }
            .sheet(isPresented: $showServerSheet) {
                ServerAddressSheet(
                    defaultURL: AppConfiguration.defaultEndpoint().url,
                    savedRaw: savedServerURL
                )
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
