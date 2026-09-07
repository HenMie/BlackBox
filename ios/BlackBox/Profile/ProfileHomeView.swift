import SwiftUI
import DesignSystem

/// P9 我的 Tab 主页:身份卡(当前身份头像 + 名字 + 邮箱;多身份可点出切换 sheet,§3)
/// + 列表(设置 / 用量统计 / 数据备份 / 帮助与反馈 / 关于)。列表很短,接受它短,不硬凑。
struct ProfileHomeView: View {
    enum Destination: Hashable {
        case settings
        case usage
        case backup
        case promptTemplates
        case feedback
        case about
    }

    @Environment(AppState.self) private var appState
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    @State private var store: ProfileStore?
    @State private var destination: Destination?
    @State private var showIdentitySheet = false
    @State private var toast: BBToastMessage?
    /// 区块错落入场标记(首次出现时置真,减弱动效下瞬时到位)。
    @State private var appeared = false

    var body: some View {
        NavigationStack {
            content
                .bbPaperBackdrop()
                .onAppear { appeared = true }
                .navigationTitle("我的")
                .task { await prepareAndLoad() }
                .refreshable { await store?.load() }
                .navigationDestination(item: $destination) { destination in
                    switch destination {
                    case .settings:
                        if let store { SettingsView(profile: store) }
                    case .usage:
                        UsageView(store: UsageStore(
                            client: appState.client,
                            onSessionExpired: { appState.noteSessionExpired() }
                        ))
                    case .backup:
                        if let owner = appState.identity.userId {
                            BackupManagementView(store: BackupStore(
                                client: appState.client, ownerUserId: owner,
                                timeZone: appState.timezoneSelection.timeZone,
                                onSessionExpired: { appState.noteSessionExpired() }
                            ))
                        }
                    case .promptTemplates:
                        PromptTemplateListView(store: PromptTemplateListStore(
                            client: appState.client,
                            onSessionExpired: { appState.noteSessionExpired() }
                        ))
                    case .feedback:
                        FeedbackFormView { toast = BBToastMessage("已提交,感谢反馈") }
                    case .about:
                        AboutView()
                    }
                }
                .sheet(isPresented: $showIdentitySheet) {
                    IdentitySwitcherSheet(
                        title: "切换身份",
                        identities: appState.identity.identities,
                        currentId: appState.identity.current?.id
                    ) { identity in
                        showIdentitySheet = false
                        switchIdentity(to: identity)
                    }
                    .presentationDetents([.medium])
                }
                .bbToast($toast)
        }
    }

    @ViewBuilder
    private var content: some View {
        switch store?.phase ?? .loading {
        case .loading:
            profileSkeleton
        case .failed:
            VStack {
                Spacer()
                Button {
                    Task { await store?.load() }
                } label: {
                    Label("没加载出来,点这里重试", systemImage: "arrow.clockwise")
                        .font(.bbCaption)
                        .foregroundStyle(Color.bbSubtext)
                }
                Spacer()
            }
            .frame(maxWidth: .infinity)
        case .loaded:
            if let store { loaded(store) }
        }
    }

    private var profileSkeleton: some View {
        VStack(spacing: 20) {
            RoundedRectangle(cornerRadius: 16, style: .continuous)
                .fill(Color.bbSeparator)
                .frame(height: 84)
                .padding(.horizontal, 16)
                .padding(.top, 20)
            Spacer()
        }
        .accessibilityHidden(true)
    }

    private func loaded(_ store: ProfileStore) -> some View {
        ScrollView {
            VStack(spacing: 20) {
                // 身份小 hero(§3):展示当前身份(头像/名字来自 IdentityStore);
                // 多身份可点出切换 sheet,单身份不可点、无切换(零噪音)。
                identityHero(store)
                    .bbStaggeredEntrance(appeared: appeared, order: 0, reduceMotion: reduceMotion)

                BBCardSection {
                    BBSettingsRow(title: "设置", systemImage: "gearshape", showsChevron: true) {
                        destination = .settings
                    }
                    BBRowDivider()
                    BBSettingsRow(title: "用量统计", systemImage: "gauge", showsChevron: true) {
                        destination = .usage
                    }
                    BBRowDivider()
                    BBSettingsRow(title: "数据备份", systemImage: "externaldrive", showsChevron: true) {
                        destination = .backup
                    }
                    BBRowDivider()
                    BBSettingsRow(title: "人格模板", systemImage: "text.alignleft", showsChevron: true) {
                        destination = .promptTemplates
                    }
                    BBRowDivider()
                    BBSettingsRow(title: "帮助与反馈", systemImage: "questionmark.circle", showsChevron: true) {
                        destination = .feedback
                    }
                    BBRowDivider()
                    BBSettingsRow(title: "关于", systemImage: "info.circle", showsChevron: true) {
                        destination = .about
                    }
                }
                .bbStaggeredEntrance(appeared: appeared, order: 1, reduceMotion: reduceMotion)
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 20)
        }
    }

    /// 身份小 hero:头像 + 名字 + 邮箱,居中落在纸面上;不垫光环
    /// (光环是伙伴主页的专属笔法)。身份未加载时退化为一期资料(账号名 + 默认头像)。
    @ViewBuilder
    private func identityHero(_ store: ProfileStore) -> some View {
        let current = appState.identity.current
        let name = current?.username ?? store.username
        let avatarUrl = current?.avatarUrl ?? store.avatarUrl
        let hero = VStack(spacing: 8) {
            CharacterAvatarView(name: name, avatarUrl: avatarUrl, size: 72)
            Text(name)
                .font(.bbListTitle)
                .foregroundStyle(Color.bbInk)
            Text(store.email)
                .font(.bbCaption)
                .foregroundStyle(Color.bbSubtext)
                .accessibilityLabel("邮箱")
                .accessibilityValue(store.email)
            if appState.identity.showsIdentityUI {
                HStack(spacing: 2) {
                    Text("切换身份")
                    Image(systemName: "chevron.right")
                        .font(.caption2)
                }
                .font(.bbCaption)
                .foregroundStyle(Color.bbAccent)
                .padding(.top, 2)
            }
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 8)

        if appState.identity.showsIdentityUI {
            Button {
                // 打开前重拉身份列表(Web 端可能增删过),失败则沿用现有列表。
                Task { await appState.identity.load() }
                showIdentitySheet = true
            } label: {
                hero.contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel("当前身份 \(name),点按切换")
        } else {
            hero
        }
    }

    /// 选中即全局切换(§3):会话列表/建会话全部跟随;流式中的聊天页由各列表弹回。
    private func switchIdentity(to identity: IdentityStore.Identity) {
        guard identity.id != appState.identity.current?.id else { return }
        appState.identity.switchTo(identity)
        toast = BBToastMessage("已切换到 \(identity.username)")
    }

    private func prepareAndLoad() async {
        if store == nil {
            store = ProfileStore(
                client: appState.client,
                onSessionExpired: { appState.noteSessionExpired() }
            )
        }
        await store?.load()
    }
}

/// 关于页(P9 列表入口):版本号 + 意见反馈 + 开发者调试(仅 DEBUG 构建)。
private struct AboutView: View {
    enum Destination: Hashable {
        case feedback
        case debug
    }

    @State private var destination: Destination?
    @State private var toast: BBToastMessage?

    var body: some View {
        ScrollView {
            VStack(spacing: 20) {
                VStack(spacing: 8) {
                    Text("✦")
                        .font(.system(size: 26))
                        .foregroundStyle(Color.bbAccent.opacity(0.18))
                    Text("BlackBox")
                        .font(.bbListTitle)
                        .foregroundStyle(Color.bbInk)
                    Text("版本 \(AppVersion.display)")
                        .font(.bbCaption)
                        .monospacedDigit()
                        .foregroundStyle(Color.bbSubtext)
                }
                .frame(maxWidth: .infinity)
                .padding(.top, 24)

                BBCardSection {
                    BBSettingsRow(title: "意见反馈", systemImage: "envelope", showsChevron: true) {
                        destination = .feedback
                    }
#if DEBUG
                    BBRowDivider()
                    BBSettingsRow(title: "开发者调试", systemImage: "wrench.and.screwdriver", showsChevron: true) {
                        destination = .debug
                    }
#endif
                }
            }
            .padding(.horizontal, 16)
        }
        .bbPaperBackdrop()
        .navigationTitle("关于")
        .navigationBarTitleDisplayMode(.inline)
        // 二级页:push 进来时隐藏底部 Tab 栏(返回时 SwiftUI 自动恢复)。
        .toolbar(.hidden, for: .tabBar)
        .navigationDestination(item: $destination) { destination in
            switch destination {
            case .feedback:
                FeedbackFormView { toast = BBToastMessage("已提交,感谢反馈") }
            case .debug:
                DebugView()
            }
        }
        .bbToast($toast)
    }
}

#Preview("浅色") {
    ProfileHomeView()
        .environment(AppState())
        .environment(AppState().avatarImages)
        .preferredColorScheme(.light)
}

#Preview("深色") {
    ProfileHomeView()
        .environment(AppState())
        .environment(AppState().avatarImages)
        .preferredColorScheme(.dark)
}
