import SwiftUI
import Networking
import DesignSystem

/// 新建 / 编辑身份(身份体系波 B,设置页「身份管理」)。
/// 名字必填 + 头像可选(复用伙伴头像的上传模式)+ persona 可选多行
/// (契约字段:该身份注入 prompt 的自我介绍)。
/// 失败统一 toast + 停留表单,已填内容不丢(与伙伴表单同一错误态约定)。
struct IdentityFormView: View {
    enum Mode {
        case create
        case edit(IdentityStore.Identity)

        var isEditing: Bool {
            if case .edit = self { return true }
            return false
        }
    }

    let mode: Mode
    /// 保存成功(新建 / 编辑统一):父级弹 toast。
    var onSaved: (String) -> Void
    /// 删除按钮禁用原因(编辑模式;nil = 可删)。与后端 409 对齐:默认身份 / 最后一个身份。
    var deleteDisabledReason: String? = nil
    /// 删除身份请求(编辑模式):父级负责预查绑定会话并走二次确认 / 引导页(§7)。
    var onDeleteRequest: (() -> Void)? = nil

    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss

    private enum Field: Hashable {
        case name
        case signature
        case persona
    }

    @State private var name: String
    @State private var persona: String
    @State private var signature: String
    @State private var hasBirthday: Bool
    @State private var birthdayDate: Date
    @State private var hasEditedName = false
    @State private var pickedImageData: Data?
    @State private var removeAvatar = false
    @State private var isSaving = false
    @State private var confirmingDiscard = false
    @State private var savedFeedbackCount = 0
    @State private var toast: BBToastMessage?
    @FocusState private var focusedField: Field?

    private let existingAvatarUrl: String?

    init(
        mode: Mode,
        onSaved: @escaping (String) -> Void,
        deleteDisabledReason: String? = nil,
        onDeleteRequest: (() -> Void)? = nil
    ) {
        self.mode = mode
        self.onSaved = onSaved
        self.deleteDisabledReason = deleteDisabledReason
        self.onDeleteRequest = onDeleteRequest
        if case let .edit(identity) = mode {
            existingAvatarUrl = identity.avatarUrl
            _name = State(initialValue: identity.username)
            _persona = State(initialValue: identity.persona ?? "")
            _signature = State(initialValue: identity.signature ?? "")
            _hasBirthday = State(initialValue: identity.birthday != nil)
            _birthdayDate = State(initialValue: ProfileBirthdayFormatter.parse(identity.birthday) ?? ProfileBirthdayFormatter.defaultDate)
        } else {
            existingAvatarUrl = nil
            _name = State(initialValue: "")
            _persona = State(initialValue: "")
            _signature = State(initialValue: "")
            _hasBirthday = State(initialValue: false)
            _birthdayDate = State(initialValue: ProfileBirthdayFormatter.defaultDate)
        }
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

    /// 后端校验:1-100 字符。
    private var isNameValid: Bool {
        !trimmedName.isEmpty && trimmedName.count <= 100
    }

    private var hasChanges: Bool {
        switch mode {
        case .create:
            return !trimmedName.isEmpty
                || !trimmedPersona.isEmpty
                || !trimmedSignature.isEmpty
                || hasBirthday
                || pickedImageData != nil
        case let .edit(identity):
            return trimmedName != identity.username
                || trimmedPersona != (identity.persona ?? "")
                || trimmedSignature != (identity.signature ?? "")
                || formattedBirthday != identity.birthday
                || pickedImageData != nil
                || (removeAvatar && existingAvatarUrl != nil)
        }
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
                    TextField("身份名字", text: $name)
                        .focused($focusedField, equals: .name)
                        .submitLabel(.next)
                        .onSubmit { focusedField = .signature }
                        .disabled(isSaving)
                        .bbAuthField()
                        .onChange(of: name) { _, _ in hasEditedName = true }
                    if hasEditedName && !isNameValid {
                        BBInlineError(trimmedName.isEmpty ? "名字不能为空" : "名字最长 100 字")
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
                                Text("以这个身份聊天时，TA 会这样认识你")
                                    .font(.bbMessage)
                                    .foregroundStyle(Color.bbSubtext)
                                    .padding(.horizontal, 17)
                                    .padding(.vertical, 20)
                                    .allowsHitTesting(false)
                                    .accessibilityHidden(true)
                            }
                        }
                }

                BBPrimaryButton("完成", isLoading: isSaving, isDisabled: !isNameValid) {
                    focusedField = nil
                    Task { await save() }
                }

                if mode.isEditing, let onDeleteRequest {
                    deleteSection(onDeleteRequest: onDeleteRequest)
                }
            }
            .padding(20)
            .bbReadableWidth(560)
        }
        .scrollDismissesKeyboard(.interactively)
        .navigationTitle(mode.isEditing ? "编辑身份" : "新身份")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .cancellationAction) {
                Button(role: .close) {
                    if hasChanges {
                        confirmingDiscard = true
                    } else {
                        dismiss()
                    }
                }
                .accessibilityLabel("取消")
                .disabled(isSaving)
            }
        }
        .confirmationDialog("放弃未保存的修改？", isPresented: $confirmingDiscard, titleVisibility: .visible) {
            Button("放弃修改", role: .destructive) { dismiss() }
            Button("继续编辑", role: .cancel) {}
        }
        .interactiveDismissDisabled(hasChanges || isSaving)
        .sensoryFeedback(.success, trigger: savedFeedbackCount)
        .bbToast($toast)
    }

    /// 删除身份入口(编辑模式):可删时走父级预查;不可删(默认 / 最后一个)
    /// 时禁用并说明原因,与后端 409 语义对齐。
    private func deleteSection(onDeleteRequest: @escaping () -> Void) -> some View {
        VStack(spacing: 8) {
            Button(role: .destructive) {
                onDeleteRequest()
            } label: {
                Text("删除身份")
                    .font(.bbListTitle)
                    .frame(maxWidth: .infinity, minHeight: 44)
                    .contentShape(Rectangle())
            }
            .disabled(deleteDisabledReason != nil || isSaving)
            if let deleteDisabledReason {
                Text(deleteDisabledReason)
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }
        }
        .padding(.top, 8)
    }

    /// 选了新头像才上传;编辑模式不改头像时传 nil(保持原值)。
    private func uploadAvatarIfNeeded() async throws -> String? {
        guard let pickedImageData else { return nil }
        let asset = try await appState.client.uploadFile(data: pickedImageData, filename: "avatar.jpg")
        return appState.client.mediaURL(forMediaId: asset.id).absoluteString
    }

    private func save() async {
        guard !isSaving, isNameValid else { return }
        isSaving = true
        defer { isSaving = false }
        do {
            let avatarUrl = try await uploadAvatarIfNeeded()
            switch mode {
            case .create:
                _ = try await appState.identity.createIdentity(
                    username: trimmedName,
                    avatarUrl: avatarUrl,
                    persona: trimmedPersona.isEmpty ? nil : trimmedPersona,
                    signature: trimmedSignature.isEmpty ? nil : trimmedSignature,
                    birthday: formattedBirthday
                )
                onSaved("身份已创建")
            case let .edit(identity):
                let nameChanged = trimmedName != identity.username
                let personaChanged = trimmedPersona != (identity.persona ?? "")
                let signatureChanged = trimmedSignature != (identity.signature ?? "")
                let birthdayChanged = formattedBirthday != identity.birthday
                let shouldClearAvatar = removeAvatar && avatarUrl == nil && existingAvatarUrl != nil
                guard nameChanged || personaChanged || signatureChanged || birthdayChanged || avatarUrl != nil || shouldClearAvatar else {
                    savedFeedbackCount += 1
                    dismiss()
                    return
                }
                let clearPersona = personaChanged && trimmedPersona.isEmpty
                let clearSignature = signatureChanged && trimmedSignature.isEmpty
                let clearBirthday = birthdayChanged && formattedBirthday == nil
                _ = try await appState.identity.updateIdentity(
                    id: identity.id,
                    username: nameChanged ? trimmedName : nil,
                    avatarUrl: avatarUrl,
                    persona: (personaChanged && !clearPersona) ? trimmedPersona : nil,
                    signature: (signatureChanged && !clearSignature) ? trimmedSignature : nil,
                    birthday: (birthdayChanged && !clearBirthday) ? formattedBirthday : nil,
                    clearAvatar: shouldClearAvatar,
                    clearPersona: clearPersona,
                    clearSignature: clearSignature,
                    clearBirthday: clearBirthday
                )
                onSaved("已保存")
            }
            savedFeedbackCount += 1
            dismiss()
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("没保存成功，稍后再试", isError: true)
        }
    }
}

#Preview("浅色-新建") {
    NavigationStack {
        IdentityFormView(mode: .create) { _ in }
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.light)
}

#Preview("深色-编辑") {
    NavigationStack {
        IdentityFormView(mode: .edit(IdentityStore.Identity(
            id: "a", username: "安安", avatarUrl: nil, persona: "我是安安", isDefault: true
        ))) { _ in }
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.dark)
}
