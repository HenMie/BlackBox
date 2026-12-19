import SwiftUI
import CryptoKit
import PhotosUI
import Networking
import DesignSystem

/// 纯状态辅助：同一份创建输入在网络重试期间保持同一个 `Idempotency-Key` UUID，
/// 避免连点或弱网重试造成重复创建；表单字段变化或创建成功后自动重置。
struct CharacterCreateIdempotencyTracker: Equatable, Sendable {
    private(set) var currentKey: String?
    private(set) var fingerprint: String?
    private(set) var uploadedAvatarUrl: String?
    private(set) var createdCharacter: CharacterSummary?
    private let keyFactory: @Sendable () -> String

    init(keyFactory: @escaping @Sendable () -> String = IdempotencyKey.make) {
        self.keyFactory = keyFactory
    }

    static func == (lhs: Self, rhs: Self) -> Bool {
        lhs.currentKey == rhs.currentKey
            && lhs.fingerprint == rhs.fingerprint
            && lhs.uploadedAvatarUrl == rhs.uploadedAvatarUrl
            && lhs.createdCharacter == rhs.createdCharacter
    }

    static func makeFingerprint(name: String, imageData: Data?) -> String {
        let trimmed = name.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let imageData else { return "name:\(trimmed)|img:none" }
        let digest = SHA256.hash(data: imageData).map { String(format: "%02x", $0) }.joined()
        return "name:\(trimmed)|img:\(imageData.count):\(digest)"
    }

    mutating func sync(name: String, imageData: Data?) {
        let next = Self.makeFingerprint(name: name, imageData: imageData)
        if next != fingerprint {
            fingerprint = next
            currentKey = nil
            uploadedAvatarUrl = nil
            createdCharacter = nil
        }
    }

    mutating func keyForAttempt(name: String, imageData: Data?) -> String {
        sync(name: name, imageData: imageData)
        if let currentKey {
            return currentKey
        }
        let generated = keyFactory()
        currentKey = generated
        return generated
    }

    mutating func recordUploadedAvatar(url: String?, name: String, imageData: Data?) {
        sync(name: name, imageData: imageData)
        uploadedAvatarUrl = url
    }

    mutating func recordCreatedCharacter(_ character: CharacterSummary, name: String, imageData: Data?) {
        sync(name: name, imageData: imageData)
        createdCharacter = character
    }

    mutating func reset() {
        currentKey = nil
        fingerprint = nil
        uploadedAvatarUrl = nil
        createdCharacter = nil
    }
}

/// P5 创建 / 编辑伙伴。
/// 创建:名字(必填,空则禁用完成)+ 头像(可选,相册选图经 media 上传;
/// 不上传 = 首字淡染兜底)。编辑:名字 / 头像 / 记忆开关 + 底部删除伙伴。
/// 失败统一 toast + 停留表单,已填内容不丢(P5 错误态)。
struct CharacterFormView: View {
    enum Mode {
        case create
        case edit(CharacterSummary)

        var isEditing: Bool {
            if case .edit = self { return true }
            return false
        }
    }

    let mode: Mode
    /// 创建成功:(新伙伴, 新会话 id)。后端建角色不自动建会话,
    /// 表单成功后会用 `createConversation` 补建一个再回调(F3 落点进聊天页)。
    var onCreated: ((CharacterSummary, String) -> Void)?
    /// 编辑保存成功:回传最新资料。
    var onSaved: ((CharacterSummary) -> Void)?
    /// 删除伙伴成功。
    var onDeleted: (() -> Void)?

    @Environment(AppState.self) private var appState
    @Environment(\.dismiss) private var dismiss

    @State private var name: String
    @State private var memoryEnabled: Bool
    @State private var festivalsEnabled: Bool
    @State private var hasEditedName = false
    @State private var pickedImageData: Data?
    @State private var removeAvatar = false
    @State private var isSaving = false
    @State private var isDeleting = false
    @State private var showDeleteConfirm = false
    @State private var confirmingDiscard = false
    @State private var saveFeedbackCount = 0
    @State private var toast: BBToastMessage?
    /// 编辑模式下的实时模板与方案绑定状态（避免二次打开表达风格选择器时回显旧快照）。
    @State private var boundTemplateId: String?
    @State private var boundChatSchemeId: String?
    @State private var personaTemplateName: String?
    @State private var personaTemplateFailed = false
    @State private var pickerStore: PromptTemplatePickerStore?
    @State private var showAutomation = false
    @State private var createIdempotency = CharacterCreateIdempotencyTracker()
    @FocusState private var nameFocused: Bool

    private let existingAvatarUrl: String?

    init(
        mode: Mode,
        onCreated: ((CharacterSummary, String) -> Void)? = nil,
        onSaved: ((CharacterSummary) -> Void)? = nil,
        onDeleted: (() -> Void)? = nil
    ) {
        self.mode = mode
        self.onCreated = onCreated
        self.onSaved = onSaved
        self.onDeleted = onDeleted
        if case let .edit(character) = mode {
            existingAvatarUrl = character.avatarUrl
            _name = State(initialValue: character.name)
            _memoryEnabled = State(initialValue: character.memoryEnabled)
            _festivalsEnabled = State(initialValue: character.festivalsEnabled)
            _boundTemplateId = State(initialValue: character.promptTemplateId)
            _boundChatSchemeId = State(initialValue: character.chatSchemeId)
        } else {
            existingAvatarUrl = nil
            _name = State(initialValue: "")
            _memoryEnabled = State(initialValue: true)
            _festivalsEnabled = State(initialValue: true)
            _boundTemplateId = State(initialValue: nil)
            _boundChatSchemeId = State(initialValue: nil)
        }
    }

    var body: some View {
        ScrollView {
            VStack(spacing: 24) {
                avatarSection
                    .padding(.top, 24)

                VStack(alignment: .leading, spacing: 8) {
                    TextField("名字", text: $name)
                        .bbAuthField()
                        .focused($nameFocused)
                        .submitLabel(.done)
                        .onSubmit {
                            if isNameValid { Task { await save() } }
                        }
                        .disabled(isSaving || isDeleting)
                        .onChange(of: name) { _, newValue in
                            hasEditedName = true
                            if !mode.isEditing {
                                createIdempotency.sync(name: newValue, imageData: pickedImageData)
                            }
                        }
                    if hasEditedName && !isNameValid {
                        BBInlineError("名字不能为空")
                    }
                }

                if mode.isEditing {
                    VStack(spacing: 0) {
                        Toggle(isOn: $memoryEnabled) {
                            VStack(alignment: .leading, spacing: 2) {
                                Text("TA 的记忆")
                                    .font(.bbListTitle)
                                    .foregroundStyle(Color.bbInk)
                                Text("关闭后，TA 不会再记住新的对话")
                                    .font(.bbCaption)
                                    .foregroundStyle(Color.bbSubtext)
                            }
                        }
                        .tint(Color.bbAccent)
                        .padding(.horizontal, 14)
                        .padding(.vertical, 10)

                        BBRowDivider()

                        Toggle(isOn: $festivalsEnabled) {
                            VStack(alignment: .leading, spacing: 2) {
                                Text("日历显示节假日")
                                    .font(.bbListTitle)
                                    .foregroundStyle(Color.bbInk)
                                Text("开启后，在 TA 的日历里标注常见节假日")
                                    .font(.bbCaption)
                                    .foregroundStyle(Color.bbSubtext)
                            }
                        }
                        .tint(Color.bbAccent)
                        .padding(.horizontal, 14)
                        .padding(.vertical, 10)
                    }
                    .bbCardSurface(cornerRadius: 12)
                }

                BBPrimaryButton(mode.isEditing ? "保存" : "完成", isLoading: isSaving, isDisabled: !isNameValid) {
                    Task { await save() }
                }

                if mode.isEditing {
                    moreSettingsSection

                    Button(role: .destructive) {
                        showDeleteConfirm = true
                    } label: {
                        Group {
                            if isDeleting {
                                ProgressView()
                            } else {
                                Text("删除伙伴")
                            }
                        }
                        .frame(minHeight: 44)
                        .padding(.horizontal, 16)
                        .contentShape(Rectangle())
                    }
                    .font(.bbListTitle)
                    .foregroundStyle(Color.bbDanger)
                    .disabled(isSaving || isDeleting)
                    .padding(.top, 4)
                }
            }
            .padding(.horizontal, 24)
            .padding(.bottom, 32)
            .bbReadableWidth(560)
        }
        .background {
            if mode.isEditing {
                Color.bbBackground.ignoresSafeArea()
            }
        }
        .scrollDismissesKeyboard(.interactively)
        .navigationTitle(mode.isEditing ? "编辑伙伴" : "创建伙伴")
        .navigationBarTitleDisplayMode(.inline)
        // 编辑模式是 push 进来的二级页:隐藏底部 Tab 栏;
        // 创建模式是 sheet 呈现,此修饰符在 sheet 里没有 Tab 栏可作用,为无操作。
        .toolbar(.hidden, for: .tabBar)
        // 编辑模式仅在存在未保存的基础资料改动时拦截返回，平时保持系统边缘左滑返回畅通。
        .navigationBarBackButtonHidden(mode.isEditing && hasChanges)
        .toolbar {
            if !mode.isEditing {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) {
                        if hasChanges {
                            confirmingDiscard = true
                        } else {
                            dismiss()
                        }
                    }
                    .accessibilityLabel("取消")
                    .disabled(isSaving || isDeleting)
                }
            } else if hasChanges {
                ToolbarItem(placement: .topBarLeading) {
                    Button {
                        confirmingDiscard = true
                    } label: {
                        Image(systemName: "chevron.backward")
                    }
                    .accessibilityLabel("返回")
                    .disabled(isSaving || isDeleting)
                }
            }
        }
        .confirmationDialog("放弃未保存的修改？", isPresented: $confirmingDiscard, titleVisibility: .visible) {
            Button("放弃修改", role: .destructive) { dismiss() }
            Button("继续编辑", role: .cancel) {}
        }
        .alert("删除伙伴？", isPresented: $showDeleteConfirm) {
            Button("删除", role: .destructive) {
                Task { await deleteCharacter() }
            }
            Button("取消", role: .cancel) {}
        } message: {
            Text("删除伙伴将删除 TA 的全部记忆和所有对话。")
        }
        .task {
            if mode.isEditing { await loadPersonaTemplateName() }
        }
        .sheet(isPresented: Binding(
            get: { pickerStore != nil },
            set: { if !$0 { pickerStore = nil } }
        ), onDismiss: {
            if mode.isEditing {
                Task { await loadPersonaTemplateName() }
            }
        }) {
            if let pickerStore {
                PromptTemplatePickerSheet(store: pickerStore) { updated in
                    // 切换成功：更新实时模板绑定，避免二次打开选择器回显旧快照。
                    boundTemplateId = updated.promptTemplateId
                    boundChatSchemeId = updated.chatSchemeId
                    if let matched = pickerStore.templates.first(where: { $0.id == pickerStore.currentTemplateID }) {
                        personaTemplateName = matched.name
                    }
                    onSaved?(updated)
                }
            }
        }
        .bbToast($toast)
        .sensoryFeedback(.success, trigger: saveFeedbackCount)
        .sheet(isPresented: $showAutomation) {
            if case let .edit(character) = mode {
                CharacterAutomationView(characterId: character.id, client: appState.client,
                    onSessionExpired: { appState.noteSessionExpired() }) { updated in onSaved?(updated) }
            }
        }
        .interactiveDismissDisabled(hasChanges || isSaving || isDeleting)
    }

    // MARK: - 更多设置（即时生效子流程）

    /// 与上方「基础资料（需点保存）」明确分隔：表达风格与自动写日记/发动态进入独立子页，修改立即生效。
    private var moreSettingsSection: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Text("更多设置")
                    .font(.bbCaption.weight(.medium))
                    .foregroundStyle(Color.bbSubtext)
                Spacer()
                Text("以下修改立即生效")
                    .font(.caption2)
                    .foregroundStyle(Color.bbSubtext)
            }
            .padding(.horizontal, 4)

            VStack(alignment: .leading, spacing: 0) {
                personaTemplateRow
                Divider().overlay(Color.bbSeparator)
                    .padding(.leading, 14)
                automationRow
            }
            .bbCardSurface(cornerRadius: 16)
        }
        .padding(.top, 4)
    }

    /// 编辑模式的「表达风格」行：显示当前生效模板名（直绑 > 默认），
    /// 点开表达模板选择器弹层（使用最新绑定状态构造）。
    private var personaTemplateRow: some View {
        VStack(alignment: .leading, spacing: 0) {
            Button {
                guard case let .edit(character) = mode else { return }
                let freshCharacter = CharacterSummary(
                    id: character.id,
                    name: trimmedName.isEmpty ? character.name : trimmedName,
                    avatarUrl: character.avatarUrl,
                    memoryEnabled: memoryEnabled,
                    diaryEnabled: character.diaryEnabled,
                    createdAt: character.createdAt,
                    promptTemplateId: boundTemplateId,
                    chatSchemeId: boundChatSchemeId
                )
                pickerStore = PromptTemplatePickerStore(
                    character: freshCharacter,
                    client: appState.client,
                    onSessionExpired: { appState.noteSessionExpired() }
                )
            } label: {
                HStack(spacing: 10) {
                    Image(systemName: "text.bubble")
                        .font(.bbMessage)
                        .foregroundStyle(Color.bbSubtext)
                        .accessibilityHidden(true)
                    VStack(alignment: .leading, spacing: 2) {
                        Text("表达风格")
                            .font(.bbListTitle)
                            .foregroundStyle(Color.bbInk)
                        Text("调整 TA 的说话语气和风格")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                    }
                    Spacer(minLength: 8)
                    if personaTemplateFailed {
                        Label("没加载出来", systemImage: "exclamationmark.triangle")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbDanger)
                    } else if let personaTemplateName {
                        Text(personaTemplateName)
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                            .lineLimit(1)
                    } else {
                        ProgressView().controlSize(.mini)
                    }
                    Image(systemName: "chevron.right")
                        .font(.caption)
                        .foregroundStyle(Color.bbSubtext)
                        .accessibilityHidden(true)
                }
                .padding(.horizontal, 14)
                .padding(.vertical, 12)
                .frame(minHeight: 44)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .disabled(personaTemplateFailed)
            if personaTemplateFailed {
                Button {
                    Task { await loadPersonaTemplateName() }
                } label: {
                    Text("点这里重试")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbAccent)
                        .padding(.horizontal, 14)
                        .frame(minHeight: 44, alignment: .leading)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
            }
        }
    }

    private var automationRow: some View {
        Button {
            showAutomation = true
        } label: {
            HStack(spacing: 10) {
                Image(systemName: "calendar.badge.clock")
                    .font(.bbMessage)
                    .foregroundStyle(Color.bbSubtext)
                    .accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 2) {
                    Text("自动写日记与发动态")
                        .font(.bbListTitle)
                        .foregroundStyle(Color.bbInk)
                    Text("设定自动写作与发布时间")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                }
                Spacer(minLength: 8)
                Image(systemName: "chevron.right")
                    .font(.caption)
                    .foregroundStyle(Color.bbSubtext)
                    .accessibilityHidden(true)
            }
            .padding(.horizontal, 14)
            .padding(.vertical, 12)
            .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }

    private func loadPersonaTemplateName() async {
        guard case .edit = mode else { return }
        personaTemplateFailed = false
        do {
            let templates = try await appState.client.listPromptTemplates(scope: "chat")
                .map(PromptTemplateSummary.init)
            let currentId = PromptTemplateLogic.currentTemplateID(
                promptTemplateID: boundTemplateId,
                templates: templates
            )
            personaTemplateName = templates.first(where: { $0.id == currentId })?.name ?? "跟随默认"
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            personaTemplateFailed = true
        }
    }

    // MARK: - 头像

    private var displayedAvatarUrl: String? {
        removeAvatar ? nil : existingAvatarUrl
    }

    private var canRemoveAvatar: Bool {
        pickedImageData != nil || (!removeAvatar && existingAvatarUrl != nil)
    }

    private var avatarSection: some View {
        // 头像选择区与身份表单共用(Shared/AvatarPickerSection)。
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
        .onChange(of: pickedImageData) { _, newValue in
            if newValue != nil {
                removeAvatar = false
            }
            if !mode.isEditing {
                createIdempotency.sync(name: name, imageData: newValue)
            }
        }
        .disabled(isSaving)
    }

    // MARK: - 校验与提交

    private var trimmedName: String {
        name.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var isNameValid: Bool {
        !trimmedName.isEmpty
    }

    private var hasChanges: Bool {
        switch mode {
        case .create:
            return !trimmedName.isEmpty || pickedImageData != nil
        case let .edit(character):
            return trimmedName != character.name
                || memoryEnabled != character.memoryEnabled
                || festivalsEnabled != character.festivalsEnabled
                || pickedImageData != nil
                || (removeAvatar && existingAvatarUrl != nil)
        }
    }

    private func uploadAvatarIfNeeded() async throws -> String? {
        guard let pickedImageData else { return nil }
        let asset = try await appState.client.uploadFile(data: pickedImageData, filename: "avatar.jpg")
        return appState.client.mediaURL(forMediaId: asset.id).absoluteString
    }

    private func save() async {
        guard !isSaving, isNameValid else { return }
        isSaving = true
        defer { isSaving = false }

        switch mode {
        case .create:
            await create()
        case let .edit(character):
            await update(character)
        }
    }

    private func create() async {
        do {
            let attemptKey = createIdempotency.keyForAttempt(name: trimmedName, imageData: pickedImageData)
            let character: CharacterSummary
            if let existing = createIdempotency.createdCharacter {
                character = existing
            } else {
                let avatarUrl: String?
                if let cachedAvatar = createIdempotency.uploadedAvatarUrl {
                    avatarUrl = cachedAvatar
                } else {
                    let uploaded = try await uploadAvatarIfNeeded()
                    createIdempotency.recordUploadedAvatar(url: uploaded, name: trimmedName, imageData: pickedImageData)
                    avatarUrl = uploaded
                }
                let created = try await appState.client.createCharacter(
                    name: trimmedName,
                    avatarUrl: avatarUrl,
                    idempotencyKey: attemptKey
                )
                character = CharacterSummary(created)
                createIdempotency.recordCreatedCharacter(character, name: trimmedName, imageData: pickedImageData)
            }
            // 后端创建角色不附带会话:补建一个(绑当前身份,§5),创建成功即进聊天页(F3 最短闭环)。
            let conversation = try await appState.client.createConversation(
                characterId: character.id,
                userProfileId: appState.identity.current?.id
            )
            createIdempotency.reset()
            saveFeedbackCount += 1
            onCreated?(character, conversation.id)
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("没创建成功，请稍后再试", isError: true)
        }
    }

    private func update(_ character: CharacterSummary) async {
        do {
            let avatarUrl = try await uploadAvatarIfNeeded()
            let nameChanged = trimmedName != character.name
            let memoryChanged = memoryEnabled != character.memoryEnabled
            let festivalsChanged = festivalsEnabled != character.festivalsEnabled
            let shouldClearAvatar = removeAvatar && avatarUrl == nil && existingAvatarUrl != nil
            guard nameChanged || memoryChanged || festivalsChanged || avatarUrl != nil || shouldClearAvatar else {
                dismiss()
                return
            }
            let updated = try await appState.client.updateCharacter(
                id: character.id,
                name: nameChanged ? trimmedName : nil,
                avatarUrl: avatarUrl,
                clearAvatar: shouldClearAvatar,
                memoryEnabled: memoryChanged ? memoryEnabled : nil,
                festivalsEnabled: festivalsChanged ? festivalsEnabled : nil
            )
            saveFeedbackCount += 1
            onSaved?(CharacterSummary(updated))
            dismiss()
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("没保存成功，请稍后再试", isError: true)
        }
    }

    private func deleteCharacter() async {
        guard case let .edit(character) = mode, !isDeleting else { return }
        isDeleting = true
        defer { isDeleting = false }
        do {
            try await appState.client.deleteCharacter(id: character.id)
            onDeleted?()
            dismiss()
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("没删掉，请稍后再试", isError: true)
        }
    }
}

#Preview("创建 · 浅色") {
    NavigationStack {
        CharacterFormView(mode: .create)
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.light)
}

#Preview("编辑 · 深色") {
    NavigationStack {
        CharacterFormView(mode: .edit(CharacterSummary(
            id: "b3f6c8d2-0000-4000-8000-000000000002",
            name: "小满",
            avatarUrl: nil,
            memoryEnabled: true,
            createdAt: .now
        )))
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.dark)
}
