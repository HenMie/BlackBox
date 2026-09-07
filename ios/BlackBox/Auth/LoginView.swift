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
    /// DEBUG 自定义服务器地址弹层。
    @State private var showServerSheet = false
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

                    #if DEBUG
                    // 自定义服务器地址(真机联调):显示当前生效地址,点按修改。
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
                    #endif
                }
                .padding(24)
            }
            .bbPaperBackdrop()
            .scrollDismissesKeyboard(.interactively)
            .onAppear { appeared = true }
            .navigationDestination(isPresented: $showRegister) {
                RegisterView()
            }
            #if DEBUG
            .sheet(isPresented: $showServerSheet) {
                ServerAddressSheet(currentCustom: appState.client.baseURL)
            }
            #endif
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

#if DEBUG
/// 自定义服务器地址弹层(DEBUG 真机联调):输入 / 校验 / 保存;
/// 保存后 RootView 监听 storageKey 重建 AppState,新地址即时生效。
private struct ServerAddressSheet: View {
    /// 当前已保存的自定义地址(预填用;无则留空)。
    let currentCustom: URL?

    @Environment(\.dismiss) private var dismiss
    @State private var address: String
    @State private var errorMessage: String?

    init(currentCustom: URL?) {
        self.currentCustom = currentCustom
        _address = State(initialValue: currentCustom?.absoluteString ?? "")
    }

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    TextField("https://mac.xxx.ts.net", text: $address)
                        .textContentType(.URL)
                        .keyboardType(.URL)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .accessibilityLabel("服务器地址")
                } header: {
                    Text("服务器地址")
                } footer: {
                    Text("真机联调时填 Mac 的可达地址:https 任意(如 tailscale serve 的 https://mac.xxx.ts.net),http 仅限局域网 IP / Tailscale 地址 / .local。清空保存即恢复默认。")
                }

                if let errorMessage {
                    Section {
                        Text(errorMessage)
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbDanger)
                    }
                }

                Section {
                    Button("恢复默认") {
                        CustomServerStore.clear()
                        dismiss()
                    }
                    .disabled(currentCustom == nil)
                }
            }
            .navigationTitle("服务器地址")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("取消") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("保存") { save() }
                }
            }
        }
        .presentationDetents([.medium])
    }

    private func save() {
        let trimmed = address.trimmingCharacters(in: .whitespacesAndNewlines)
        // 空输入 = 恢复默认(清除自定义地址)。
        if trimmed.isEmpty {
            CustomServerStore.clear()
            dismiss()
            return
        }
        do {
            let url = try CustomServerStore.validate(trimmed)
            CustomServerStore.save(url)
            dismiss()
        } catch {
            errorMessage = "地址不合法:支持 https 任意地址;http 仅限回环 / 私网地址(如 http://192.168.x.x:8080)"
        }
    }
}
#endif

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
