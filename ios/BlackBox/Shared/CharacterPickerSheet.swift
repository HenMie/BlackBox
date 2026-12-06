import SwiftUI
import DesignSystem

/// 伙伴选择 sheet(发现页「日记」等多伙伴入口共用):头像 + 名字,点选即回。
/// 单伙伴场景调用方直接进目标页,不会弹到这里。
struct CharacterPickerSheet: View {
    let title: String
    let characters: [CharacterSummary]
    let onSelect: (CharacterSummary) -> Void

    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            List(characters) { character in
                Button {
                    onSelect(character)
                } label: {
                    HStack(spacing: 12) {
                        CharacterAvatarView(
                            name: character.name,
                            avatarUrl: character.avatarUrl,
                            size: 40
                        )
                        .accessibilityHidden(true)
                        Text(character.name)
                            .font(.bbListTitle)
                            .foregroundStyle(Color.bbInk)
                        Spacer()
                    }
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .listRowBackground(Color.bbCard)
                .listRowSeparatorTint(Color.bbSeparator)
            }
            .listStyle(.insetGrouped)
            .scrollContentBackground(.hidden)
            .navigationTitle(title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(role: .close) { dismiss() }
                        .accessibilityLabel("关闭")
                }
            }
        }
        .tint(Color.bbAccent)
        .presentationDetents([.medium, .large])
        .presentationSizing(.form)
    }
}

#Preview {
    CharacterPickerSheet(
        title: "选一个伙伴",
        characters: [
            CharacterSummary(
                id: "b3f6c8d2-0000-4000-8000-000000000003",
                name: "小满",
                avatarUrl: nil,
                memoryEnabled: true,
                diaryEnabled: true,
                createdAt: .now
            ),
        ]
    ) { _ in }
}
