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
    @State private var settingDefaultId: String?
    @State private var toast: BBToastMessage?
    @State private var successHaptic = 0

    private var identities: [IdentityStore.Identity] {
        appState.identity.identities
    }

    var body: some View {
        List {
            Section {
                ForEach(identities) { identity in
                    identityRow(identity)
                        .listRowBackground(Color.bbCard)
                        .listRowSeparatorTint(Color.bbSeparator)
                }
            } footer: {
                Text("身份是你与 TA 相处时的不同称呼与形象。")
                    .font(.bbCaption)
                    .foregroundStyle(Color.bbSubtext)
            }
        }
        .listStyle(.insetGrouped)
        .scrollContentBackground(.hidden)
        .bbPaperBackdrop()
        .disabled(isPreparingDelete)
        .accessibilityHidden(isPreparingDelete)
        .navigationTitle("身份管理")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar(.hidden, for: .tabBar)
        .toolbar {
            ToolbarItem(placement: .primaryAction) {
                Button {
                    showCreateSheet = true
                } label: {
                    Image(systemName: "plus")
                }
                .accessibilityLabel("新建身份")
                .keyboardShortcut("n", modifiers: .command)
            }
        }
        .overlay {
            if isPreparingDelete {
                VStack(spacing: 10) {
                    ProgressView()
                    Text("正在检查对话…")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                }
                .padding(.horizontal, 22)
                .padding(.vertical, 18)
                .bbFloatingGlass(cornerRadius: 16)
                .accessibilityElement(children: .combine)
                .accessibilityLabel("正在检查关联对话")
            }
        }
        .refreshable { await appState.identity.load() }
        .sheet(isPresented: $showCreateSheet) {
            NavigationStack {
                IdentityFormView(mode: .create) { message in
                    toast = BBToastMessage(message)
                    successHaptic += 1
                }
            }
            .presentationSizing(.form)
        }
        .sheet(item: $editTarget) { identity in
            NavigationStack {
                IdentityFormView(mode: .edit(identity), onSaved: { message in
                    toast = BBToastMessage(message)
                    successHaptic += 1
                }, deleteDisabledReason: deleteDisabledReason(for: identity), onDeleteRequest: {
                    editTarget = nil
                    Task { await prepareDelete(identity) }
                })
            }
            .presentationSizing(.form)
        }
        .navigationDestination(item: $guideTarget) { target in
            DeleteIdentityGuideView(
                identity: target.identity,
                initialConversations: target.conversations
            ) {
                toast = BBToastMessage("身份已删除")
                successHaptic += 1
            }
        }
        .alert("删除身份？", isPresented: Binding(
            get: { deleteConfirmTarget != nil },
            set: { if !$0 { deleteConfirmTarget = nil } }
        ), presenting: deleteConfirmTarget) { identity in
            Button("删除", role: .destructive) {
                Task { await deleteIdentity(identity) }
                deleteConfirmTarget = nil
            }
            Button("取消", role: .cancel) { deleteConfirmTarget = nil }
        } message: { identity in
            Text("「\(identity.username)」下没有对话，删除后不可恢复。")
        }
        .bbToast($toast)
        .sensoryFeedback(.success, trigger: successHaptic)
    }

    // MARK: - 行（平级交互，杜绝嵌套 Button）

    private func identityRow(_ identity: IdentityStore.Identity) -> some View {
        let isCurrent = identity.id == appState.identity.current?.id
        var statusTags: [String] = []
        if identity.isDefault { statusTags.append("默认身份") }
        if isCurrent { statusTags.append("当前使用") }
        let rowSummary = statusTags.isEmpty
            ? identity.username
            : "\(identity.username)，\(statusTags.joined(separator: "，"))"

        return HStack(spacing: 12) {
            Button {
                editTarget = identity
            } label: {
                HStack(spacing: 12) {
                    CharacterAvatarView(name: identity.username, avatarUrl: identity.avatarUrl, size: 40)
                        .accessibilityHidden(true)
                    VStack(alignment: .leading, spacing: 2) {
                        Text(identity.username)
                            .font(.bbListTitle)
                            .foregroundStyle(Color.bbInk)
                        if identity.isDefault || isCurrent {
                            HStack(spacing: 6) {
                                if identity.isDefault {
                                    Text("默认")
                                        .font(.caption2)
                                        .foregroundStyle(Color.bbSubtext)
                                }
                                if isCurrent {
                                    Text("当前")
                                        .font(.caption2)
                                        .foregroundStyle(Color.bbAccent)
                                }
                            }
                        }
                    }
                    Spacer(minLength: 8)
                }
                .frame(minHeight: 44)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityElement(children: .combine)
            .accessibilityLabel(rowSummary)
            .accessibilityHint("点按编辑身份资料")

            if !identity.isDefault {
                Button {
                    Task { await setDefault(identity) }
                } label: {
                    if settingDefaultId == identity.id {
                        ProgressView()
                            .controlSize(.small)
                            .frame(minWidth: 44, minHeight: 44)
                    } else {
                        Text("设为默认")
                            .font(.bbCaption.weight(.medium))
                            .foregroundStyle(Color.bbAccent)
                            .padding(.horizontal, 10)
                            .frame(minHeight: 44)
                            .contentShape(Rectangle())
                    }
                }
                .buttonStyle(.plain)
                .disabled(settingDefaultId != nil)
                .accessibilityLabel("把 \(identity.username) 设为默认身份")
            }
        }
        .padding(.vertical, 2)
    }

    // MARK: - 动作

    private func deleteDisabledReason(for identity: IdentityStore.Identity) -> String? {
        if identity.isDefault {
            return "默认身份不能删除，先把其他身份设为默认"
        }
        if identities.count <= 1 {
            return "至少保留一个身份"
        }
        return nil
    }

    private func setDefault(_ identity: IdentityStore.Identity) async {
        guard settingDefaultId == nil else { return }
        settingDefaultId = identity.id
        defer { settingDefaultId = nil }
        do {
            try await appState.identity.setDefaultIdentity(id: identity.id)
            toast = BBToastMessage("已把「\(identity.username)」设为默认身份")
            successHaptic += 1
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch {
            toast = BBToastMessage("没设置成功，稍后再试", isError: true)
        }
    }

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
            toast = BBToastMessage("没检查成功，稍后再试", isError: true)
        }
    }

    private func deleteIdentity(_ identity: IdentityStore.Identity) async {
        guard !isDeletingIdentity else { return }
        isDeletingIdentity = true
        defer { isDeletingIdentity = false }
        do {
            try await appState.identity.deleteIdentity(id: identity.id)
            toast = BBToastMessage("身份已删除")
            successHaptic += 1
        } catch APIError.unauthenticated {
            appState.noteSessionExpired()
        } catch let error as APIError {
            if case .http(409, _, _, _) = error {
                toast = BBToastMessage("这个身份下还有对话，需要先清空它们", isError: true)
            } else {
                toast = BBToastMessage("没删掉，稍后再试", isError: true)
            }
        } catch {
            toast = BBToastMessage("没删掉，稍后再试", isError: true)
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
