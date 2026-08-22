import SwiftUI
import PhotosUI
import Networking
import DesignSystem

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
    @State private var hasEditedName = false
    @State private var pickedImageData: Data?
    @State private var isSaving = false
    @State private var isDeleting = false
    @State private var showDeleteConfirm = false
    @State private var toast: BBToastMessage?
    /// A4 人格模板行(编辑模式):当前生效模板名;点开切换器弹层。
    @State private var personaTemplateName: String?
    @State private var personaTemplateFailed = false
    @State private var pickerStore: PromptTemplatePickerStore?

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
        } else {
            existingAvatarUrl = nil
            _name = State(initialValue: "")
            _memoryEnabled = State(initialValue: true)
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
                        .onChange(of: name) { _, _ in hasEditedName = true }
                    if hasEditedName && !isNameValid {
                        Text("名字不能为空")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbDanger)
                    }
                }

                if mode.isEditing {
                    Toggle(isOn: $memoryEnabled) {
                        VStack(alignment: .leading, spacing: 2) {
                            Text("TA 的记忆")
                                .font(.bbListTitle)
                                .foregroundStyle(Color.bbInk)
                            Text("关闭后,TA 不会再记住新的对话")
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbSubtext)
                        }
                    }
                    .tint(Color.bbAccent)
                    .padding(.horizontal, 14)
                    .padding(.vertical, 10)
                    .background(
                        Color.bbCard,
                        in: RoundedRectangle(cornerRadius: 12, style: .continuous)
                    )

                    personaTemplateRow
                }

                BBPrimaryButton("完成", isLoading: isSaving, isDisabled: !isNameValid) {
                    Task { await save() }
                }

                if mode.isEditing {
                    Button(role: .destructive) {
                        showDeleteConfirm = true
                    } label: {
                        if isDeleting {
                            ProgressView()
                        } else {
                            Text("删除伙伴")
                        }
                    }
                    .font(.bbListTitle)
                    .foregroundStyle(Color.bbDanger)
                    .disabled(isSaving || isDeleting)
                    .padding(.top, 8)
                }
            }
            .padding(.horizontal, 24)
            .padding(.bottom, 32)
        }
        .background(Color.bbBackground.ignoresSafeArea())
        .scrollDismissesKeyboard(.interactively)
        .navigationTitle(mode.isEditing ? "编辑伙伴" : "创建伙伴")
        .navigationBarTitleDisplayMode(.inline)
        // 编辑模式是 push 进来的二级页:隐藏底部 Tab 栏;
        // 创建模式是 sheet 呈现,此修饰符在 sheet 里没有 Tab 栏可作用,为无操作。
        .toolbar(.hidden, for: .tabBar)
        .toolbar {
            if !mode.isEditing {
                ToolbarItem(placement: .cancellationAction) {
                    Button("取消") { dismiss() }
                        .foregroundStyle(Color.bbSubtext)
                }
            }
        }
        .alert("删除伙伴?", isPresented: $showDeleteConfirm) {
            Button("删除", role: .destructive) {
                Task { await deleteCharacter() }
            }
            Button("取消", role: .cancel) {}
        } message: {
            Text("删除伙伴将删除 TA 的全部记忆和所有会话")
        }
        .task {
            if mode.isEditing { await loadPersonaTemplateName() }
        }
        .sheet(isPresented: Binding(
            get: { pickerStore != nil },
            set: { if !$0 { pickerStore = nil } }
        )) {
            if let pickerStore {
                PromptTemplatePickerSheet(store: pickerStore) { updated in
                    // 切换成功:行内名字立即更新,并同步上层(伙伴主页"人格模板"行会重载)。
                    personaTemplateName = pickerStore.templates
                        .first(where: { $0.id == pickerStore.currentTemplateID })?.name
                    onSaved?(updated)
                }
            }
        }
        .bbToast($toast)
        .interactiveDismissDisabled(isSaving || isDeleting)
    }

    // MARK: - A4 人格模板(切换)

    /// 编辑模式的"人格模板"行:显示当前生效模板名(直绑 > 默认),
    /// 点开切换器弹层(chat scope 模板列表,选中即 PATCH 直绑)。
    private var personaTemplateRow: some View {
        VStack(alignment: .leading, spacing: 2) {
            Button {
                guard case let .edit(character) = mode else { return }
                pickerStore = PromptTemplatePickerStore(
                    character: character,
                    client: appState.client,
                    onSessionExpired: { appState.noteSessionExpired() }
                )
            } label: {
                HStack {
                    VStack(alignment: .leading, spacing: 2) {
                        Text("人格模板")
                            .font(.bbListTitle)
                            .foregroundStyle(Color.bbInk)
                        Text("决定 TA 怎么思考和说话")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbSubtext)
                    }
                    Spacer()
                    if personaTemplateFailed {
                        Text("没加载出来")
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
                }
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
                }
                .buttonStyle(.plain)
            }
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 10)
        .background(
            Color.bbCard,
            in: RoundedRectangle(cornerRadius: 12, style: .continuous)
        )
    }

    private func loadPersonaTemplateName() async {
        guard case let .edit(character) = mode else { return }
        personaTemplateFailed = false
        do {
            let templates = try await appState.client.listPromptTemplates(scope: "chat")
                .map(PromptTemplateSummary.init)
            let currentId = PromptTemplateLogic.currentTemplateID(
                promptTemplateID: character.promptTemplateId,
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

    private var avatarSection: some View {
        AvatarPickerSection(
            pickedImageData: $pickedImageData,
            name: name,
            existingAvatarUrl: existingAvatarUrl
        )
    }

    /// 头像选择区:PhotosPicker + 预览 + 说明文案。
    /// PhotosPicker 的 label 闭包是非隔离上下文,引用 MainActor 状态会有告警,
    /// 因此 label 只放透明热区,预览与角标画在它下面。
    private struct AvatarPickerSection: View {
        @Binding var pickedImageData: Data?
        let name: String
        let existingAvatarUrl: String?

        @State private var pickedItem: PhotosPickerItem?

        var body: some View {
            VStack(spacing: 8) {
                ZStack(alignment: .bottomTrailing) {
                    preview
                    PhotosPicker(selection: $pickedItem, matching: .images, photoLibrary: .shared()) {
                        Color.clear
                            .frame(width: 96, height: 96)
                            .contentShape(Circle())
                    }
                    .buttonStyle(.plain)
                    Image(systemName: "camera.fill")
                        .font(.system(size: 12))
                        .foregroundStyle(Color.bbOnAccent)
                        .padding(6)
                        .background(Color.bbAccent, in: Circle())
                        .allowsHitTesting(false)
                }
                Text("头像可选,不选就用名字首字")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }
            .onChange(of: pickedItem) { _, newValue in
                Task { await loadPickedImage(newValue) }
            }
        }

        /// 头像预览:新选图 > 已有头像 > 首字兜底。
        @ViewBuilder
        private var preview: some View {
            if let pickedImageData, let image = UIImage(data: pickedImageData) {
                Image(uiImage: image)
                    .resizable()
                    .scaledToFill()
                    .frame(width: 96, height: 96)
                    .clipShape(Circle())
            } else {
                CharacterAvatarView(name: name.isEmpty ? "✦" : name, avatarUrl: existingAvatarUrl, size: 96)
            }
        }

        private func loadPickedImage(_ item: PhotosPickerItem?) async {
            guard let item,
                  let data = try? await item.loadTransferable(type: Data.self) else { return }
            // 统一压成 jpeg 上传,控制体积。
            if let image = UIImage(data: data), let jpeg = image.jpegData(compressionQuality: 0.85) {
                pickedImageData = jpeg
            } else {
                pickedImageData = data
            }
        }
    }

    // MARK: - 校验与提交

    private var trimmedName: String {
        name.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    private var isNameValid: Bool {
        !trimmedName.isEmpty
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
            let avatarUrl = try await uploadAvatarIfNeeded()
            let character = try await appState.client.createCharacter(name: trimmedName, avatarUrl: avatarUrl)
            // 后端创建角色不附带会话:补建一个,创建成功即进聊天页(F3 最短闭环)。
            let conversation = try await appState.client.createConversation(characterId: character.id)
            onCreated?(CharacterSummary(character), conversation.id)
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("没创建成功,稍后再试", isError: true)
        }
    }

    private func update(_ character: CharacterSummary) async {
        do {
            let avatarUrl = try await uploadAvatarIfNeeded()
            let nameChanged = trimmedName != character.name
            let memoryChanged = memoryEnabled != character.memoryEnabled
            guard nameChanged || memoryChanged || avatarUrl != nil else {
                dismiss()
                return
            }
            let updated = try await appState.client.updateCharacter(
                id: character.id,
                name: nameChanged ? trimmedName : nil,
                avatarUrl: avatarUrl,
                memoryEnabled: memoryChanged ? memoryEnabled : nil
            )
            onSaved?(CharacterSummary(updated))
            dismiss()
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("没保存成功,稍后再试", isError: true)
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
            toast = BBToastMessage("没删掉,稍后再试", isError: true)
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
