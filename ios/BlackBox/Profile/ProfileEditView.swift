import SwiftUI
import Networking
import DesignSystem

/// 编辑个人资料（从「我的」顶卡或「设置 → 账号」进入）：
/// 支持修改头像、称呼与自我介绍，同步更新 auth/me 与当前/默认 user_profile。
struct ProfileEditView: View {
    let store: ProfileStore

    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss

    private enum Field: Hashable {
        case name
        case persona
    }

    @State private var initialName: String
    @State private var initialPersona: String
    @State private var name: String
    @State private var persona: String
    @State private var hasEditedName = false
    @State private var didSyncIdentity = false
    @State private var pickedImageData: Data?
    @State private var isSaving = false
    @State private var confirmingDiscard = false
    @State private var savedFeedbackCount = 0
    @State private var toast: BBToastMessage?
    @FocusState private var focusedField: Field?

    init(store: ProfileStore) {
        self.store = store
        let basePersona = store.persona ?? ""
        _initialName = State(initialValue: store.username)
        _initialPersona = State(initialValue: basePersona)
        _name = State(initialValue: store.username)
        _persona = State(initialValue: basePersona)
    }

    private var targetIdentity: IdentityStore.Identity? {
        appState.identity.current
            ?? appState.identity.identities.first(where: \.isDefault)
            ?? appState.identity.identities.first
    }

    private var existingAvatarUrl: String? {
        targetIdentity?.avatarUrl ?? store.avatarUrl
    }

    private var trimmedName: String {
        name.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var trimmedPersona: String {
        persona.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    /// 后端校验：1–100 字符。
    private var isNameValid: Bool {
        !trimmedName.isEmpty && trimmedName.count <= 100
    }

    private var hasChanges: Bool {
        trimmedName != initialName
            || trimmedPersona != initialPersona
            || pickedImageData != nil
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
                    existingAvatarUrl: existingAvatarUrl
                )
                .padding(.top, 24)

                VStack(alignment: .leading, spacing: 8) {
                    TextField("称呼", text: $name)
                        .textContentType(.username)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .focused($focusedField, equals: .name)
                        .submitLabel(.next)
                        .onSubmit { focusedField = .persona }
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
            initialName = baseName
            initialPersona = basePersona
            name = baseName
            persona = basePersona
        }
        didSyncIdentity = true
    }

    private func save() async {
        guard !isSaving, isNameValid, hasChanges else { return }
        isSaving = true
        defer { isSaving = false }

        let nameChanged = trimmedName != initialName
        let personaChanged = trimmedPersona != initialPersona

        do {
            let uploadedAvatarUrl: String?
            if let pickedImageData {
                let asset = try await appState.client.uploadFile(data: pickedImageData, filename: "avatar.jpg")
                uploadedAvatarUrl = appState.client.mediaURL(forMediaId: asset.id).absoluteString
            } else {
                uploadedAvatarUrl = nil
            }

            if nameChanged {
                try await store.updateAccountUsername(trimmedName)
            }

            var identity = targetIdentity
            if identity == nil {
                await appState.identity.load()
                identity = targetIdentity
            }

            if let identity, nameChanged || personaChanged || uploadedAvatarUrl != nil {
                let updated = try await appState.identity.updateIdentity(
                    id: identity.id,
                    username: nameChanged ? trimmedName : nil,
                    avatarUrl: uploadedAvatarUrl,
                    persona: personaChanged ? trimmedPersona : nil
                )
                store.applySaved(
                    username: nameChanged ? updated.username : nil,
                    avatarUrl: identity.isDefault ? updated.avatarUrl : nil,
                    persona: identity.isDefault ? updated.persona : nil
                )
            } else if uploadedAvatarUrl != nil || personaChanged {
                toast = BBToastMessage("资料尚未就绪，请稍后再试", isError: true)
                return
            }

            await store.refreshSilently()
            initialName = trimmedName
            initialPersona = trimmedPersona
            pickedImageData = nil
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
