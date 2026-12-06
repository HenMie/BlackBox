import SwiftUI
import Networking
import DesignSystem

/// A4 第 2 层（切换）：伙伴编辑页「表达风格」行的弹层。
/// chat scope 模板列表（名字 / 默认标记 / 「N 个伙伴在用」），勾选 = 当前生效；
/// 选中即 PATCH 直绑，成功 toast；「管理模板」行进模板管理（编辑器），返回自动刷新列表。
struct PromptTemplatePickerSheet: View {
    @State var store: PromptTemplatePickerStore
    /// 切换成功：回传更新后的角色，调用方同步上层并刷新行显示。
    var onSwitched: (CharacterSummary) -> Void

    @Environment(\.dismiss) private var dismiss
    @State private var showManagement = false

    var body: some View {
        NavigationStack {
            content
                .navigationTitle("表达模板")
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(role: .close) { dismiss() }
                            .accessibilityLabel("完成")
                    }
                }
                .navigationDestination(isPresented: $showManagement) {
                    PromptTemplateListView(store: PromptTemplateListStore(
                        client: store.client,
                        initialScope: "chat",
                        characterId: store.characterId,
                        characterName: store.characterName,
                        onAppliedToCharacter: { updated in
                            store.noteExternalSwitch(to: updated)
                            onSwitched(updated)
                        },
                        onSessionExpired: store.onSessionExpired
                    ))
                }
                .onChange(of: showManagement) { wasShowing, isShowing in
                    if wasShowing && !isShowing {
                        Task { await store.load() }
                    }
                }
        }
        .tint(Color.bbAccent)
        .presentationDetents([.medium, .large])
        .presentationSizing(.form)
        .task { await store.load() }
        .bbToast(Binding(
            get: { store.toast },
            set: { store.toast = $0 }
        ))
    }

    @ViewBuilder
    private var content: some View {
        switch store.phase {
        case .loading:
            List(0 ..< 4, id: \.self) { _ in
                RoundedRectangle(cornerRadius: 6, style: .continuous)
                    .fill(Color.bbSeparator)
                    .frame(height: 18)
                    .listRowBackground(Color.clear)
                    .listRowSeparator(.hidden)
            }
            .listStyle(.plain)
            .scrollContentBackground(.hidden)
            .scrollDisabled(true)
            .accessibilityElement(children: .ignore)
            .accessibilityLabel("正在加载表达模板")
        case .failed:
            VStack {
                Spacer()
                Button {
                    Task { await store.load() }
                } label: {
                    Label("没加载出来，点这里重试", systemImage: "arrow.clockwise")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                        .frame(minHeight: 44)
                        .padding(.horizontal, 16)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                Spacer()
            }
            .frame(maxWidth: .infinity)
        case .loaded:
            loadedList
        }
    }

    private var loadedList: some View {
        List {
            Section {
                if store.hasSchemeBinding {
                    Text("当前使用旧版方案；在这里选择新模板后会直接生效。")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                }
                ForEach(store.templates) { template in
                    let isSelected = template.id == store.currentTemplateID
                    Button {
                        Task {
                            if let updated = await store.select(template) {
                                onSwitched(updated)
                            }
                        }
                    } label: {
                        HStack(spacing: 10) {
                            VStack(alignment: .leading, spacing: 3) {
                                HStack(spacing: 6) {
                                    Text(template.name)
                                        .font(.bbListTitle)
                                        .foregroundStyle(Color.bbInk)
                                    if template.isDefault {
                                        Text("默认")
                                            .font(.caption2)
                                            .foregroundStyle(Color.bbSubtext)
                                    }
                                }
                                Text("\(template.boundCharacterCount) 个伙伴在用")
                                    .font(.bbCaption)
                                    .monospacedDigit()
                                    .foregroundStyle(Color.bbSubtext)
                            }
                            Spacer()
                            if store.switchingTemplateID == template.id {
                                ProgressView().controlSize(.small)
                            } else if isSelected {
                                Image(systemName: "checkmark")
                                    .font(.body.weight(.medium))
                                    .foregroundStyle(Color.bbAccent)
                                    .accessibilityHidden(true)
                            }
                        }
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .disabled(store.switchingTemplateID != nil)
                    .accessibilityValue(isSelected ? "当前使用" : "")
                    .accessibilityAddTraits(isSelected ? .isSelected : [])
                }
            }
            .listRowBackground(Color.bbCard)
            .listRowSeparatorTint(Color.bbSeparator)

            Section {
                Button {
                    showManagement = true
                } label: {
                    Label("管理模板", systemImage: "square.and.pencil")
                        .font(.bbListTitle)
                        .foregroundStyle(Color.bbAccent)
                }
                .buttonStyle(.plain)
            }
            .listRowBackground(Color.bbCard)
            .listRowSeparatorTint(Color.bbSeparator)
        }
        .listStyle(.insetGrouped)
        .scrollContentBackground(.hidden)
        .refreshable { await store.load() }
    }
}

#Preview("浅色") {
    PromptTemplatePickerSheet(
        store: PromptTemplatePickerStore(
            character: CharacterSummary(
                id: "b3f6c8d2-0000-4000-8000-000000000003",
                name: "小满",
                avatarUrl: nil,
                memoryEnabled: true,
                createdAt: .now
            ),
            client: AppState().client,
            onSessionExpired: {}
        ),
        onSwitched: { _ in }
    )
    .preferredColorScheme(.light)
}
