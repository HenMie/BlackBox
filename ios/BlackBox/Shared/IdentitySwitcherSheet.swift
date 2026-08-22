import SwiftUI
import DesignSystem

/// 身份选择 sheet(§3/§5):头像 + 名字 + "默认"标记,当前身份带选中勾。
/// 我的页身份卡切换(全部身份)与伙伴主页「换个身份聊」(其他身份)共用。
struct IdentitySwitcherSheet: View {
    let title: String
    let identities: [IdentityStore.Identity]
    /// 当前身份 id;传 nil 表示不标选中(「换个身份聊」场景只列其他身份)。
    let currentId: String?
    let onSelect: (IdentityStore.Identity) -> Void

    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            List(identities) { identity in
                Button {
                    onSelect(identity)
                } label: {
                    HStack(spacing: 12) {
                        CharacterAvatarView(name: identity.username, avatarUrl: identity.avatarUrl, size: 40)
                        Text(identity.username)
                            .font(.bbListTitle)
                            .foregroundStyle(Color.bbInk)
                        if identity.isDefault {
                            Text("默认")
                                .font(.caption2)
                                .foregroundStyle(Color.bbSubtext)
                        }
                        Spacer()
                        if identity.id == currentId {
                            Image(systemName: "checkmark")
                                .font(.footnote)
                                .foregroundStyle(Color.bbAccent)
                        }
                    }
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel(identity.username + (identity.isDefault ? ",默认身份" : ""))
            }
            .listStyle(.plain)
            .scrollContentBackground(.hidden)
            .background(Color.bbBackground)
            .navigationTitle(title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("取消") { dismiss() }
                        .foregroundStyle(Color.bbSubtext)
                }
            }
        }
    }
}

#Preview("浅色") {
    IdentitySwitcherSheet(
        title: "切换身份",
        identities: [
            IdentityStore.Identity(id: "a", username: "安安", avatarUrl: nil, isDefault: true),
            IdentityStore.Identity(id: "b", username: "夜行者", avatarUrl: nil, isDefault: false)
        ],
        currentId: "a"
    ) { _ in }
    .environment(AppState().avatarImages)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    IdentitySwitcherSheet(
        title: "换个身份聊",
        identities: [
            IdentityStore.Identity(id: "b", username: "夜行者", avatarUrl: nil, isDefault: false)
        ],
        currentId: nil
    ) { _ in }
    .environment(AppState().avatarImages)
    .preferredColorScheme(.dark)
}
