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
    @State private var allowPublicRegistration = true
    /// 服务器地址弹层(Dev 真机联调改地址;Prod 里日常入口在设置页)。
    @State private var showServerSheet = false
    /// 登录页改服务器地址前的已保存值(弹层预填用,与 RootView 同一存储键)。
    @AppStorage(ServerEndpointStore.lane.savedURLKey) private var savedServerURL: String?
    /// 区块错落入场标记(首次出现时置真,减弱动效下瞬时到位)。
    private enum Field: Hashable {
        case email
        case password
    }

    @State private var appeared = false
    @FocusState private var focusedField: Field?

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
                        .font(.title2)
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

                    if let signOutError = appState.signOutError {
                        BBInlineError(signOutError)
                    }

                    Text("登录黑匣子")
                        .font(.bbLargeTitle)
                        .foregroundStyle(Color.bbInk)
                        .accessibilityAddTraits(.isHeader)
                        .bbStaggeredEntrance(appeared: appeared, order: 1, reduceMotion: reduceMotion)

                    VStack(spacing: 12) {
                        TextField("邮箱", text: $email)
                            .textContentType(.emailAddress)
                            .keyboardType(.emailAddress)
                            .textInputAutocapitalization(.never)
                            .autocorrectionDisabled()
                            .focused($focusedField, equals: .email)
                            .submitLabel(.next)
                            .onSubmit { focusedField = .password }
                            .bbAuthField()
                        BBPasswordField(
                            title: "密码",
                            text: $password,
                            contentType: .password,
                            submitLabel: .go
                        ) {
                            if isFormFilled { Task { await login() } }
                        }
                        .focused($focusedField, equals: .password)
                    }
                    // B1:加载中禁用整个表单(输入框也禁用),避免请求在飞时改动。
                    .disabled(isLoading)
                    .bbStaggeredEntrance(appeared: appeared, order: 2, reduceMotion: reduceMotion)

                    if let errorMessage {
                        BBInlineError(errorMessage)
                    }

                    BBPrimaryButton("登录", isLoading: isLoading, isDisabled: !isFormFilled) {
                        focusedField = nil
                        Task { await login() }
                    }
                    .bbStaggeredEntrance(appeared: appeared, order: 3, reduceMotion: reduceMotion)

                    if allowPublicRegistration {
                        Button {
                            showRegister = true
                        } label: {
                            Text("没有账号？注册")
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbAccent)
                                .frame(maxWidth: .infinity, minHeight: 44)
                                .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .disabled(isLoading)
                        .bbStaggeredEntrance(appeared: appeared, order: 4, reduceMotion: reduceMotion)
                    } else {
                        Text("当前未开放公开注册，请联系管理员创建账号")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                            .multilineTextAlignment(.center)
                            .frame(maxWidth: .infinity, minHeight: 44)
                            .bbStaggeredEntrance(appeared: appeared, order: 4, reduceMotion: reduceMotion)
                    }

                    // 自定义服务器地址:显示当前生效地址(含非默认端口),点按修改。
                    let serverHost = Self.displayServerHost(for: appState.client.baseURL)
                    Button { showServerSheet = true } label: {
                        HStack(spacing: 4) {
                            Image(systemName: "server.rack")
                                .font(.caption)
                                .accessibilityHidden(true)
                            Text("服务器：\(serverHost)")
                                .font(.bbCaption)
                                .fixedSize(horizontal: false, vertical: true)
                        }
                        .foregroundStyle(isLoading ? Color.bbSubtext : Color.bbInk)
                        .frame(maxWidth: .infinity, minHeight: 44)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .disabled(isLoading)
                    .bbStaggeredEntrance(appeared: appeared, order: 5, reduceMotion: reduceMotion)
                    .accessibilityIdentifier("自定义服务器地址,点按修改")
                    .accessibilityLabel("当前服务器：\(serverHost)")
                    .accessibilityHint("点按修改服务器地址")
                }
                .padding(24)
                .bbReadableWidth(520)
            }
            .bbPaperBackdrop()
            .scrollDismissesKeyboard(.interactively)
            .onAppear { appeared = true }
            .task(id: appState.client.baseURL) {
                await loadRegistrationStatus()
            }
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

    private var isFormFilled: Bool {
        !email.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty && !password.isEmpty
    }

    private var isEmailValid: Bool {
        let trimmed = email.trimmingCharacters(in: .whitespacesAndNewlines)
        return trimmed.wholeMatch(of: /[^\s@]+@[^\s@]+\.[^\s@]+/) != nil
    }

    private static func displayServerHost(for url: URL) -> String {
        guard let host = url.host() else { return url.absoluteString }
        if let port = url.port {
            let isDefaultPort = (url.scheme == "https" && port == 443) || (url.scheme == "http" && port == 80)
            return isDefaultPort ? host : "\(host):\(port)"
        }
        return host
    }

    private func loadRegistrationStatus() async {
        do {
            let status = try await appState.client.registerStatus()
            allowPublicRegistration = status.allowPublicRegistration
        } catch {
            // 探测失败不阻断登录或注册入口，交由注册页提交时按服务端响应处理。
            allowPublicRegistration = true
        }
    }

    private func login() async {
        guard !isLoading else { return }
        errorMessage = nil
        guard isEmailValid else {
            errorMessage = "邮箱格式好像不对"
            return
        }
        isLoading = true
        defer { isLoading = false }

        let normalizedEmail = email.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        do {
            try await appState.client.login(email: normalizedEmail, password: password)
            await appState.completeLogin(email: normalizedEmail)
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
