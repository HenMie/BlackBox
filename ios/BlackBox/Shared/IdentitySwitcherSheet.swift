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
                            .accessibilityHidden(true)
                        VStack(alignment: .leading, spacing: 2) {
                            HStack(spacing: 6) {
                                Text(identity.username)
                                    .font(.bbListTitle)
                                    .foregroundStyle(Color.bbInk)
                                if identity.isDefault {
                                    Text("默认")
                                        .font(.caption2)
                                        .foregroundStyle(Color.bbSubtext)
                                }
                            }
                            if let persona = identity.persona?.trimmingCharacters(in: .whitespacesAndNewlines),
                               !persona.isEmpty
                            {
                                Text(persona)
                                    .font(.bbCaption)
                                    .foregroundStyle(Color.bbSubtext)
                                    .lineLimit(1)
                            }
                        }
                        Spacer()
                        if identity.id == currentId {
                            Image(systemName: "checkmark")
                                .font(.footnote)
                                .foregroundStyle(Color.bbAccent)
                                .accessibilityHidden(true)
                        }
                    }
                    .frame(minHeight: 44)
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .listRowBackground(Color.bbCard)
                .listRowSeparatorTint(Color.bbSeparator)
                .accessibilityLabel(identity.username + (identity.isDefault ? "，默认身份" : ""))
                .accessibilityValue(identity.id == currentId ? "当前使用" : "")
                .accessibilityAddTraits(identity.id == currentId ? .isSelected : [])
            }
            .listStyle(.insetGrouped)
            .scrollContentBackground(.hidden)
            .navigationTitle(title)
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
