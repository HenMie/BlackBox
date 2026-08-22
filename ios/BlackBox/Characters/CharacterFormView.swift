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
        .bbToast($toast)
        .interactiveDismissDisabled(isSaving || isDeleting)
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
