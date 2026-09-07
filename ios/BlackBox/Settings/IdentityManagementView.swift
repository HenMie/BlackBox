import SwiftUI
import Networking
import DesignSystem

/// 身份管理页(§3:管理 = 设置页「身份管理」;仅 `showsIdentityUI` 时从设置页进入)。
/// 列表(头像 + 名字 + 「默认」/「当前」标记)+ 新建 / 编辑 / 设为默认 / 删除。
/// 删除不级联(§7):点删除先查绑定会话——无会话走二次确认,有会话进引导页逐个删。
struct IdentityManagementView: View {
    /// 删除身份引导页的导航载体(身份 + 进入时查到的绑定会话)。
    struct GuideTarget: Identifiable, Hashable {
        let identity: IdentityStore.Identity
        let conversations: [BoundConversation]

        var id: String { identity.id }
    }

    @Environment(AppState.self) private var appState

    @State private var showCreateSheet = false
    @State private var editTarget: IdentityStore.Identity?
    @State private var guideTarget: GuideTarget?
    @State private var deleteConfirmTarget: IdentityStore.Identity?
    /// 点删除后的绑定会话预查中(一次网络请求,期间挡住重复点击)。
    @State private var isPreparingDelete = false
    @State private var isDeletingIdentity = false
    @State private var toast: BBToastMessage?

    private var identities: [IdentityStore.Identity] {
        appState.identity.identities
    }

    var body: some View {
        List {
            Section {
                ForEach(identities) { identity in
                    identityRow(identity)
                }
            } footer: {
                Text("身份是你与 TA 们相处时的不同样子。删除身份不会连带删除会话,需要先删掉该身份下的会话窗口。")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }
        }
        .listStyle(.insetGrouped)
        .listRowBackground(Color.bbCard)
        .listRowSeparatorTint(Color.bbSeparator)
        .scrollContentBackground(.hidden)
        .bbPaperBackdrop()
        .navigationTitle("身份管理")
        .navigationBarTitleDisplayMode(.inline)
        // 二级页:push 进来时隐藏底部 Tab 栏(返回时 SwiftUI 自动恢复)。
        .toolbar(.hidden, for: .tabBar)
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Button {
                    showCreateSheet = true
                } label: {
                    Image(systemName: "plus")
                        .foregroundStyle(Color.bbAccent)
                }
                .accessibilityLabel("新建身份")
            }
        }
        .overlay {
            if isPreparingDelete {
                ProgressView()
                    .padding(20)
                    .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                    .accessibilityLabel("正在检查")
            }
        }
        .refreshable { await appState.identity.load() }
        .sheet(isPresented: $showCreateSheet) {
            NavigationStack {
                IdentityFormView(mode: .create) { message in
                    toast = BBToastMessage(message)
                }
            }
        }
        .sheet(item: $editTarget) { identity in
            NavigationStack {
                IdentityFormView(mode: .edit(identity), onSaved: { message in
                    toast = BBToastMessage(message)
                }, deleteDisabledReason: deleteDisabledReason(for: identity), onDeleteRequest: {
                    // 编辑表单关闭后统一走删除预查(避免 sheet 与 alert/push 叠层打架)。
                    editTarget = nil
                    Task { await prepareDelete(identity) }
                })
            }
        }
        .navigationDestination(item: $guideTarget) { target in
            DeleteIdentityGuideView(
                identity: target.identity,
                initialConversations: target.conversations
            ) {
                toast = BBToastMessage("身份已删除")
            }
        }
        .alert("删除身份?", isPresented: Binding(
            get: { deleteConfirmTarget != nil },
            set: { if !$0 { deleteConfirmTarget = nil } }
        ), presenting: deleteConfirmTarget) { identity in
            Button("删除", role: .destructive) {
                Task { await deleteIdentity(identity) }
                deleteConfirmTarget = nil
            }
            Button("取消", role: .cancel) { deleteConfirmTarget = nil }
        } message: { identity in
            Text("「\(identity.username)」下没有会话窗口,删除后不可恢复")
        }
        .bbToast($toast)
    }

    // MARK: - 行

    private func identityRow(_ identity: IdentityStore.Identity) -> some View {
        Button {
            editTarget = identity
        } label: {
            HStack(spacing: 12) {
                CharacterAvatarView(name: identity.username, avatarUrl: identity.avatarUrl, size: 40)
                VStack(alignment: .leading, spacing: 2) {
                    Text(identity.username)
                        .font(.bbListTitle)
                        .foregroundStyle(Color.bbInk)
                    HStack(spacing: 6) {
                        if identity.isDefault {
                            Text("默认")
                                .font(.caption2)
                                .foregroundStyle(Color.bbSubtext)
                        }
                        if identity.id == appState.identity.current?.id {
                            Text("当前")
                                .font(.caption2)
                                .foregroundStyle(Color.bbAccent)
                        }
                    }
                }
                Spacer()
                if !identity.isDefault {
                    // 设为默认:行内操作(§3),成功 toast。
                    Button {
                        Task { await setDefault(identity) }
                    } label: {
                        Text("设为默认")
                            .font(.bbCaption)
                            .foregroundStyle(Color.bbAccent)
                    }
                    .buttonStyle(.plain)
                }
            }
            .padding(.vertical, 4)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(identity.username + (identity.isDefault ? ",默认身份" : ""))
    }

    // MARK: - 动作

    /// 删除按钮禁用原因(与后端 409 对齐):默认身份 / 最后一个身份。
    private func deleteDisabledReason(for identity: IdentityStore.Identity) -> String? {
        if identity.isDefault {
            return "默认身份不能删除,先把其他身份设为默认"
        }
        if identities.count <= 1 {
            return "至少保留一个身份"
        }
        return nil
    }

    private func setDefault(_ identity: IdentityStore.Identity) async {
        do {
            try await appState.identity.setDefaultIdentity(id: identity.id)
            toast = BBToastMessage("已把「\(identity.username)」设为默认身份")
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("没设置成功,稍后再试", isError: true)
        }
    }

    /// 删除预查(§7):无会话 → 二次确认;有会话 → 引导页逐个删。
    private func prepareDelete(_ identity: IdentityStore.Identity) async {
        guard !isPreparingDelete else { return }
        isPreparingDelete = true
        defer { isPreparingDelete = false }
        do {
            let bound = try await IdentityDeletionFlow.boundConversations(
                client: appState.client,
                profileId: identity.id
            )
            if bound.isEmpty {
                deleteConfirmTarget = identity
            } else {
                guideTarget = GuideTarget(identity: identity, conversations: bound)
            }
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("没检查成功,稍后再试", isError: true)
        }
    }

    /// 无会话身份的直接删除(二次确认后)。
    private func deleteIdentity(_ identity: IdentityStore.Identity) async {
        guard !isDeletingIdentity else { return }
        isDeletingIdentity = true
        defer { isDeletingIdentity = false }
        do {
            // 删的是当前身份时,IdentityStore 自动切回默认身份(回落逻辑)。
            try await appState.identity.deleteIdentity(id: identity.id)
            toast = BBToastMessage("身份已删除")
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch let error as APIError {
            // 409 兜底(预查后又绑上了会话):转引导页逐个删。
            if case .http(409, _, _, _) = error {
                toast = BBToastMessage("这个身份下还有会话,需要先删掉它们", isError: true)
            } else {
                toast = BBToastMessage("没删掉,稍后再试", isError: true)
            }
        } catch {
            toast = BBToastMessage("没删掉,稍后再试", isError: true)
        }
    }
}

#Preview("浅色") {
    NavigationStack {
        IdentityManagementView()
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.light)
}

#Preview("深色") {
    NavigationStack {
        IdentityManagementView()
    }
    .environment(AppState())
    .environment(AppState().avatarImages)
    .preferredColorScheme(.dark)
}
