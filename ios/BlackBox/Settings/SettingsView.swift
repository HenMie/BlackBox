import SwiftUI
import Networking
import DesignSystem

/// P8 设置页(一期范围):账号(资料展示 / 编辑 / 身份管理〔仅多身份可见〕/ 退出登录)、
/// 通用(深色模式三档 + 显示消耗开关)、模型(当前模型只读)、
/// 关于(版本号 / 意见反馈 / 开发者调试〔仅 DEBUG 构建〕)。
/// 视觉走系统分组列表(HIG grouped list),不自绘卡片堆叠、不加装饰;
/// 设计语言只落在纸面背景、元信息 bbCaption 灰褐、tint 统一 bbAccent 三处。
struct SettingsView: View {
    /// 与 P9 共用同一份资料数据(避免重复拉取)。
    let profile: ProfileStore

    @Environment(AppState.self) private var appState

    /// 深色模式三档,RootView 读同一 key 全 App 生效。
    @AppStorage(AppearanceMode.storageKey) private var appearanceMode = AppearanceMode.system.rawValue
    /// 显示消耗开关(与聊天页 P4 同一个 key,默认关)。
    @AppStorage("bb.showTokenUsage") private var showTokenUsage = false

    @State private var showEditProfile = false
    @State private var showIdentityManagement = false
    @State private var showFeedback = false
    @State private var showDebug = false
    @State private var showBarkSettings = false
    @State private var showServerSheet = false
    @State private var modelTask: SocialModelTask?
    @State private var showTimezonePicker = false
    @State private var showLogoutConfirm = false
    @State private var showLogoutAllConfirm = false
    @State private var isSigningOut = false
    @State private var isSigningOutAll = false
    @State private var toast: BBToastMessage?

    /// 时区偏好(行 value 展示);启动同步逻辑见 AppState。
    @State private var timezoneSelection = TimezoneSelection.system

    /// 当前模型(只读):loading / loaded(nil=未配置) / failed(点按重试)。
    @State private var modelName: String??
    @State private var modelLoadFailed = false

    var body: some View {
        // 设置页走系统分组列表(HIG grouped list 就是正确答案),不自绘卡片堆叠;
        // 只做纸面背景、元信息 bbCaption 灰褐、tint 统一 bbAccent。
        List {
            accountSection
            generalSection
            modelSection
            aboutSection
        }
        .listStyle(.insetGrouped)
        .listRowBackground(Color.bbCard)
        .listRowSeparatorTint(Color.bbSeparator)
        .scrollContentBackground(.hidden)
        .bbPaperBackdrop()
        .tint(Color.bbAccent)
        .navigationTitle("设置")
        .navigationBarTitleDisplayMode(.inline)
        // 二级页:push 进来时隐藏底部 Tab 栏(返回时 SwiftUI 自动恢复)。
        .toolbar(.hidden, for: .tabBar)
        .task {
            timezoneSelection = TimezoneSelection.load()
            await loadModel()
        }
        .navigationDestination(isPresented: $showEditProfile) {
            ProfileEditView(store: profile)
        }
        .navigationDestination(isPresented: $showIdentityManagement) {
            IdentityManagementView()
        }
        .navigationDestination(isPresented: $showFeedback) {
            FeedbackFormView { toast = BBToastMessage("已提交,感谢反馈") }
        }
        .navigationDestination(isPresented: $showBarkSettings) {
            BarkSettingsView()
        }
        .navigationDestination(isPresented: $showTimezonePicker) {
            TimezonePickerView()
        }
        .navigationDestination(isPresented: $showDebug) {
            DebugView()
        }
        .sheet(item: $modelTask) { task in
            TaskModelView(task: task, client: appState.client, onSessionExpired: { appState.noteSessionExpired() })
        }
        .sheet(isPresented: $showServerSheet) {
            ServerAddressSheet(
                defaultURL: AppConfiguration.defaultEndpoint().url,
                savedRaw: UserDefaults.standard.string(forKey: ServerEndpointStore.lane.savedURLKey)
            )
        }
        .alert("退出登录?", isPresented: $showLogoutConfirm) {
            Button("退出登录", role: .destructive) {
                Task { await signOut() }
            }
            Button("取消", role: .cancel) {}
        } message: {
            Text("本地缓存的会话与消息会保留在这台设备上,重新登录后还在")
        }
        .alert("退出所有设备?", isPresented: $showLogoutAllConfirm) {
            Button("退出所有设备", role: .destructive) {
                Task { await signOutEverywhere() }
            }
            Button("取消", role: .cancel) {}
        } message: {
            Text("包括这台设备在内,所有已登录的设备都会退出,需要重新登录")
        }
        .bbToast($toast)
    }

    // MARK: - 账号

    private var accountSection: some View {
        Section("账号") {
            Button { showEditProfile = true } label: {
                HStack(spacing: 12) {
                    CharacterAvatarView(name: profile.username, avatarUrl: profile.avatarUrl, size: 44)
                    VStack(alignment: .leading, spacing: 2) {
                        Text(profile.username.isEmpty ? " " : profile.username)
                            .font(.bbListTitle)
                            .foregroundStyle(Color.bbInk)
                        Text(profile.email)
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                    }
                    Spacer()
                    Text("编辑")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbAccent)
                }
                .padding(.vertical, 4)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            // §3:身份管理入口仅多身份用户可见(单身份用户零噪音)。
            if appState.identity.showsIdentityUI {
                Button { showIdentityManagement = true } label: {
                    rowLabel("身份管理", systemImage: "person.2", showsChevron: true)
                }
                .buttonStyle(.plain)
            }
            Button { showLogoutAllConfirm = true } label: {
                rowLabel(
                    isSigningOutAll ? "正在退出…" : "退出所有设备",
                    systemImage: "rectangle.portrait.and.arrow.right",
                    isDestructive: true
                )
            }
            .buttonStyle(.plain)
            Button { showLogoutConfirm = true } label: {
                rowLabel(
                    isSigningOut ? "正在退出…" : "退出登录",
                    systemImage: "rectangle.portrait.and.arrow.right",
                    isDestructive: true
                )
            }
            .buttonStyle(.plain)
        }
    }

    /// 分组列表行标签:图标 + 标题 + 可选值 / 箭头(与 BBSettingsRow 同一视觉,
    /// 去掉卡片内边距,交给系统列表行)。破坏性行为标题与图标用陶红。
    private func rowLabel(
        _ title: String,
        systemImage: String,
        value: String? = nil,
        showsChevron: Bool = false,
        isDestructive: Bool = false
    ) -> some View {
        HStack(spacing: 12) {
            Image(systemName: systemImage)
                .font(.body.weight(.regular))
                .foregroundStyle(isDestructive ? Color.bbDanger : Color.bbSubtext)
                .frame(width: 22)
            Text(title)
                .font(.bbListTitle)
                .foregroundStyle(isDestructive ? Color.bbDanger : Color.bbInk)
            Spacer()
            if let value {
                Text(value)
                    .font(.bbCaption)
                    .monospacedDigit()
                    .foregroundStyle(Color.bbSubtext)
                    .lineLimit(1)
            }
            if showsChevron {
                Image(systemName: "chevron.right")
                    .font(.caption)
                    .foregroundStyle(Color.bbSubtext)
            }
        }
        .contentShape(Rectangle())
    }

    // MARK: - 通用

    private var generalSection: some View {
        Section("通用") {
            Picker(selection: $appearanceMode) {
                ForEach(AppearanceMode.allCases) { mode in
                    Text(mode.title).tag(mode.rawValue)
                }
            } label: {
                HStack(spacing: 12) {
                    Image(systemName: "moon")
                        .font(.body.weight(.regular))
                        .foregroundStyle(Color.bbSubtext)
                        .frame(width: 22)
                    Text("深色模式")
                        .font(.bbListTitle)
                        .foregroundStyle(Color.bbInk)
                }
            }
            .pickerStyle(.menu)

            Toggle(isOn: $showTokenUsage) {
                HStack(spacing: 12) {
                    Image(systemName: "sparkles")
                        .font(.body.weight(.regular))
                        .foregroundStyle(Color.bbSubtext)
                        .frame(width: 22)
                    Text("显示消耗")
                        .font(.bbListTitle)
                        .foregroundStyle(Color.bbInk)
                }
            }

            Button { showTimezonePicker = true } label: {
                rowLabel("时区", systemImage: "clock", value: timezoneSelection.displayTitle, showsChevron: true)
            }
            .buttonStyle(.plain)
            .accessibilityHint("动态发布和日记的本地时间按它对齐")

            Button { showBarkSettings = true } label: {
                rowLabel("Bark 推送", systemImage: "bell", value: "通知", showsChevron: true)
            }
            .buttonStyle(.plain)

            // 服务器地址:切换即重建 AppState(缓存与登录状态按服务器隔离)。
            Button { showServerSheet = true } label: {
                rowLabel(
                    "服务器",
                    systemImage: "server.rack",
                    value: appState.client.baseURL.host() ?? appState.client.baseURL.absoluteString,
                    showsChevron: true
                )
            }
            .buttonStyle(.plain)
            .accessibilityHint("换服务器后需要重新登录,本地缓存按服务器分开保存")
        }
    }

    // MARK: - 模型(只读)

    private var modelSection: some View {
        Section("模型") {
            if modelLoadFailed {
                Button {
                    Task { await loadModel() }
                } label: {
                    rowLabel("当前模型", systemImage: "cpu", value: "没加载出来,点这里重试")
                }
                .buttonStyle(.plain)
            } else {
                rowLabel("当前模型", systemImage: "cpu", value: modelValue)
            }
            ForEach(SocialModelTask.allCases) { task in
                Button { modelTask = task } label: {
                    rowLabel(task.title, systemImage: task == .diary ? "book.closed" : "bubble.left.and.bubble.right", showsChevron: true)
                }
                .buttonStyle(.plain)
            }
        }
    }

    private var modelValue: String {
        guard let modelName else { return "加载中…" }
        return modelName ?? "未配置"
    }

    // MARK: - 关于

    private var aboutSection: some View {
        Section("关于") {
            rowLabel("版本", systemImage: "info.circle", value: AppVersion.display)
            Button { showFeedback = true } label: {
                rowLabel("意见反馈", systemImage: "envelope", showsChevron: true)
            }
            .buttonStyle(.plain)
#if DEBUG
            Button { showDebug = true } label: {
                rowLabel("开发者调试", systemImage: "wrench.and.screwdriver", showsChevron: true)
            }
            .buttonStyle(.plain)
#endif
        }
    }

    // MARK: - 动作

    private func loadModel() async {
        modelLoadFailed = false
        modelName = nil
        do {
            let settings = try await appState.client.currentChatModel()
            modelName = .some(settings.effectivePresetName ?? settings.model)
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            modelLoadFailed = true
        }
    }

    private func signOut() async {
        guard !isSigningOut else { return }
        isSigningOut = true
        defer { isSigningOut = false }
        do {
            try await appState.signOut()
        } catch {
            toast = BBToastMessage("退出未完成: \(error.localizedDescription)", isError: true)
        }
    }

    /// 退出所有设备:请求在飞时禁用重复进入;成功与 401 都会清理本机
    /// (client 层语义),网络等瞬时错误保留本机会话,toast 提示重试。
    private func signOutEverywhere() async {
        guard !isSigningOutAll else { return }
        isSigningOutAll = true
        defer { isSigningOutAll = false }
        do {
            try await appState.signOutEverywhere()
        } catch {
            toast = BBToastMessage("操作没成功,检查网络后稍后再试")
        }
    }
}

#Preview("浅色") {
    NavigationStack {
        SettingsView(profile: ProfileStore(client: AppState().client, onSessionExpired: {}))
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    NavigationStack {
        SettingsView(profile: ProfileStore(client: AppState().client, onSessionExpired: {}))
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.dark)
}
