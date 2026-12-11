import SwiftUI
import DesignSystem
import Networking

/// 离线推送（Bark）配置页：推送链接 + 启用开关 + 「聊天回复也推送」子开关 +
/// 一键保存并测试推送。单一主按钮层级（保存为主钮，测试推送为次级描边胶囊）。
struct BarkSettingsView: View {
    @Environment(AppState.self) private var appState

    @State private var url = ""
    @State private var enabled = false
    @State private var notifyChat = true
    @State private var savedUrl = ""
    @State private var savedEnabled = false
    @State private var savedNotifyChat = true
    @State private var isLoaded = false
    @State private var loadError: String?
    @State private var isSaving = false
    @State private var isTesting = false
    @State private var hasEditedUrl = false
    @State private var toast: BBToastMessage?
    @State private var successHaptic = 0
    @FocusState private var isUrlFocused: Bool
    @ScaledMetric(relativeTo: .body) private var iconColumnWidth: CGFloat = 22

    var body: some View {
        ScrollView {
            VStack(spacing: 20) {
                if let loadError {
                    VStack(spacing: 12) {
                        BBInlineError(loadError)
                        Button {
                            Task { await load() }
                        } label: {
                            Label("重新加载", systemImage: "arrow.clockwise")
                                .font(.bbListTitle)
                                .foregroundStyle(Color.bbAccent)
                                .frame(minWidth: 44, minHeight: 44)
                                .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                    }
                    .padding(14)
                    .bbCardSurface(cornerRadius: 16)
                }
                formCard
                testCard
                privacyNote
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 20)
            .bbReadableWidth(760)
        }
        .scrollDismissesKeyboard(.interactively)
        .bbPaperBackdrop()
        .navigationTitle("离线推送（Bark）")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar(.hidden, for: .tabBar)
        .task { await load() }
        .refreshable { await load() }
        .bbToast($toast)
        .sensoryFeedback(.success, trigger: successHaptic)
    }

    // MARK: - 表单

    private var formCard: some View {
        VStack(alignment: .leading, spacing: 14) {
            VStack(alignment: .leading, spacing: 6) {
                Text("推送链接")
                    .font(.bbListTitle)
                    .foregroundStyle(Color.bbInk)
                TextField("https://api.day.app/...", text: $url, axis: .vertical)
                    .focused($isUrlFocused)
                    .textContentType(.URL)
                    .keyboardType(.URL)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                    .submitLabel(.done)
                    .onSubmit { isUrlFocused = false }
                    .font(.bbMessage)
                    .lineLimit(1 ... 3)
                    .padding(.horizontal, 12)
                    .padding(.vertical, 11)
                    .frame(minHeight: 44)
                    .background(
                        Color.bbBackground,
                        in: ConcentricRectangle(corners: .concentric(minimum: 8), isUniform: true)
                    )
                    .overlay {
                        ConcentricRectangle(corners: .concentric(minimum: 8), isUniform: true)
                            .stroke(Color.bbSeparator, lineWidth: 0.5)
                    }
                    .disabled(isBusy)
                    .onChange(of: url) { _, _ in
                        if isLoaded, trimmedUrl != savedUrl { hasEditedUrl = true }
                    }
                if hasEditedUrl, !trimmedUrl.isEmpty, !isUrlPlausible {
                    BBInlineError("请粘贴完整的 https:// 推送链接")
                }
                Text("安装 Bark App 后，复制里面的推送链接粘贴到这里。")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }

            Toggle(isOn: $enabled) {
                rowLabel("启用推送", systemImage: "bell")
            }
            .tint(Color.bbAccent)
            .disabled(isBusy)

            Toggle(isOn: $notifyChat) {
                VStack(alignment: .leading, spacing: 2) {
                    rowLabel("聊天回复也推送", systemImage: "bubble.left")
                    Text("TA 回复完成时也会收到通知，嫌打扰可以关掉")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                }
            }
            .tint(Color.bbAccent)
            .disabled(!enabled || isBusy)

            BBPrimaryButton("保存", isLoading: isSaving, isDisabled: !canSave) {
                isUrlFocused = false
                Task { await save() }
            }
            .padding(.top, 4)
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .bbCardSurface(cornerRadius: 16)
    }

    private var testCard: some View {
        let testDisabled = !canTest
        return Button {
            isUrlFocused = false
            Task { await sendTest() }
        } label: {
            ZStack {
                Text("发条测试推送")
                    .font(.headline)
                    .opacity(isTesting ? 0 : 1)
                if isTesting {
                    ProgressView()
                        .tint(Color.bbAccent)
                }
            }
            .padding(.horizontal, 20)
            .padding(.vertical, 12)
            .frame(maxWidth: .infinity, minHeight: 48)
            .foregroundStyle(testDisabled && !isTesting ? Color.bbSubtext : Color.bbAccent)
            .background(testDisabled && !isTesting ? Color.bbSeparator.opacity(0.4) : Color.bbBackground, in: Capsule())
            .overlay {
                Capsule()
                    .strokeBorder(testDisabled && !isTesting ? Color.bbSeparator : Color.bbAccent, lineWidth: 1)
            }
        }
        .buttonStyle(.plain)
        .disabled(testDisabled || isTesting)
        .accessibilityLabel("发条测试推送")
        .accessibilityHint(isTesting ? "正在发送测试推送" : "")
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .bbCardSurface(cornerRadius: 16)
    }

    private var privacyNote: some View {
        HStack(alignment: .top, spacing: 6) {
            Image(systemName: "lock.shield")
                .font(.footnote)
                .foregroundStyle(Color.bbSubtext)
                .accessibilityHidden(true)
            Text("通知会包含伙伴名与前 60 字摘要，经由所填推送服务转发。")
                .font(.bbCaption)
                .foregroundStyle(Color.bbSubtext)
        }
        .padding(.horizontal, 4)
    }

    private func rowLabel(_ title: String, systemImage: String) -> some View {
        HStack(spacing: 10) {
            Image(systemName: systemImage)
                .foregroundStyle(Color.bbSubtext)
                .frame(width: iconColumnWidth)
                .accessibilityHidden(true)
            Text(title)
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
        }
    }

    // MARK: - 状态与动作

    private var isBusy: Bool {
        isSaving || isTesting
    }

    private var trimmedUrl: String {
        url.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var effectiveEnabled: Bool {
        enabled && !trimmedUrl.isEmpty
    }

    private var hasUnsavedChanges: Bool {
        trimmedUrl != savedUrl
            || effectiveEnabled != savedEnabled
            || notifyChat != savedNotifyChat
    }

    private var isUrlPlausible: Bool {
        trimmedUrl.hasPrefix("https://")
            && trimmedUrl.dropFirst("https://".count).contains("/")
            && !trimmedUrl.contains("localhost")
            && !trimmedUrl.contains("127.0.0.1")
    }

    private var canSave: Bool {
        isLoaded && !isBusy && hasUnsavedChanges && (trimmedUrl.isEmpty || isUrlPlausible)
    }

    private var canTest: Bool {
        isLoaded && enabled && !trimmedUrl.isEmpty && isUrlPlausible && !isBusy
    }

    private func load() async {
        loadError = nil
        do {
            let me = try await appState.client.me()
            isLoaded = false
            let loadedUrl = me.barkUrl ?? ""
            url = loadedUrl
            enabled = me.barkEnabled
            notifyChat = me.barkNotifyChat
            savedUrl = loadedUrl
            savedEnabled = me.barkEnabled
            savedNotifyChat = me.barkNotifyChat
            hasEditedUrl = false
            isLoaded = true
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            loadError = "配置没加载出来，请重新加载后再试"
            isLoaded = false
        }
    }

    @discardableResult
    private func save(showSuccessToast: Bool = true, showsSaveSpinner: Bool = true) async -> Bool {
        guard !isSaving else { return false }
        if showsSaveSpinner { isSaving = true }
        defer { if showsSaveSpinner { isSaving = false } }

        let finalUrl = trimmedUrl
        let finalEnabled = enabled && !finalUrl.isEmpty
        do {
            let updated = try await appState.client.updateMe(
                barkUrl: finalUrl.isEmpty ? nil : finalUrl,
                barkEnabled: finalEnabled,
                barkNotifyChat: notifyChat,
                clearBarkUrl: finalUrl.isEmpty
            )
            let serverUrl = updated.barkUrl ?? ""
            savedUrl = serverUrl
            savedEnabled = updated.barkEnabled
            savedNotifyChat = updated.barkNotifyChat
            url = serverUrl
            enabled = updated.barkEnabled
            notifyChat = updated.barkNotifyChat
            hasEditedUrl = false
            if finalUrl.isEmpty && !serverUrl.isEmpty {
                toast = BBToastMessage("服务端暂未清除推送链接，已按服务器状态同步", isError: true)
                return false
            }
            if showSuccessToast {
                toast = BBToastMessage("已保存")
                successHaptic += 1
            }
            return true
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
            return false
        } catch let error as APIError {
            toast = BBToastMessage(Self.saveErrorMessage(for: error), isError: true)
            return false
        } catch {
            toast = BBToastMessage("没保存成功，稍后再试", isError: true)
            return false
        }
    }

    private func sendTest() async {
        guard !isBusy else { return }
        isTesting = true
        defer { isTesting = false }

        if hasUnsavedChanges || !savedEnabled {
            let didSave = await save(showSuccessToast: false, showsSaveSpinner: false)
            guard didSave else { return }
        }

        do {
            try await appState.client.testBark()
            toast = BBToastMessage("测试推送已发出，请留意通知")
            successHaptic += 1
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch let error as APIError {
            toast = BBToastMessage(Self.testErrorMessage(for: error), isError: true)
        } catch {
            toast = BBToastMessage("测试推送没发出去，稍后再试", isError: true)
        }
    }

    private static func saveErrorMessage(for error: APIError) -> String {
        if case let .http(statusCode, _, _, _) = error, statusCode == 422 {
            return "推送链接无效，请检查后重试"
        }
        return "没保存成功，稍后再试"
    }

    private static func testErrorMessage(for error: APIError) -> String {
        guard case let .http(statusCode, _, _, _) = error else {
            return "测试推送没发出去，稍后再试"
        }
        switch statusCode {
        case 409: return "请先开启推送并填写有效链接"
        case 422: return "推送链接无效，请检查后重试"
        default: return "暂时连不上推送服务，请稍后再试"
        }
    }
}
