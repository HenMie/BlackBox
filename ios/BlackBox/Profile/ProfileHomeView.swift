import SwiftUI
import DesignSystem

/// P9 我的 Tab 主页:资料卡(头像 + 用户名 + 邮箱,点进个人资料编辑)
/// + 列表(设置 / 用量统计 / 数据备份 / 帮助与反馈 / 关于)。列表很短,接受它短,不硬凑。
struct ProfileHomeView: View {
    enum Destination: Hashable {
        case settings
        case usage
        case backup
        case promptTemplates
        case feedback
        case about
        case editProfile
    }

    @Environment(AppState.self) private var appState

    @State private var store: ProfileStore?
    @State private var destination: Destination?
    @State private var toast: BBToastMessage?

    var body: some View {
        NavigationStack {
            content
                .background(Color.bbBackground)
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
                        BackupManagementView(store: BackupStore(
                            client: appState.client,
                            onSessionExpired: { appState.noteSessionExpired() }
                        ))
                    case .promptTemplates:
                        PromptTemplateListView(store: PromptTemplateListStore(
                            client: appState.client,
                            onSessionExpired: { appState.noteSessionExpired() }
                        ))
                    case .feedback:
                        FeedbackFormView { toast = BBToastMessage("已提交,感谢反馈") }
                    case .about:
                        AboutView()
                    case .editProfile:
                        if let store { ProfileEditView(store: store) }
                    }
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
                // 资料卡:头像 + 用户名 + 邮箱,点进个人资料编辑。
                Button { destination = .editProfile } label: {
                    HStack(spacing: 14) {
                        CharacterAvatarView(name: store.username, avatarUrl: store.avatarUrl, size: 56)
                        VStack(alignment: .leading, spacing: 3) {
                            Text(store.username)
                                .font(.bbListTitle)
                                .foregroundStyle(Color.bbInk)
                            Text(store.email)
                                .font(.bbCaption)
                                .foregroundStyle(Color.bbSubtext)
                        }
                        Spacer()
                        Image(systemName: "chevron.right")
                            .font(.caption)
                            .foregroundStyle(Color.bbSubtext)
                    }
                    .padding(.horizontal, 14)
                    .padding(.vertical, 14)
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .background(Color.bbCard, in: RoundedRectangle(cornerRadius: 16, style: .continuous))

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
            }
            .padding(.horizontal, 16)
            .padding(.vertical, 20)
        }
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
        .background(Color.bbBackground)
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
