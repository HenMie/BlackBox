import SwiftUI
import DesignSystem

/// 服务器地址编辑的可测逻辑层:输入 → 校验 → 保存 / 恢复默认。
/// 首次启动的独立设置页、登录页弹层与设置页共用同一份实现,避免多套 UI 漂移。
/// 表单里的任何操作(包括「恢复默认」)都只改草稿,点保存才落盘——取消必须能完整撤销。
@MainActor
@Observable
final class ServerAddressDraft {
    /// 用户输入(预填当前生效地址;默认地址可用时预填它,清空即恢复默认)。
    var input: String
    private(set) var errorMessage: String?
    /// 已保存的显式地址(非空 = 「恢复默认」可用)。
    private(set) var hasSavedOverride: Bool
    /// 已暂存但尚未落盘的「恢复默认」请求:未点保存前存储保持原样,取消必须能撤销。
    private var pendingRestore: RestoreRequest?
    /// 构建配置的默认地址(有则可恢复;Prod 首次启动时也由它预填)。
    let defaultURL: URL?
    let policy: ServerAddressPolicy
    let lane: ServerEndpointStore.Lane
    let defaults: UserDefaults

    init(
        defaultURL: URL?,
        savedRaw: String?,
        policy: ServerAddressPolicy = .current,
        lane: ServerEndpointStore.Lane = ServerEndpointStore.lane,
        defaults: UserDefaults = .standard
    ) {
        self.defaultURL = defaultURL
        self.policy = policy
        self.lane = lane
        self.defaults = defaults
        let saved = savedRaw?.trimmingCharacters(in: .whitespacesAndNewlines)
        self.hasSavedOverride = !(saved ?? "").isEmpty
        self.pendingRestore = nil
        switch ServerEndpointStore.classify(rawValue: savedRaw, policy: policy) {
        case let .valid(url):
            self.input = url.absoluteString
        case .invalid, .none:
            // 非法保存值不预填(进页即报错并要求重新输入);默认地址可一键恢复。
            self.input = ""
        }
    }

    /// 是否已暂存「恢复默认」(输入框已显示默认地址,点保存才清掉显式地址)。
    var hasPendingRestoreDefault: Bool { pendingRestore != nil }

    /// 保存后生效的地址:显式保存优先,否则构建配置默认地址(非法值不参与,返回 nil)。
    var resolvedURL: URL? {
        switch ServerEndpointStore.savedEndpoint(policy: policy, lane: lane, defaults: defaults) {
        case let .valid(url): url
        case .none: defaultURL
        case .invalid: nil
        }
    }

    /// 保存输入。`requireExplicitInput` 为真时拒绝空输入(Prod 首次设置必须给出地址)。
    /// 返回是否保存成功。
    @discardableResult
    func save(requireExplicitInput: Bool = false) -> Bool {
        errorMessage = nil
        let trimmed = input.trimmingCharacters(in: .whitespacesAndNewlines)
        if trimmed.isEmpty {
            guard !requireExplicitInput, defaultURL != nil else {
                errorMessage = policy.addressHint
                return false
            }
            // 清空 = 沿用构建配置的默认地址(已暂存恢复默认则按暂存的语义落盘)。
            applyRestore(pendingRestore ?? .clearSavedURL)
            input = defaultURL?.absoluteString ?? ""
            return true
        }
        // 输入框里是默认地址且点过「恢复默认」:按恢复默认落盘,不写成显式地址。
        if let pendingRestore, let defaultURL, trimmed == defaultURL.absoluteString {
            applyRestore(pendingRestore)
            input = defaultURL.absoluteString
            return true
        }
        let normalized = ServerEndpointStore.normalizeUserInput(trimmed)
        do {
            let url = try ServerEndpointStore.validate(normalized, policy: policy)
            ServerEndpointStore.save(url, lane: lane, defaults: defaults)
            hasSavedOverride = true
            pendingRestore = nil
            input = url.absoluteString
            return true
        } catch {
            errorMessage = ServerAddressCopy.validationMessage(
                for: (error as? AppConfiguration.ConfigurationError)
                    ?? .invalidAPIBaseURL(normalized),
                policy: policy
            )
            return false
        }
    }

    /// 恢复默认:只有构建配置提供了默认地址时才允许。
    /// 只改表单(输入框显示默认地址),存储等 `save()` 才写——取消 = 不改动已保存地址。
    /// `forgetConfirmation` = 连「已确认服务器」标记一起清掉(重新设置流程)。
    func restoreDefault(forgetConfirmation: Bool = false) {
        guard let defaultURL else { return }
        errorMessage = nil
        pendingRestore = forgetConfirmation ? .resetSetup : .clearSavedURL
        input = defaultURL.absoluteString
    }

    /// 用户放弃非法保存值:清掉它并保留默认地址(Prod 首次启动继续要求确认)。
    func discardInvalidSavedValue() {
        applyRestore(.clearSavedURL)
        input = defaultURL?.absoluteString ?? ""
        errorMessage = nil
    }

    /// 暂存的恢复请求:只清显式地址,或连「已确认服务器」标记一起清。
    private enum RestoreRequest {
        case clearSavedURL
        case resetSetup
    }

    private func applyRestore(_ request: RestoreRequest) {
        switch request {
        case .clearSavedURL:
            ServerEndpointStore.clearSavedURL(lane: lane, defaults: defaults)
        case .resetSetup:
            ServerEndpointStore.resetSetup(lane: lane, defaults: defaults)
        }
        hasSavedOverride = false
        pendingRestore = nil
    }
}

/// 服务器地址输入框样式(与认证输入框同语言:暖白卡片 + 12pt 连续圆角 + 发丝线)。
private struct ServerAddressFieldStyle: ViewModifier {
    func body(content: Content) -> some View {
        content
            .font(.bbMessage)
            .foregroundStyle(Color.bbInk)
            .textContentType(.URL)
            .keyboardType(.URL)
            .textInputAutocapitalization(.never)
            .autocorrectionDisabled()
            .padding(.horizontal, 14)
            .padding(.vertical, 12)
            .frame(minHeight: 50)
            .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
            .overlay {
                RoundedRectangle(cornerRadius: 12, style: .continuous)
                    .strokeBorder(Color.bbSeparator, lineWidth: 0.5)
            }
    }
}

extension View {
    func bbServerAddressField() -> some View {
        modifier(ServerAddressFieldStyle())
    }
}

/// 服务器地址表单:输入 + 校验错误行内提示 + 范围说明 + 保存 / 恢复默认。
/// Prod 首次启动(`requireExplicitInput`)必须给出地址,不能沿用默认值以外的任何回退。
struct ServerAddressForm: View {
    @Bindable var draft: ServerAddressDraft
    /// 保存按钮文案(首次设置是「继续」,修改是「保存」)。
    var saveTitle: String = "保存"
    /// 是否要求显式输入地址(Prod 首次设置:空输入不算有效选择)。
    var requireExplicitInput: Bool = false
    /// 首次设置的主按钮是否必须在输入合法时才可点。
    var disablesSaveUntilValid: Bool = false
    var isSaving = false
    var onSave: () -> Void

    @FocusState private var isFocused: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            TextField("https://example.com", text: $draft.input)
                .bbServerAddressField()
                .focused($isFocused)
                .submitLabel(.done)
                .onSubmit { submit() }
                .accessibilityLabel("服务器地址")

            Text(draft.policy.addressHint)
                .font(.bbCaption)
                .foregroundStyle(Color.bbSubtext)
                .fixedSize(horizontal: false, vertical: true)

            if let errorMessage = draft.errorMessage {
                BBInlineError(errorMessage)
            }

            BBPrimaryButton(
                saveTitle,
                isLoading: isSaving,
                isDisabled: disablesSaveUntilValid && draft.input.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
            ) {
                submit()
            }

            if let defaultURL = draft.defaultURL,
               !draft.hasPendingRestoreDefault,
               draft.hasSavedOverride || draft.input.trimmingCharacters(in: .whitespacesAndNewlines) != defaultURL.absoluteString
            {
                Button {
                    draft.restoreDefault()
                } label: {
                    Text("恢复默认（\(defaultURL.host() ?? defaultURL.absoluteString)）")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbAccent)
                        .frame(minHeight: 44, alignment: .leading)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .disabled(isSaving)
            } else if draft.hasPendingRestoreDefault {
                Text("已填入默认地址，点「\(saveTitle)」生效")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }
        }
        .onAppear {
            // 预填默认地址(Prod 首次启动带默认地址时用户按一次继续即可)。
            if draft.input.isEmpty, let defaultURL = draft.defaultURL {
                draft.input = defaultURL.absoluteString
            }
        }
    }

    private var isInputValid: Bool {
        let trimmed = draft.input.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return false }
        return (try? ServerEndpointStore.validate(trimmed, policy: draft.policy)) != nil
    }

    private func submit() {
        isFocused = false
        guard draft.save(requireExplicitInput: requireExplicitInput) else { return }
        onSave()
    }
}

/// Prod 首次启动的独立服务器设置页:选好并保存地址之后才创建 AppState / 显示登录页。
/// 只处理服务器地址一件事;不预置任何地址,也不静默回退到 localhost。
struct ServerSetupView: View {
    let context: ServerSetupContext
    /// 保存 / 恢复默认成功:把地址交给 RootView 继续启动。
    let onConfirm: (URL) -> Void

    @State private var draft: ServerAddressDraft
    @State private var appeared = false
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    init(context: ServerSetupContext, onConfirm: @escaping (URL) -> Void) {
        self.context = context
        self.onConfirm = onConfirm
        _draft = State(initialValue: ServerAddressDraft(
            defaultURL: context.defaultURL,
            savedRaw: context.invalidSaved?.raw
        ))
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                Text("✦")
                    .font(.title2)
                    .foregroundStyle(Color.bbAccent.opacity(0.18))
                    .frame(maxWidth: .infinity)
                    .padding(.top, 24)
                    .accessibilityHidden(true)
                    .bbStaggeredEntrance(appeared: appeared, order: 0, reduceMotion: reduceMotion)

                Text("连接服务器")
                    .font(.bbLargeTitle)
                    .foregroundStyle(Color.bbInk)
                    .accessibilityAddTraits(.isHeader)
                    .bbStaggeredEntrance(appeared: appeared, order: 1, reduceMotion: reduceMotion)

                Text("连接你的黑匣子服务器，之后可随时在设置里更换。")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
                    .fixedSize(horizontal: false, vertical: true)
                    .bbStaggeredEntrance(appeared: appeared, order: 2, reduceMotion: reduceMotion)

                if let invalidSaved = context.invalidSaved {
                    BBInlineError(ServerAddressCopy.invalidSavedNotice(raw: invalidSaved.raw))
                    Text(ServerAddressCopy.validationMessage(for: invalidSaved.error, policy: draft.policy))
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .fixedSize(horizontal: false, vertical: true)
                } else if let issue = context.defaultIssue {
                    Text(ServerAddressCopy.missingDefaultNotice(for: issue))
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .fixedSize(horizontal: false, vertical: true)
                }

                ServerAddressForm(
                    draft: draft,
                    saveTitle: "继续",
                    requireExplicitInput: true,
                    disablesSaveUntilValid: true
                ) {
                    guard let url = draft.resolvedURL else { return }
                    ServerEndpointStore.markSetupCompleted()
                    onConfirm(url)
                }
                .bbStaggeredEntrance(appeared: appeared, order: 3, reduceMotion: reduceMotion)
            }
            .padding(24)
            .bbReadableWidth(520)
        }
        .bbPaperBackdrop()
        .scrollDismissesKeyboard(.interactively)
        .onAppear { appeared = true }
    }
}

/// 服务器地址弹层(登录页入口):输入 / 校验 / 保存 / 恢复默认;
/// 保存后 RootView 监听存储键重建 AppState,新地址即时生效(缓存与 token 按服务器隔离)。
/// 与 Prod 首次启动的独立设置页复用同一个 `ServerAddressForm`。
struct ServerAddressSheet: View {
    @Environment(\.dismiss) private var dismiss
    @State private var draft: ServerAddressDraft

    init(defaultURL: URL?, savedRaw: String?) {
        _draft = State(initialValue: ServerAddressDraft(defaultURL: defaultURL, savedRaw: savedRaw))
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    ServerAddressForm(
                        draft: draft,
                        saveTitle: "保存",
                        requireExplicitInput: draft.defaultURL == nil
                    ) {
                        dismiss()
                    }
                    Text("更换服务器后需要重新登录。")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .fixedSize(horizontal: false, vertical: true)
                }
                .padding(20)
                .bbReadableWidth(520)
            }
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle("服务器地址")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) { dismiss() }
                        .accessibilityLabel("取消")
                }
            }
        }
        .tint(Color.bbAccent)
        .presentationDetents([.medium, .large])
        .presentationSizing(.form)
    }
}

#Preview("无内置地址") {
    ServerSetupView(
        context: ServerSetupContext(invalidSaved: nil, defaultURL: nil, defaultIssue: .missingAPIBaseURL)
    ) { _ in }
}

#Preview("有默认地址") {
    ServerSetupView(
        context: ServerSetupContext(
            invalidSaved: nil,
            defaultURL: URL(string: "https://api.example.com"),
            defaultIssue: nil
        )
    ) { _ in }
}
