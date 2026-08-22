import SwiftUI
import DesignSystem

/// 编辑个人资料(P8 账号 / P9 资料卡点入):一期只开放改名
/// (auth/me PATCH);邮箱只读展示,头像一期不可改(首字/已设图兜底)。
struct ProfileEditView: View {
    let store: ProfileStore

    @Environment(\.dismiss) private var dismiss

    @State private var name: String
    @State private var isSaving = false

    init(store: ProfileStore) {
        self.store = store
        _name = State(initialValue: store.username)
    }

    private var trimmedName: String {
        name.trimmingCharacters(in: .whitespacesAndNewlines)
    }

    var body: some View {
        ScrollView {
            VStack(spacing: 24) {
                CharacterAvatarView(name: store.username, avatarUrl: store.avatarUrl, size: 96)
                    .padding(.top, 24)

                VStack(alignment: .leading, spacing: 8) {
                    TextField("用户名", text: $name)
                        .bbAuthField()
                    Text("邮箱:\(store.email)")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(.horizontal, 4)
                }

                BBPrimaryButton(
                    "完成",
                    isLoading: isSaving,
                    isDisabled: trimmedName.isEmpty || trimmedName == store.username
                ) {
                    Task { await save() }
                }
            }
            .padding(.horizontal, 24)
            .padding(.bottom, 32)
        }
        .background(Color.bbBackground.ignoresSafeArea())
        .scrollDismissesKeyboard(.interactively)
        .navigationTitle("个人资料")
        .navigationBarTitleDisplayMode(.inline)
        // 二级页:push 进来时隐藏底部 Tab 栏(返回时 SwiftUI 自动恢复)。
        .toolbar(.hidden, for: .tabBar)
        .bbToast(Binding(
            get: { store.toast },
            set: { store.toast = $0 }
        ))
    }

    private func save() async {
        guard !isSaving else { return }
        isSaving = true
        defer { isSaving = false }
        if await store.saveUsername(name) {
            dismiss()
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
