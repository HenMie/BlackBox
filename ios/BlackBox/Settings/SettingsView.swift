import SwiftUI
import Networking
import DesignSystem

/// 设置页：账号（个人资料 / 多身份）、通用、模型、退出（底部独立分组）。
struct SettingsView: View {
    private enum ModelRowState: Equatable {
        case loading
        case loaded(String)
        case failed
    }

    let profile: ProfileStore

    @Environment(AppState.self) private var appState
    @ScaledMetric(relativeTo: .body) private var iconColumnWidth: CGFloat = 22

    @AppStorage(AppearanceMode.storageKey) private var appearanceMode = AppearanceMode.system.rawValue
    @AppStorage("bb.showTokenUsage") private var showTokenUsage = false

    @State private var showEditProfile = false
    @State private var showIdentityManagement = false
    @State private var showChangePassword = false
    @State private var showBarkSettings = false
    @State private var showServerSheet = false
    @State private var modelTask: SocialModelTask?
    @State private var showTimezonePicker = false
    @State private var showMediaGallery = false
    @State private var isUpdatingTimestampFormat = false
    @State private var displaySettingsRevision = 0
    @State private var showLogoutConfirm = false
    @State private var showLogoutAllConfirm = false
    @State private var isSigningOut = false
    @State private var isSigningOutAll = false
    @State private var toast: BBToastMessage?

    @State private var timezoneSelection = TimezoneSelection.system
    @State private var barkEnabled: Bool?
    @State private var modelStates: [SocialModelTask: ModelRowState] = [:]

    var body: some View {
        List {
            accountSection
            generalSection
            modelSection
            signOutSection
        }
        .listStyle(.insetGrouped)
        .scrollContentBackground(.hidden)
        .bbPaperBackdrop()
        .tint(Color.bbAccent)
        .navigationTitle("设置")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar(.hidden, for: .tabBar)
        .refreshable {
            timezoneSelection = TimezoneSelection.load()
            await refreshRemoteState()
        }
        .task {
            timezoneSelection = TimezoneSelection.load()
            await refreshRemoteState()
        }
        .navigationDestination(isPresented: $showEditProfile) {
            ProfileEditView(store: profile)
        }
        .navigationDestination(isPresented: $showIdentityManagement) {
            IdentityManagementView()
        }
        .navigationDestination(isPresented: $showChangePassword) {
            ChangePasswordView {
                toast = BBToastMessage("密码已修改，其他设备已退出登录")
            }
        }
        .navigationDestination(isPresented: $showBarkSettings) {
            BarkSettingsView()
                .onDisappear {
                    Task { await loadBarkStatus() }
                }
        }
        .navigationDestination(isPresented: $showTimezonePicker) {
            TimezonePickerView { warning in
                toast = BBToastMessage(warning, isError: false)
            }
            .onDisappear {
                timezoneSelection = TimezoneSelection.load()
            }
        }
        .navigationDestination(isPresented: $showMediaGallery) {
            MediaGalleryView(store: MediaGalleryStore(
                client: appState.client,
                onInvalidateImage: { mediaId in
                    appState.avatarImages.invalidate(avatarUrl: appState.client.mediaURL(forMediaId: mediaId).absoluteString)
                },
                onSessionExpired: { appState.noteSessionExpired() }
            ))
        }
        .sheet(item: $modelTask, onDismiss: {
            Task { await loadModels() }
        }) { task in
            TaskModelView(task: task, client: appState.client, onSessionExpired: { appState.noteSessionExpired() })
        }
        .sheet(isPresented: $showServerSheet) {
            ServerAddressSheet(
                defaultURL: AppConfiguration.defaultEndpoint().url,
                savedRaw: UserDefaults.standard.string(forKey: ServerEndpointStore.lane.savedURLKey)
            )
        }
        .alert("退出登录？", isPresented: $showLogoutConfirm) {
            Button("退出登录", role: .destructive) {
                Task { await signOut() }
            }
            Button("取消", role: .cancel) {}
        } message: {
            Text("本地缓存的对话与消息会保留在这台设备上，重新登录后还在。")
        }
        .alert("退出所有设备？", isPresented: $showLogoutAllConfirm) {
            Button("退出所有设备", role: .destructive) {
                Task { await signOutEverywhere() }
            }
            Button("取消", role: .cancel) {}
        } message: {
            Text("包括这台设备在内，所有已登录的设备都会退出，需要重新登录。")
        }
        .bbToast($toast)
    }

    // MARK: - 账号

    private var accountSection: some View {
        let display = ProfileIdentityDisplay.resolve(
            current: appState.identity.current,
            fallbackUsername: profile.username,
            fallbackAvatarUrl: profile.avatarUrl
        )
        let displayName = display.name
        let displayAvatarUrl = display.avatarUrl

        return Section("账号") {
            Button { showEditProfile = true } label: {
                HStack(spacing: 12) {
                    CharacterAvatarView(name: displayName, avatarUrl: displayAvatarUrl, size: 44)
                        .accessibilityHidden(true)
                    VStack(alignment: .leading, spacing: 2) {
                        Text(displayName.isEmpty ? " " : displayName)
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
                .frame(minHeight: 44)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .listRowBackground(Color.bbCard)
            .listRowSeparatorTint(Color.bbSeparator)

            Button { showIdentityManagement = true } label: {
                rowLabel(
                    "多身份",
                    systemImage: "person.2",
                    value: "\(appState.identity.identities.count) 个",
                    showsChevron: true
                )
            }
            .buttonStyle(.plain)
            .listRowBackground(Color.bbCard)
            .listRowSeparatorTint(Color.bbSeparator)

            Button { showChangePassword = true } label: {
                rowLabel(
                    "修改密码",
                    systemImage: "key",
                    showsChevron: true
                )
            }
            .buttonStyle(.plain)
            .listRowBackground(Color.bbCard)
            .listRowSeparatorTint(Color.bbSeparator)
        }
    }

    private func rowLabel(
        _ title: String,
        systemImage: String,
        value: String? = nil,
        showsChevron: Bool = false,
        isDestructive: Bool = false,
        isErrorValue: Bool = false
    ) -> some View {
        HStack(spacing: 12) {
            Image(systemName: systemImage)
                .font(.body.weight(.regular))
                .foregroundStyle(isDestructive ? Color.bbDanger : Color.bbSubtext)
                .frame(width: iconColumnWidth)
                .accessibilityHidden(true)
            Text(title)
                .font(.bbListTitle)
                .foregroundStyle(isDestructive ? Color.bbDanger : Color.bbInk)
            Spacer(minLength: 8)
            if let value {
                Text(value)
                    .font(.bbCaption)
                    .monospacedDigit()
                    .foregroundStyle(isErrorValue ? Color.bbDanger : Color.bbSubtext)
                    .multilineTextAlignment(.trailing)
                    .lineLimit(2)
            }
            if showsChevron {
                Image(systemName: "chevron.right")
                    .font(.caption)
                    .foregroundStyle(Color.bbSubtext)
                    .accessibilityHidden(true)
            }
        }
        .frame(minHeight: 44)
        .contentShape(Rectangle())
    }

    // MARK: - 通用

    private var barkStatusText: String {
        switch barkEnabled {
        case true: "已开启"
        case false: "未开启"
        case nil: "Bark 提醒"
        }
    }

    private var serverDisplayValue: String {
        let url = appState.client.baseURL
        if let host = url.host() {
            if let port = url.port {
                return "\(host):\(port)"
            }
            return host
        }
        return url.absoluteString
    }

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
                        .frame(width: iconColumnWidth)
                        .accessibilityHidden(true)
                    Text("深色模式")
                        .font(.bbListTitle)
                        .foregroundStyle(Color.bbInk)
                }
                .frame(minHeight: 44)
            }
            .pickerStyle(.menu)
            .listRowBackground(Color.bbCard)
            .listRowSeparatorTint(Color.bbSeparator)

            Toggle(isOn: $showTokenUsage) {
                HStack(spacing: 12) {
                    Image(systemName: "sparkles")
                        .font(.body.weight(.regular))
                        .foregroundStyle(Color.bbSubtext)
                        .frame(width: iconColumnWidth)
                        .accessibilityHidden(true)
                    VStack(alignment: .leading, spacing: 2) {
                        Text("消息下方显示用量")
                            .font(.bbListTitle)
                            .foregroundStyle(Color.bbInk)
                        Text("在 TA 的回复下方显示本次 Token 消耗")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                    }
                }
                .frame(minHeight: 44)
            }
            .listRowBackground(Color.bbCard)
            .listRowSeparatorTint(Color.bbSeparator)

            Picker(selection: chatTimestampFormatBinding) {
                ForEach(ChatTimestampFormat.allCases) { format in
                    Text("\(format.title)（\(format.previewExample(timeZone: appState.timezoneSelection.timeZone))）")
                        .tag(format)
                }
            } label: {
                HStack(spacing: 12) {
                    Image(systemName: "text.badge.checkmark")
                        .font(.body.weight(.regular))
                        .foregroundStyle(Color.bbSubtext)
                        .frame(width: iconColumnWidth)
                        .accessibilityHidden(true)
                    VStack(alignment: .leading, spacing: 2) {
                        Text("聊天时间显示")
                            .font(.bbListTitle)
                            .foregroundStyle(Color.bbInk)
                        Text(selectedChatTimestampFormat.previewExample(timeZone: appState.timezoneSelection.timeZone))
                            .font(.bbCaption)
                            .monospacedDigit()
                            .foregroundStyle(Color.bbSubtext)
                    }
                }
                .frame(minHeight: 44)
            }
            .pickerStyle(.menu)
            .disabled(isUpdatingTimestampFormat)
            .listRowBackground(Color.bbCard)
            .listRowSeparatorTint(Color.bbSeparator)

            Button { showMediaGallery = true } label: {
                rowLabel(
                    "媒体与存储",
                    systemImage: "photo.on.rectangle.angled",
                    showsChevron: true
                )
            }
            .buttonStyle(.plain)
            .accessibilityHint("查看和管理已上传的聊天图片、头像与贴纸")
            .listRowBackground(Color.bbCard)
            .listRowSeparatorTint(Color.bbSeparator)

            Button { showTimezonePicker = true } label: {
                rowLabel("时区", systemImage: "clock", value: timezoneSelection.displayTitle, showsChevron: true)
            }
            .buttonStyle(.plain)
            .accessibilityHint("动态发布与日记时间按此时区对齐")
            .listRowBackground(Color.bbCard)
            .listRowSeparatorTint(Color.bbSeparator)

            Button { showBarkSettings = true } label: {
                rowLabel("离线推送", systemImage: "bell", value: barkStatusText, showsChevron: true)
            }
            .buttonStyle(.plain)
            .accessibilityLabel("离线推送")
            .accessibilityValue(barkStatusText)
            .listRowBackground(Color.bbCard)
            .listRowSeparatorTint(Color.bbSeparator)

            Button { showServerSheet = true } label: {
                rowLabel(
                    "服务器",
                    systemImage: "server.rack",
                    value: serverDisplayValue,
                    showsChevron: true
                )
            }
            .buttonStyle(.plain)
            .accessibilityHint("更换服务器后需要重新登录")
            .listRowBackground(Color.bbCard)
            .listRowSeparatorTint(Color.bbSeparator)
        }
    }

    // MARK: - 模型

    private var modelSection: some View {
        Section("模型") {
            ForEach(SocialModelTask.allCases) { task in
                let state = modelStates[task] ?? .loading
                Button { modelTask = task } label: {
                    rowLabel(
                        task.title,
                        systemImage: iconName(for: task),
                        value: modelValue(for: state),
                        showsChevron: true,
                        isErrorValue: state == .failed
                    )
                }
                .buttonStyle(.plain)
                .listRowBackground(Color.bbCard)
                .listRowSeparatorTint(Color.bbSeparator)
            }
        }
    }

    private func iconName(for task: SocialModelTask) -> String {
        switch task {
        case .chat: "bubble.left.and.bubble.right"
        case .diary: "book.closed"
        case .moment: "newspaper"
        case .vision: "eye"
        }
    }

    private func modelValue(for state: ModelRowState) -> String {
        switch state {
        case .loading: "加载中…"
        case let .loaded(name): name
        case .failed: "未加载"
        }
    }

    // MARK: - 退出

    private var signOutSection: some View {
        Section("退出") {
            Button(role: .destructive) {
                showLogoutConfirm = true
            } label: {
                rowLabel(
                    isSigningOut ? "正在退出…" : "退出登录",
                    systemImage: "rectangle.portrait.and.arrow.right",
                    isDestructive: true
                )
            }
            .buttonStyle(.plain)
            .disabled(isSigningOut || isSigningOutAll)
            .listRowBackground(Color.bbCard)
            .listRowSeparatorTint(Color.bbSeparator)

            Button(role: .destructive) {
                showLogoutAllConfirm = true
            } label: {
                rowLabel(
                    isSigningOutAll ? "正在退出…" : "退出所有设备",
                    systemImage: "rectangle.portrait.and.arrow.forward",
                    isDestructive: true
                )
            }
            .buttonStyle(.plain)
            .disabled(isSigningOut || isSigningOutAll)
            .listRowBackground(Color.bbCard)
            .listRowSeparatorTint(Color.bbSeparator)
        }
    }

    // MARK: - 动作

    private func refreshRemoteState() async {
        async let modelsTask: Void = loadModels()
        async let barkTask: Void = loadBarkStatus()
        _ = await (modelsTask, barkTask)
    }

    private var selectedChatTimestampFormat: ChatTimestampFormat {
        ChatTimestampFormat.from(raw: appState.displaySettings.chatTimestampFormat)
    }

    private var chatTimestampFormatBinding: Binding<ChatTimestampFormat> {
        Binding(
            get: { selectedChatTimestampFormat },
            set: { newFormat in
                guard newFormat != selectedChatTimestampFormat, !isUpdatingTimestampFormat else { return }
                Task { await saveChatTimestampFormat(newFormat) }
            }
        )
    }

    private func saveChatTimestampFormat(_ format: ChatTimestampFormat) async {
        isUpdatingTimestampFormat = true
        displaySettingsRevision &+= 1
        defer { isUpdatingTimestampFormat = false }
        do {
            try await appState.updateChatTimestampFormat(format)
            guard !Task.isCancelled else { return }
            toast = BBToastMessage("已切换为「\(format.title)」")
        } catch APIError.unauthenticated {
            guard !Task.isCancelled else { return }
            appState.noteSessionExpired()
        } catch {
            guard !Task.isCancelled else { return }
            toast = BBToastMessage("没保存成功，请稍后再试", isError: true)
        }
    }

    private func loadBarkStatus() async {
        let revision = displaySettingsRevision
        do {
            let me = try await appState.client.me()
            guard !Task.isCancelled else { return }
            barkEnabled = me.barkEnabled
            if revision == displaySettingsRevision {
                appState.applyUser(me)
            }
        } catch APIError.unauthenticated {
            guard !Task.isCancelled else { return }
            appState.noteSessionExpired()
        } catch {
            // 保留上次状态或回退默认标签「Bark 提醒」
        }
    }

    private func loadModels() async {
        for task in SocialModelTask.allCases where modelStates[task] == nil {
            modelStates[task] = .loading
        }
        do {
            let summaries = try await TaskModelStore.loadAllSummaries(using: appState.client)
            guard !Task.isCancelled else { return }
            for task in SocialModelTask.allCases {
                modelStates[task] = .loaded(summaries[task] ?? "未配置")
            }
        } catch is CancellationError {
            return
        } catch APIError.unauthenticated {
            guard !Task.isCancelled else { return }
            appState.noteSessionExpired()
        } catch {
            guard !Task.isCancelled else { return }
            for task in SocialModelTask.allCases {
                modelStates[task] = .failed
            }
        }
    }

    private func signOut() async {
        guard !isSigningOut else { return }
        isSigningOut = true
        defer { isSigningOut = false }
        do {
            try await appState.signOut()
        } catch {
            toast = BBToastMessage("退出未完成，请检查网络后重试", isError: true)
        }
    }

    private func signOutEverywhere() async {
        guard !isSigningOutAll else { return }
        isSigningOutAll = true
        defer { isSigningOutAll = false }
        do {
            try await appState.signOutEverywhere()
        } catch {
            toast = BBToastMessage("操作没成功，请检查网络后稍后再试", isError: true)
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
