import SwiftUI
import Networking
import DesignSystem

/// `YYYY-MM-DD` 生日日期格式化工具（固定公历与 POSIX locale，避免区域设置差异）。
enum ProfileBirthdayFormatter {
    private static func makeFormatter() -> DateFormatter {
        let formatter = DateFormatter()
        formatter.calendar = Calendar(identifier: .gregorian)
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.timeZone = .current
        formatter.dateFormat = "yyyy-MM-dd"
        return formatter
    }

    static func parse(_ raw: String?) -> Date? {
        guard let raw, !raw.isEmpty else { return nil }
        return makeFormatter().date(from: raw)
    }

    static func format(_ date: Date) -> String {
        makeFormatter().string(from: date)
    }

    static var defaultDate: Date {
        parse("2000-01-01") ?? Date()
    }
}

/// 个人资料编辑的保存协调器（与视图解耦，便于单元测试验证默认身份 vs 次级身份的保存契约）。
@MainActor
enum ProfileEditSaveCoordinator {
    struct Changes: Equatable, Sendable {
        let trimmedName: String
        let trimmedPersona: String
        let trimmedSignature: String
        let formattedBirthday: String?
        let nameChanged: Bool
        let personaChanged: Bool
        let signatureChanged: Bool
        let birthdayChanged: Bool
        let uploadedAvatarUrl: String?
        let shouldClearAvatar: Bool

        var needsProfileUpdate: Bool {
            nameChanged
                || personaChanged
                || signatureChanged
                || birthdayChanged
                || uploadedAvatarUrl != nil
                || shouldClearAvatar
        }
    }

    enum Outcome: Equatable, Sendable {
        case saved
        case identityNotReady
    }

    static func save(
        targetIdentity: IdentityStore.Identity?,
        changes: Changes,
        store: ProfileStore,
        identityStore: IdentityStore
    ) async throws -> Outcome {
        var resolvedIdentity = targetIdentity
        if resolvedIdentity == nil {
            await identityStore.load()
            resolvedIdentity = identityStore.current
                ?? identityStore.identities.first(where: \.isDefault)
                ?? identityStore.identities.first
        }

        guard let targetIdentity = resolvedIdentity else {
            return changes.needsProfileUpdate ? .identityNotReady : .saved
        }

        let clearPersona = changes.personaChanged && changes.trimmedPersona.isEmpty
        let clearSignature = changes.signatureChanged && changes.trimmedSignature.isEmpty
        let clearBirthday = changes.birthdayChanged && changes.formattedBirthday == nil

        var updatedIdentity: IdentityStore.Identity?
        if changes.needsProfileUpdate {
            updatedIdentity = try await identityStore.updateIdentity(
                id: targetIdentity.id,
                username: changes.nameChanged ? changes.trimmedName : nil,
                avatarUrl: changes.uploadedAvatarUrl,
                persona: (changes.personaChanged && !clearPersona) ? changes.trimmedPersona : nil,
                signature: (changes.signatureChanged && !clearSignature) ? changes.trimmedSignature : nil,
                birthday: (changes.birthdayChanged && !clearBirthday) ? changes.formattedBirthday : nil,
                clearAvatar: changes.shouldClearAvatar,
                clearPersona: clearPersona,
                clearSignature: clearSignature,
                clearBirthday: clearBirthday
            )
        }

        // 仅编辑默认身份时同步更新根账号 auth/me 用户名；放在 user_profile 校验通过后执行，
        // 避免 signature/persona 校验失败时提前覆盖根账号名；编辑次级身份绝不覆盖根账号名。
        if targetIdentity.isDefault && changes.nameChanged {
            try await store.updateAccountUsername(changes.trimmedName)
        }

        if targetIdentity.isDefault, let updated = updatedIdentity {
            store.applySaved(
                username: changes.nameChanged ? updated.username : nil,
                avatarUrl: updated.avatarUrl,
                clearAvatar: changes.shouldClearAvatar,
                persona: updated.persona,
                clearPersona: clearPersona,
                signature: updated.signature,
                clearSignature: clearSignature,
                birthday: updated.birthday,
                clearBirthday: clearBirthday
            )
        }

        await store.refreshSilently()
        return .saved
    }
}

/// 编辑个人资料（从「我的」顶卡或「设置 → 账号」进入）：
/// 支持修改头像、称呼、个性签名、生日与自我介绍：更新当前身份 user_profile，仅编辑默认身份时同步更新 auth/me 用户名。
struct ProfileEditView: View {
    let store: ProfileStore

    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss

    private enum Field: Hashable {
        case name
        case signature
        case persona
    }

    @State private var initialName: String
    @State private var initialPersona: String
    @State private var initialSignature: String
    @State private var initialBirthday: String?
    @State private var name: String
    @State private var persona: String
    @State private var signature: String
    @State private var hasBirthday: Bool
    @State private var birthdayDate: Date
    @State private var hasEditedName = false
    @State private var didSyncIdentity = false
    @State private var pickedImageData: Data?
    @State private var removeAvatar = false
    @State private var isSaving = false
    @State private var confirmingDiscard = false
    @State private var savedFeedbackCount = 0
    @State private var toast: BBToastMessage?
    @FocusState private var focusedField: Field?

    init(store: ProfileStore) {
        self.store = store
        let basePersona = store.persona ?? ""
        let baseSignature = store.signature ?? ""
        let baseBirthday = store.birthday
        _initialName = State(initialValue: store.username)
        _initialPersona = State(initialValue: basePersona)
        _initialSignature = State(initialValue: baseSignature)
        _initialBirthday = State(initialValue: baseBirthday)
        _name = State(initialValue: store.username)
        _persona = State(initialValue: basePersona)
        _signature = State(initialValue: baseSignature)
        _hasBirthday = State(initialValue: baseBirthday != nil)
        _birthdayDate = State(initialValue: ProfileBirthdayFormatter.parse(baseBirthday) ?? ProfileBirthdayFormatter.defaultDate)
    }

    private var targetIdentity: IdentityStore.Identity? {
        appState.identity.current
            ?? appState.identity.identities.first(where: \.isDefault)
            ?? appState.identity.identities.first
    }

    private var existingAvatarUrl: String? {
        if let identity = targetIdentity {
            return identity.avatarUrl
        }
        return store.avatarUrl
    }

    private var displayedAvatarUrl: String? {
        removeAvatar ? nil : existingAvatarUrl
    }

    private var canRemoveAvatar: Bool {
        pickedImageData != nil || (!removeAvatar && existingAvatarUrl != nil)
    }

    private var trimmedName: String {
        name.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var trimmedPersona: String {
        persona.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var trimmedSignature: String {
        signature.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var formattedBirthday: String? {
        hasBirthday ? ProfileBirthdayFormatter.format(birthdayDate) : nil
    }

    /// 后端校验：1–100 字符。
    private var isNameValid: Bool {
        !trimmedName.isEmpty && trimmedName.count <= 100
    }

    private var hasChanges: Bool {
        trimmedName != initialName
            || trimmedPersona != initialPersona
            || trimmedSignature != initialSignature
            || formattedBirthday != initialBirthday
            || pickedImageData != nil
            || (removeAvatar && existingAvatarUrl != nil)
    }

    private var canSave: Bool {
        isNameValid && hasChanges && !isSaving
    }

    var body: some View {
        ScrollView {
            VStack(spacing: 24) {
                AvatarPickerSection(
                    pickedImageData: $pickedImageData,
                    name: name,
                    existingAvatarUrl: displayedAvatarUrl,
                    canRemoveAvatar: canRemoveAvatar
                ) {
                    if pickedImageData != nil {
                        pickedImageData = nil
                    } else {
                        removeAvatar = true
                    }
                }
                .padding(.top, 24)
                .onChange(of: pickedImageData) { _, newValue in
                    if newValue != nil {
                        removeAvatar = false
                    }
                }

                VStack(alignment: .leading, spacing: 8) {
                    TextField("称呼", text: $name)
                        .textContentType(.username)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .focused($focusedField, equals: .name)
                        .submitLabel(.next)
                        .onSubmit { focusedField = .signature }
                        .disabled(isSaving)
                        .bbAuthField()
                        .onChange(of: name) { _, newValue in
                            if didSyncIdentity && newValue != initialName {
                                hasEditedName = true
                            }
                        }
                    if hasEditedName && !isNameValid {
                        BBInlineError(trimmedName.isEmpty ? "称呼不能为空" : "称呼最长 100 字")
                    }
                    if !store.email.isEmpty {
                        Text("邮箱：\(store.email)")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .padding(.horizontal, 4)
                    }
                }

                VStack(alignment: .leading, spacing: 8) {
                    Text("个性签名（可选）")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                    TextField("写一句短签名", text: $signature)
                        .focused($focusedField, equals: .signature)
                        .submitLabel(.next)
                        .onSubmit { focusedField = .persona }
                        .disabled(isSaving)
                        .bbAuthField()
                }

                VStack(alignment: .leading, spacing: 8) {
                    Text("生日（可选）")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                    VStack(spacing: 0) {
                        Toggle("设置生日", isOn: $hasBirthday)
                            .font(.bbMessage)
                            .foregroundStyle(Color.bbInk)
                            .tint(Color.bbAccent)
                            .disabled(isSaving)
                            .padding(.horizontal, 14)
                            .frame(minHeight: 50)
                        if hasBirthday {
                            BBRowDivider()
                            DatePicker(
                                "选择日期",
                                selection: $birthdayDate,
                                in: ...Date(),
                                displayedComponents: .date
                            )
                            .datePickerStyle(.compact)
                            .environment(\.locale, Locale(identifier: "zh_CN"))
                            .font(.bbMessage)
                            .foregroundStyle(Color.bbInk)
                            .tint(Color.bbAccent)
                            .disabled(isSaving)
                            .padding(.horizontal, 14)
                            .frame(minHeight: 50)
                        }
                    }
                    .bbCardSurface(cornerRadius: 12)
                }

                VStack(alignment: .leading, spacing: 8) {
                    Text("自我介绍（可选）")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                    TextEditor(text: $persona)
                        .font(.bbMessage)
                        .scrollContentBackground(.hidden)
                        .accessibilityLabel("自我介绍")
                        .focused($focusedField, equals: .persona)
                        .disabled(isSaving)
                        .frame(minHeight: 120)
                        .padding(12)
                        .bbCardSurface(cornerRadius: 12)
                        .overlay(alignment: .topLeading) {
                            if persona.isEmpty {
                                Text("告诉 TA 你的样子，聊天时 TA 会这样认识你")
                                    .font(.bbMessage)
                                    .foregroundStyle(Color.bbSubtext)
                                    .padding(.horizontal, 17)
                                    .padding(.vertical, 20)
                                    .allowsHitTesting(false)
                                    .accessibilityHidden(true)
                            }
                        }
                }

                BBPrimaryButton(
                    "保存",
                    isLoading: isSaving,
                    isDisabled: !canSave
                ) {
                    focusedField = nil
                    Task { await save() }
                }
            }
            .padding(.horizontal, 24)
            .padding(.bottom, 32)
            .bbReadableWidth(560)
        }
        .bbPaperBackdrop()
        .scrollDismissesKeyboard(.interactively)
        .navigationTitle("个人资料")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar(.hidden, for: .tabBar)
        .navigationBarBackButtonHidden(hasChanges || isSaving)
        .toolbar {
            if hasChanges || isSaving {
                ToolbarItem(placement: .topBarLeading) {
                    Button {
                        if hasChanges {
                            confirmingDiscard = true
                        } else {
                            dismiss()
                        }
                    } label: {
                        Label("返回", systemImage: "chevron.backward")
                    }
                    .disabled(isSaving)
                    .accessibilityLabel("返回")
                }
            }
        }
        .confirmationDialog("放弃未保存的修改？", isPresented: $confirmingDiscard, titleVisibility: .visible) {
            Button("放弃修改", role: .destructive) { dismiss() }
            Button("继续编辑", role: .cancel) {}
        }
        .interactiveDismissDisabled(hasChanges || isSaving)
        .onAppear { syncInitialValuesIfNeeded() }
        .sensoryFeedback(.success, trigger: savedFeedbackCount)
        .bbToast($toast)
    }

    private func syncInitialValuesIfNeeded() {
        guard !didSyncIdentity else { return }
        if let identity = targetIdentity {
            let baseName = identity.username
            let basePersona = identity.persona ?? ""
            let baseSignature = identity.signature ?? ""
            let baseBirthday = identity.birthday
            initialName = baseName
            initialPersona = basePersona
            initialSignature = baseSignature
            initialBirthday = baseBirthday
            name = baseName
            persona = basePersona
            signature = baseSignature
            hasBirthday = baseBirthday != nil
            birthdayDate = ProfileBirthdayFormatter.parse(baseBirthday) ?? ProfileBirthdayFormatter.defaultDate
        }
        didSyncIdentity = true
    }

    private func save() async {
        guard !isSaving, isNameValid, hasChanges else { return }
        isSaving = true
        defer { isSaving = false }

        let nameChanged = trimmedName != initialName
        let personaChanged = trimmedPersona != initialPersona
        let signatureChanged = trimmedSignature != initialSignature
        let birthdayChanged = formattedBirthday != initialBirthday
        let shouldClearAvatar = removeAvatar && pickedImageData == nil && existingAvatarUrl != nil

        do {
            let uploadedAvatarUrl: String?
            if let pickedImageData {
                let asset = try await appState.client.uploadFile(data: pickedImageData, filename: "avatar.jpg")
                uploadedAvatarUrl = appState.client.mediaURL(forMediaId: asset.id).absoluteString
            } else {
                uploadedAvatarUrl = nil
            }

            let changes = ProfileEditSaveCoordinator.Changes(
                trimmedName: trimmedName,
                trimmedPersona: trimmedPersona,
                trimmedSignature: trimmedSignature,
                formattedBirthday: formattedBirthday,
                nameChanged: nameChanged,
                personaChanged: personaChanged,
                signatureChanged: signatureChanged,
                birthdayChanged: birthdayChanged,
                uploadedAvatarUrl: uploadedAvatarUrl,
                shouldClearAvatar: shouldClearAvatar
            )
            let outcome = try await ProfileEditSaveCoordinator.save(
                targetIdentity: targetIdentity,
                changes: changes,
                store: store,
                identityStore: appState.identity
            )
            if outcome == .identityNotReady {
                toast = BBToastMessage("资料尚未就绪，请稍后再试", isError: true)
                return
            }

            initialName = trimmedName
            initialPersona = trimmedPersona
            initialSignature = trimmedSignature
            initialBirthday = formattedBirthday
            pickedImageData = nil
            removeAvatar = false
            savedFeedbackCount += 1
            dismiss()
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch let apiError as APIError {
            toast = BBToastMessage(apiError.userFacingMessage, isError: true)
        } catch {
            toast = BBToastMessage("没保存成功，稍后再试", isError: true)
        }
    }
}

#Preview("浅色") {
    NavigationStack {
        ProfileEditView(store: ProfileStore(client: AppState().client, onSessionExpired: {}))
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    NavigationStack {
        ProfileEditView(store: ProfileStore(client: AppState().client, onSessionExpired: {}))
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.dark)
}
